"""Verify the generated Linux host procedures without starting a system service."""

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

PROCEDURES = Path(__file__).resolve().parents[2] / 'procedures'


@unittest.skipUnless(sys.platform.startswith('linux'), 'Linux host procedures')
class EndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run([sys.executable, PROCEDURES / 'build.py'], check=True, capture_output=True)

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.state = Path(directory.name)
        self.saved = self.state / 'environment.json'
        self.options = self.state / 'params'
        self.options.write_text('{}')
        (self.state / 'linux-key').touch()
        self.enterContext(patch.dict(os.environ, GAMER_STATE_DIR=str(self.state), GAMER_PARAMETERS=str(self.options)))
        self.enterContext(patch('sys.stdout', new_callable=io.StringIO))
        self.enterContext(patch('os.getuid', return_value=1001))
        self.record = dict(transport='ssh', user='gamer', host='169.254.30.2', port=22, systemd='user',
                           boot_id='guest', image_version='image', linux_instance='a' * 32, host_key='ssh-ed25519 AAAA')
        self.active = False
        self.actions = []
        self.mounted = False
        self.boot_id = 'guest'
        self.enterContext(patch('subprocess.run', side_effect=self.dispatch))
        actual = Path.lstat
        mock_info = os.stat_result((0o100644, 0, 0, 1, 0, 0, 0, 0, 0, 0))
        self.enterContext(patch.object(Path, 'lstat', lambda path: mock_info if str(path).startswith('/run/gamer-linux-') else actual(path)))
        original = Path.read_text
        self.enterContext(patch.object(Path, 'read_text', lambda path, **kw: json.dumps(self.record) if path.name == 'endpoint.json' else original(path, **kw)))
        original_file = Path.is_file
        self.enterContext(patch.object(Path, 'is_file', lambda path: self.active if path.name == 'endpoint.json' else original_file(path)))
        original_exists = Path.exists
        self.enterContext(patch.object(Path, 'exists', lambda path: self.active if path.name == 'gamer-linux-1001' else original_exists(path)))

    def dispatch(self, command, **kwargs):
        if command[0] == '/usr/bin/ssh':
            self.assertIn('StrictHostKeyChecking=yes', command)
            self.assertIn('UserKnownHostsFile=/run/gamer-linux-1001/hosts-' + self.record['linux_instance'], command)
            self.assertEqual(command[-2], 'gamer@169.254.30.2')
            if 'list-units' in command[-1]:
                output = 'gamer-rclone-one.service' if self.mounted else ''
            else:
                output = self.boot_id + '\nimage\n'
        else:
            self.assertEqual(command[0:3], ['/usr/bin/systemctl', '--system', '--no-ask-password'])
            self.assertEqual(command[-1], 'gamer-linux@1001.service')
            if command[3] == 'show':
                output = {'--property=InvocationID': self.record['linux_instance'], '--property=LoadState': 'loaded',
                          '--property=ActiveState': 'active' if self.active else 'inactive'}[command[4]]
            else:
                self.actions.append(command[3])
                self.active = command[3] == 'start'
                output = ''
        return subprocess.CompletedProcess(command, 0, output)

    def procedure(self, name, expected=0):
        with self.assertRaises(SystemExit) as result:
            runpy.run_path(str(PROCEDURES / 'dist' / (name + '.py')))
        self.assertEqual(result.exception.code, expected)

    def test_single_linux_endpoint_refuses_a_second_game(self):
        os.environ['GAMER_SESSION_ID'] = 'one'
        self.procedure('boot')
        self.procedure('boot')
        first = self.saved.read_bytes()
        with patch.dict(os.environ, GAMER_SESSION_ID='two'):
            self.procedure('boot', 1)
            self.procedure('shutdown')
        self.assertEqual(self.saved.read_bytes(), first)
        self.assertEqual(self.actions, ['start'])
        self.procedure('shutdown')
        self.assertFalse(self.saved.exists())

    def test_reuse_and_pending_mount(self):
        self.procedure('boot')
        self.procedure('boot')
        self.assertEqual(json.loads(self.saved.read_text()), dict(self.record, identity_file=str(self.state / 'linux-key')))
        self.mounted = True
        self.procedure('shutdown', 1)
        self.assertTrue(self.saved.exists())
        self.assertEqual(self.actions, ['start'])
        self.mounted = False
        self.procedure('shutdown')
        self.procedure('shutdown')
        self.assertFalse(self.saved.exists())
        self.assertEqual(self.actions, ['start', 'stop'])

    def test_failed_verification_stops_only_own_new_instance(self):
        self.boot_id = 'wrong'
        self.procedure('boot', 1)
        self.assertFalse(self.saved.exists())
        self.active = True
        self.procedure('boot', 1)
        self.assertEqual(self.actions, ['start', 'stop'])

    def test_force_cannot_stop_a_replacement(self):
        self.procedure('boot')
        self.record['linux_instance'] = 'b' * 32
        self.options.write_text('{"force":true}')
        self.procedure('shutdown', 1)
        self.procedure('boot', 1)
        self.assertTrue(self.saved.exists())
        self.assertEqual(self.actions, ['start'])

    def test_desktop_and_missing_key_do_not_start_a_service(self):
        self.saved.write_text('{"transport":"local"}')
        (self.state / 'linux-key').unlink()
        self.procedure('boot', 1)
        self.procedure('shutdown')
        self.assertEqual(self.actions, [])
