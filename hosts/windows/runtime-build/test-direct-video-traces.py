#!/usr/bin/env python3
"""Exercise direct frame accounting with overlapping captures and invalid transfer histories."""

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

    def verify(self, events):
        self.trace.write_text(''.join(json.dumps(event) + '\n' for event in events))
        check_frames(self.trace)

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
