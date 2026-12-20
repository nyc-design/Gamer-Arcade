#!/usr/bin/env python3
"""Exercise direct frame accounting with overlapping captures and invalid transfer histories."""

import contextlib
import io
import json
from pathlib import Path
import runpy
import tempfile
import unittest

check_frames = runpy.run_path(str(Path(__file__).with_name('test-direct-video.py')))['check_frames']


class FrameHistory(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.trace = Path(directory.name) / 'events.jsonl'
        self.history = [
            dict(op='capture', frame=1, adapter=2, source=10, release=1),
            dict(op='convert', frame=1, adapter=2, source=10, release=1, texture=21, format='NV12'),
            dict(op='source_done', frame=1),
            dict(op='accepted', frame=1, hardware=True, adapter=2, texture=21),
            dict(op='capture', frame=2, adapter=2, source=10, release=3),
            dict(op='convert', frame=2, adapter=2, source=10, release=3, texture=22, format='NV12'),
            dict(op='source_done', frame=2),
            dict(op='accepted', frame=2, hardware=True, adapter=2, texture=22),
            dict(op='retired', frame=2, texture=22),
            dict(op='retired', frame=1, texture=21),
            dict(op='capture', frame=3, adapter=2, source=10, release=5),
            dict(op='drop', frame=3, reason='disconnect'),
        ]

    def verify(self, events, require_timings=False):
        self.trace.write_text(''.join(json.dumps(event) + '\n' for event in events))
        with contextlib.redirect_stdout(io.StringIO()) as output:
            check_frames(self.trace, require_timings)
        return output.getvalue()

    def timed_history(self):
        events = [event.copy() for event in self.history]
        for index, base in [(0, 100), (4, 200)]:
            events[index].update(producer_qpc=base - 3, producer_release=events[index]['release'],
                                 imports=1, attachments=1 + index // 4, type_requests=1 + index // 4)
            for offset in range(4):
                events[index + offset]['qpc'] = base + (0, 1, 2, 6)[offset]
            events.append(dict(op='timing', frame=events[index]['frame'], frequency=2000,
                               encode_start=base + 3, enqueued=base + 4, dequeued=base + 5,
                               output_event=base + 12, output_ready=base + 13,
                               polled=base + 14 + index, feedback=base + 20))
        return events

    def test_feedback_before_and_after_retirement(self):
        events = self.timed_history()
        events.insert(8, events.pop())
        result = self.verify(events, True)
        self.assertIn("'imports': 0, 'attachments': 1, 'type_requests': 1", result)
        self.assertIn('producer_qpc to capture (2): median 1.500 ms', result)
        self.assertIn('output_ready to polled (2): median 1.500 ms, p95 2.400 ms', result)

    def test_held_picture_has_no_new_producer_interval(self):
        events = self.timed_history()
        events[4].update(producer_qpc=97, producer_release=1, release=2)
        events[5]['release'] = 2
        self.assertIn('producer_qpc to capture: fewer than two samples', self.verify(events))
        events[4]['producer_qpc'] += 1
        with self.assertRaises(ValueError):
            self.verify(events)

    def test_fence_bounds_and_exclusions(self):
        events = self.timed_history()
        events[4].update(producer_qpc=97, producer_release=1, release=2)
        events[5]['release'] = 2
        for index, base in [(0, 100), (4, 200)]:
            for field in ('qpc', 'producer_qpc'):
                events[index][field] -= 20
            events[index + 1]['qpc'] -= 20
            events.append(dict(op='fence_check', frame=events[index]['frame'], submitted=base - 19,
                               started=base + 1, checked=base + 2, blocking=False))
        events.extend([dict(op='fence_sample', frame=1, result='complete', incomplete=95, ready=102),
                       dict(op='fence_sample', frame=2, result='complete', incomplete=0, ready=187)])
        output = self.verify(events, True).splitlines()
        self.assertIn("(fresh): {'complete': 1, 'slow': 1, 'fence late': 1}", output[0])
        self.assertIn("(held): {'complete': 1, 'slow': 1, 'renderer late': 1}", output[1])
        events[-1]['ready'] = 210
        events[-4]['blocking'] = True
        output = self.verify(events)
        self.assertIn("'blocking': 1", output)
        self.assertIn("'inconclusive': 1", output)
        for outcome in ('missed', 'timeout', 'removed', 'cancelled'):
            events[-1]['result'] = outcome
            self.assertIn(f"'{outcome}': 1", self.verify(events))
        self.assertIn("'missing': 1", self.verify(events[:-1]))
        for event in (events[-1], events[-4], dict(op='fence_sample', frame=99)):
            with self.assertRaises(ValueError):
                self.verify(events + [event])

    def test_incomplete_or_mixed_clocks(self):
        events = self.timed_history()
        with self.assertRaises(ValueError):
            self.verify(self.history, True)
        for invalid in (events[:-1], events[:-2], events + [events[-1]]):
            with self.assertRaises(ValueError):
                self.verify(invalid)
        for index, changes in [(0, dict(imports=2)), (1, dict(qpc=None)), (2, dict(qpc=99)),
                               (-1, dict(frequency=0)), (-1, dict(frequency=1000)), (-1, dict(frame=3)),
                               (-1, dict(polled=212)), (-1, dict(output_event=True))]:
            with self.subTest(index=index, changes=changes), self.assertRaises(ValueError):
                invalid = events.copy()
                invalid[index] = invalid[index] | changes
                self.verify(invalid)

    def test_late_release_and_explicit_drop(self):
        self.verify(self.history)

    def test_held_frame_waits_for_the_previous_read(self):
        # No producer write intervenes, so the next wait uses the preceding read's signal.
        self.history[4]['release'] = self.history[5]['release'] = 2
        self.verify(self.history)
        self.history[4]['release'] = self.history[5]['release'] = 1
        with self.assertRaises(ValueError):
            self.verify(self.history)

    def test_wrong_resource_color_adapter_or_lifetime(self):
        for index, changes in [(1, dict(source=11)), (1, dict(format='RGBA')),
                               (1, dict(adapter=9)), (3, dict(texture=23)),
                               (3, dict(hardware=False)), (4, dict(release=1)),
                               (5, dict(texture=21)), (7, dict(adapter=1)),
                               (8, dict(texture=21)), (11, dict(reason=''))]:
            with self.subTest(index=index, changes=changes), self.assertRaises(ValueError):
                events = self.history.copy()
                events[index] = events[index] | changes
                self.verify(events)

    def test_forbidden_transfers(self):
        for operation in ('cpu_upload', 'readback', 'staging', 'copy', 'draw', 'software'):
            with self.subTest(operation=operation), self.assertRaises(ValueError):
                self.verify(self.history[:1] + [dict(op=operation, frame=1)] + self.history[1:])

    def test_early_source_reuse(self):
        with self.assertRaises(ValueError):
            self.verify(self.history[:2] + [self.history[4]] + self.history[2:4] + self.history[5:])

    def test_no_missing_or_duplicate_events(self):
        for index, event in enumerate(self.history):
            with self.subTest(index=index, case='missing'), self.assertRaises(ValueError):
                self.verify(self.history[:index] + self.history[index + 1:])
            with self.subTest(index=index, case='duplicate'), self.assertRaises(ValueError):
                self.verify(self.history[:index] + [event] + self.history[index:])


if __name__ == '__main__':
    unittest.main()
