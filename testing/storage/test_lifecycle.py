"""Exercise the generated host procedures without touching a running arcade."""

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

REPOSITORY = Path(__file__).resolve().parents[2]
SCRIPTS = REPOSITORY / 'procedures/dist'


class LifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run([sys.executable, REPOSITORY / 'procedures/build.py'], check=True, capture_output=True)
        cls.snapshot_cleanup = staticmethod(runpy.run_path(str(REPOSITORY / 'procedures/gamer_lib.py'))['remove_windows_snapshots'])

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.state = Path(directory.name)
        self.snapshots = self.state / 'vm/snapshots'
        self.snapshots.mkdir(parents=True)
        self.disk = self.state / 'data.img'
        self.disk.write_bytes(b'cache and saves')
        self.descriptor = self.state / 'environment.json'
        self.write_descriptor()
        self.enterContext(patch.dict(os.environ, {'GAMER_STATE_DIR': str(self.state), 'GAMER_PARAMETERS': ''}))
        self.enterContext(patch('sys.stdout', new_callable=io.StringIO))

    def test_stream_forward_is_local_only_when_requested(self):
        self.descriptor.unlink()
        for name in ('vmlinuz', 'initramfs.img', 'rootfs.qcow2', 'vm/key', 'vm/key.pub'):
            (self.state / name).touch()
        (self.state / 'bin').mkdir()
        options = self.state / 'boot.json'
        self.enterContext(patch.dict(os.environ, GAMER_PARAMETERS=str(options)))
        self.enterContext(patch('platform.system', return_value='Darwin'))
        self.enterContext(patch('platform.machine', return_value='arm64'))
        host = self.enterContext(patch('subprocess.run'))
        host.side_effect = [subprocess.CompletedProcess([], 0, str(value)) for value in (16 * 2**30, 8, 60) * 2]
        self.enterContext(patch('shutil.disk_usage')).return_value.free = 12 * 2**30
        launch = self.enterContext(patch('subprocess.Popen', side_effect=InterruptedError))
        socket = self.enterContext(patch('socket.socket'))
        socket.return_value.getsockname.return_value = ('192.0.2.10', 0)
        socket.return_value.__enter__.return_value.getsockname.return_value = ('127.0.0.1', 2222)
        for extra, address in [({'local_stream_only': True}, '127.0.0.1'), ({}, '192.0.2.10')]:
            with self.subTest(address=address):
                options.write_text(json.dumps(dict(runtime_dir=str(self.state), image_dir=str(self.state), **extra)))
                with self.assertRaises(InterruptedError):
                    runpy.run_path(str(SCRIPTS / 'boot.py'))
                self.assertIn(f'user,id=net0,hostfwd=tcp:127.0.0.1:2222-:22,hostfwd=udp:{address}:9777-:9777',
                              launch.call_args.args[0])
                if extra:
                    socket.return_value.connect.assert_not_called()

    def test_cleanup_is_scoped_and_repeatable(self):
        keep = [self.state / 'vl.abc123', self.snapshots / 'notes', self.snapshots / 'vl.abc123.log']
        for path in keep:
            path.touch()
        orphan = self.snapshots / 'vl.6MKM03'
        orphan.touch()
        self.snapshot_cleanup(self.state)
        self.snapshot_cleanup(self.state)
        self.assertFalse(orphan.exists())
        self.assertTrue(all(path.exists() for path in keep))
        self.assertEqual(self.disk.read_bytes(), b'cache and saves')

    @unittest.skipIf(os.name == 'nt', 'Windows symlink creation requires privileges')
    def test_redirected_directory_is_refused(self):
        unrelated = self.state / 'vl.abc123'
        unrelated.touch()
        self.snapshots.rmdir()
        self.snapshots.symlink_to(self.state, target_is_directory=True)
        with self.assertRaises(SystemExit):
            self.snapshot_cleanup(self.state)
        self.assertTrue(unrelated.exists())

    def test_mount_uses_disk_cache_without_per_file_read_buffers(self):
        options = self.state / 'options.json'
        options.write_text(json.dumps(dict(webdav_url='http://localhost', synced_folders=['/saves'], write_back_seconds=4)))
        credentials = self.state / 'secrets.json'
        credentials.write_text(json.dumps(dict(webdav_token='test-token')))
        self.enterContext(patch.dict(os.environ, dict(GAMER_SESSION_ID='test', GAMER_PARAMETERS=str(options), GAMER_SECRETS=str(credentials))))
        self.enterContext(patch('os.geteuid', return_value=1000, create=True))
        inactive = subprocess.CompletedProcess([], 3, '')
        success = subprocess.CompletedProcess([], 0, '')
        with patch('subprocess.run', side_effect=[inactive, success, success]) as commands:
            runpy.run_path(str(SCRIPTS / 'mount.py'))
        command = commands.call_args.args[0]
        self.assertIn('mount', command)
        for flag, value in [('--buffer-size', '0'), ('--vfs-cache-mode', 'full'), ('--vfs-write-back', '4s')]:
            self.assertEqual(command.count(flag), 1, flag)
            self.assertEqual(command[command.index(flag) + 1], value)

    def test_pending_or_unreachable_mount_prevents_shutdown(self):
        for status, output in [(0, 'gamer-rclone-session.service'), (255, '')]:
            with patch('platform.system', return_value='Darwin'), patch('os.kill') as kill, patch('subprocess.run', return_value=subprocess.CompletedProcess([], status, output)) as ssh:
                with self.assertRaises(SystemExit) as result:
                    runpy.run_path(str(SCRIPTS / 'shutdown.py'))
                self.assertEqual(result.exception.code, 1)
                self.assertEqual(ssh.call_count, 1)
                kill.assert_called_once_with(45673, 0)
                self.assertTrue(self.descriptor.exists())

    def test_trim_is_bounded_and_nonfatal(self):
        for trim in [subprocess.TimeoutExpired([], 20), subprocess.CompletedProcess([], 1)]:
            ok = subprocess.CompletedProcess([], 0, '')
            self.write_descriptor()
            with patch('platform.system', return_value='Darwin'), patch('os.kill', side_effect=[None, ProcessLookupError()]), patch('subprocess.run', side_effect=[ok, trim, ok]) as ssh:
                runpy.run_path(str(SCRIPTS / 'shutdown.py'))
                self.assertIn('fstrim /var/lib/gamer', ssh.call_args_list[1].args[0][-1])
                self.assertEqual(ssh.call_args_list[2].args[0][-1], 'sudo systemctl poweroff')
            self.assertFalse(self.descriptor.exists())
            self.assertEqual(self.disk.read_bytes(), b'cache and saves')

    def test_windows_trims_only_after_verified_unmount(self):
        for mounts in ('', 'gamer-rclone-busy.service'):
            self.write_descriptor()
            self.enterContext(patch.dict(os.environ, {'GAMER_PARAMETERS': str(self.state / 'options.json')}))
            (self.state / 'options.json').write_text('{"force": true}')
            replies = ['45673', mounts] + ([] if mounts else ['trimmed']) + ['', '']
            with patch('platform.system', return_value='Windows'), patch('subprocess.run', side_effect=[subprocess.CompletedProcess([], 0, reply) for reply in replies]) as commands:
                runpy.run_path(str(SCRIPTS / 'shutdown.py'))
            self.assertEqual(sum('fstrim /var/lib/gamer' in str(call) for call in commands.call_args_list), int(not mounts))
            self.assertFalse(self.descriptor.exists())

    def write_descriptor(self):
        self.descriptor.write_text(json.dumps(dict(transport='ssh', pid=45673, user='gamer', host='localhost', port=2022, identity_file='test')))


if __name__ == '__main__':
    unittest.main()
