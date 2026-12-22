"""Check the replay writer and save boundary without recording a host display."""

import os
from pathlib import Path
import runpy
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

REPLAY = Path(__file__).resolve().parents[2] / 'image/rootfs/usr/lib/gamer/gamer-replay'


@unittest.skipUnless(hasattr(signal, 'SIGUSR1'), 'the recorder runs in the Linux guest')
class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.listing = self.folder / 'completed.txt'
        self.replay = runpy.run_path(str(REPLAY))

    def test_failed_join_never_publishes_an_incomplete_clip(self):
        (self.folder / '.partial.mp4').write_bytes(b'truncated')
        with patch('subprocess.run', return_value=subprocess.CompletedProcess([], 1)) as join:
            self.assertIsNone(self.replay['save'](self.listing, self.folder))
        command = join.call_args.args[0]
        self.assertEqual(command[command.index('-i') + 1], 'concatf:completed.txt')
        self.assertEqual(join.call_args.kwargs['cwd'], self.listing.parent)
        self.assertEqual(command[command.index('-protocol_whitelist') + 1], 'file,concatf')
        self.assertNotIn('concat', command)
        self.assertEqual(command[command.index('-c') + 1], 'copy')
        self.assertIn('-xerror', command)
        self.assertFalse(list(self.folder.glob('replay-*.mp4')))

    def test_save_waits_for_next_completed_segment_and_keeps_recording(self):
        handlers = {}
        recorder, writer = Mock(), Mock()
        recorder.poll.side_effect = [None, None, None, 0]
        writer.poll.return_value = None
        save = Mock()
        main = self.replay['main']
        self.enterContext(patch.dict(main.__globals__, stream_output=lambda: 'PF-0', game_sound=lambda: None, save=save))
        self.enterContext(patch.object(sys, 'argv', ['replay', '--saved', str(self.folder), '--ring', str(self.folder), '--seconds', '8']))
        self.enterContext(patch('signal.signal', side_effect=handlers.__setitem__))
        processes = self.enterContext(patch('subprocess.Popen', side_effect=[recorder, writer]))
        self.enterContext(patch('time.time_ns', return_value=2_000_000_000))
        self.enterContext(patch('builtins.print'))

        def advance(interval):
            if interval == 1:
                raise SystemExit
            if not self.listing.exists():
                self.listing.touch()
                os.utime(self.listing, (1, 1))
                handlers[signal.SIGUSR1]()
            elif self.listing.stat().st_mtime == 1:
                save.assert_not_called()
                self.listing.touch()
            else:
                save.assert_called_once_with(self.listing, self.folder)

        with patch('time.sleep', side_effect=advance), self.assertRaises(SystemExit):
            main()
        save.assert_called_once_with(self.listing, self.folder)
        capture, segment = [call.args[0] for call in processes.call_args_list]
        self.assertEqual(capture[capture.index('--codec') + 1], 'hevc_vaapi')
        self.assertEqual(capture[capture.index('--muxer') + 1], 'matroska')
        self.assertEqual(segment[segment.index('-c') + 1], 'copy')
        self.assertEqual(segment[segment.index('-segment_list') + 1], str(self.listing))
        self.assertEqual(segment[segment.index('-segment_list_size') + 1], '4')
        self.assertEqual(segment[segment.index('-segment_list_type') + 1], 'flat')
        self.assertEqual(segment[segment.index('-segment_format_options') + 1], 'mpegts_flags=+initial_discontinuity')
