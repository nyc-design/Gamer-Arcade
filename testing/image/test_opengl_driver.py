"""Exercise the image's driver selection without requiring a display or GPU."""

import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

DRIVER = Path(__file__).resolve().parents[2] / 'image/rootfs/usr/lib/gamer/gamer-opengl-driver'


class DriverTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.folder = Path(directory)
        self.selection = self.folder / 'opengl-driver'
        self.configuration = self.folder / 'drirc'
        self.main = runpy.run_path(str(DRIVER))['main']
        self.enterContext(patch.dict(self.main.__globals__, RUN_FOLDER=self.folder))
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.enterContext(patch.object(sys, 'argv', [str(DRIVER), '--native']))
        self.enterContext(patch('sys.stdout', new_callable=io.StringIO))
        self.enterContext(patch('syslog.syslog'))
        self.probe = self.enterContext(patch('subprocess.run'))
        self.probe.return_value = subprocess.CompletedProcess([], 0, '', '')

    def test_native_uses_default_driver_and_clears_old_zink_choice(self):
        self.configuration.write_text('old choice')
        self.probe.return_value.stdout = json.dumps({'renderer': 'AMD Radeon', 'version': '4.6'})
        self.main()
        self.assertNotIn('MESA_LOADER_DRIVER_OVERRIDE', self.probe.call_args.kwargs['env'])
        self.assertEqual(self.selection.read_text(), 'native\n')
        self.assertEqual(self.configuration.read_text(), '<driconf/>\n')

    def test_native_rejects_software_and_virtual_renderers(self):
        for renderer in ('llvmpipe', 'softpipe', 'swrast', 'zink (venus)', 'virgl', ''):
            with self.subTest(renderer=renderer):
                self.selection.write_text('zink\n')
                self.probe.return_value.stdout = json.dumps({'renderer': renderer, 'version': '4.5'})
                with self.assertRaisesRegex(SystemExit, 'buffer sharing failed'):
                    self.main()
                self.assertFalse(self.selection.exists())

    def test_native_reports_missing_render_node_and_timeout(self):
        self.probe.return_value = subprocess.CompletedProcess([], 1, '', 'no render node under /dev/dri')
        with self.assertRaisesRegex(SystemExit, 'no render node'):
            self.main()
        self.probe.side_effect = subprocess.TimeoutExpired([], 20)
        with self.assertRaisesRegex(SystemExit, 'did not finish'):
            self.main()
        self.assertFalse(self.selection.exists())

    def test_native_rejects_forced_mesa_driver(self):
        os.environ['MESA_LOADER_DRIVER_OVERRIDE'] = 'zink'
        with self.assertRaisesRegex(SystemExit, 'overrides'):
            self.main()
        self.probe.assert_not_called()

    def test_vm_keeps_zink_probe_and_virgl_fallback(self):
        sys.argv.pop()
        for renderer, expected in [('zink (venus)', 'zink'), ('zink (llvmpipe)', 'virgl'), ('virgl', 'virgl')]:
            with self.subTest(renderer=renderer):
                self.probe.return_value.stdout = json.dumps({'renderer': renderer, 'version': '4.6'})
                with patch.object(Path, 'read_text', return_value=''):
                    self.main()
                self.assertEqual(self.probe.call_args.kwargs['env']['MESA_LOADER_DRIVER_OVERRIDE'], 'zink')
                self.assertEqual(self.selection.read_text().strip(), expected)
                self.assertEqual('virtio_gpu' in self.configuration.read_text(), expected == 'zink')

    def test_vm_diagnostic_override_skips_probe(self):
        sys.argv.pop()
        with patch.object(Path, 'read_text', return_value='quiet gamer.opengl=virgl'):
            self.main()
        self.probe.assert_not_called()
        self.assertEqual(self.selection.read_text(), 'virgl\n')
