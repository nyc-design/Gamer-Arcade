"""Run the generated Linux session procedures against isolated state."""

import hashlib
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
CLEAN = {'diskCache': dict(uploadsInProgress=0, uploadsQueued=0, erroredFiles=0, outOfSpace=False)}


@unittest.skipUnless(sys.platform.startswith('linux'), 'Linux environment procedures')
class SessionStorageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run([sys.executable, PROCEDURES / 'build.py'], check=True, capture_output=True)

    def setUp(self):
        self.state = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.parameters = self.state / 'parameters.json'
        self.store = self.state / 'packages'
        self.session = self.state / 'sessions/one'
        (self.session / 'work').mkdir(parents=True)
        self.enterContext(patch.dict(os.environ, GAMER_STATE_DIR=str(self.state), GAMER_SESSION_ID='one',
                                     GAMER_COMMAND_ID='launch-1', GAMER_PARAMETERS=str(self.parameters)))
        self.output = self.enterContext(patch('sys.stdout', new_callable=io.StringIO))
        self.enterContext(patch('os.geteuid', return_value=1000))
        self.requests = []
        self.content = b'game'
        self.queue = {'queue': []}
        self.stats = CLEAN
        self.mount = 'active'
        self.journal = ''
        self.enterContext(patch('subprocess.run', side_effect=self.dispatch))

    def dispatch(self, command, **options):
        self.requests.append(command)
        reply = ''
        if command[0] == 'systemctl':
            if 'is-active' in command:
                reply = self.mount
            elif 'stop' not in command:
                self.fail(command)
        elif command[0] == 'rclone' and 'copyto' in command:
            Path(command[command.index('copyto') + 2]).write_bytes(self.content)
        elif command[0] == 'journalctl':
            reply = self.journal
        elif 'vfs/queue' in command:
            reply = json.dumps(self.queue)
        elif 'vfs/stats' in command:
            reply = json.dumps(self.stats)
        elif command[0] == 'hyprctl':
            self.assertLessEqual(options['timeout'], 0.1)
            raise subprocess.TimeoutExpired(command, options['timeout'])
        else:
            self.fail(command)
        return subprocess.CompletedProcess(command, 0, reply, '')

    def invoke(self, kind, success=True, **options):
        self.parameters.write_text(json.dumps(options))
        self.output.seek(0)
        self.output.truncate()
        script = PROCEDURES / 'dist' / f'{kind}.py'
        if success:
            runpy.run_path(str(script))
        else:
            with self.assertRaises(SystemExit) as failure:
                runpy.run_path(str(script))
            self.assertEqual(failure.exception.code, 1)
        marker = self.output.getvalue().splitlines()[-1]
        self.assertTrue(marker.startswith('::result:: '))
        result = json.loads(marker.split(' ', 1)[1])
        self.assertEqual(result['status'] != 'failed', success)
        return result

    def package(self, path='/games/game.rom'):
        return dict(path=path, sha256=hashlib.sha256(self.content).hexdigest())

    def test_oversize_is_temporary_and_shared_until_last_release(self):
        package = self.package()
        result = self.invoke('cache', packages=[package], store_budget_gb=0)
        self.assertEqual(result['excess_bytes'], len(self.content))
        (self.state / 'sessions/two').mkdir()
        with patch.dict(os.environ, GAMER_SESSION_ID='two'):
            self.invoke('cache', packages=[package], store_budget_gb=0)
        self.assertEqual(len([command for command in self.requests if 'copyto' in command]), 1)
        self.invoke('unmount')
        self.assertEqual((self.store / package['sha256'] / 'game.rom').read_bytes(), self.content)
        with patch.dict(os.environ, GAMER_SESSION_ID='two'):
            self.invoke('unmount')
        self.assertEqual(list(self.store.iterdir()), [])

    def test_sequential_requests_changed_hash_and_reduced_budget(self):
        first = self.package()
        self.invoke('cache', packages=[first], store_budget_gb=None)
        self.content = b'new'
        second = self.package()
        result = self.invoke('cache', packages=[second], store_budget_gb=0)
        self.assertEqual(result['store_bytes'], 7)
        self.assertEqual({folder.name for folder in self.store.iterdir()}, {first['sha256'], second['sha256']})
        self.invoke('unmount')
        self.assertEqual(list(self.store.iterdir()), [])

    def test_budget_evicts_oldest_inactive_package_only(self):
        for age in (1, 2):
            folder = self.store / (str(age) * 64)
            folder.mkdir(parents=True)
            with (folder / 'cold').open('wb') as file:
                file.truncate(600 * 2**20)
            marker = folder / '.complete'
            marker.touch()
            os.utime(marker, (age, age))
        self.invoke('cache', packages=[self.package()], store_budget_gb=1)
        self.assertFalse((self.store / ('1' * 64)).exists())
        self.assertTrue((self.store / ('2' * 64)).exists())

    def test_oversized_rom_does_not_evict_the_emulator_on_release(self):
        emulator = self.package('/emulators/app')
        self.invoke('cache', packages=[emulator], store_budget_gb=1)
        game = self.store / ('9' * 64)
        game.mkdir()
        with (game / 'game.rom').open('wb') as file:
            file.truncate(2 * 2**30)
        (game / '.complete').touch()
        self.invoke('cache', packages=[dict(self.package(), sha256=game.name)], store_budget_gb=1)
        self.invoke('unmount')
        self.assertFalse(game.exists())
        self.assertEqual((self.store / emulator['sha256'] / 'app').read_bytes(), self.content)

    def test_cancelled_cache_batch_releases_only_completed_downloads(self):
        package = self.package()
        bad = dict(package, sha256='b' * 64)
        self.invoke('cache', False, packages=[package, bad], store_budget_gb=0)
        self.assertEqual([p.name for p in self.store.iterdir()], [package['sha256']])
        self.queue = {'queue': [{'name': 'save', 'id': 42, 'uploading': True}]}
        self.invoke('unmount', False)
        self.assertTrue((self.store / package['sha256']).exists())
        self.queue = {'queue': []}
        self.invoke('unmount')
        self.assertEqual(list(self.store.iterdir()), [])

    def test_rejects_mutable_inputs_and_invalid_budgets_before_io(self):
        for path in ('/users/save', '/saves/file', '/outputs/captures/file', '/configs/file', '/games/../save', '/games/.complete'):
            self.invoke('cache', False, packages=[self.package(path)])
        for limit in (-1, True, 1.5, '0'):
            self.invoke('cache', False, packages=[self.package()], store_budget_gb=limit)
        self.invoke('cache', False, packages=[dict(self.package(), sha256='../sessions')])
        self.assertFalse(self.store.exists())
        self.assertEqual(self.requests, [])

    def test_refuses_low_space_and_does_not_publish_failed_download(self):
        with patch('os.posix_fallocate', side_effect=OSError(28, 'no space')):
            self.invoke('cache', False, packages=[self.package()])
        self.assertEqual(self.requests, [])
        self.invoke('cache', False, packages=[dict(self.package(), sha256='a' * 64)])
        self.assertEqual(list(self.store.iterdir()), [])
        self.assertEqual(list(self.session.glob('package-*')), [])
        self.invoke('unmount')

    def test_crash_overrides_successful_wrapper_and_uses_only_its_unit(self):
        self.journal = json.dumps({'COREDUMP_SIGNAL': '11'})
        result = self.invoke('launch', False, argv=[sys.executable, '-c', 'pass'])
        self.assertEqual((result['exit_code'], result['signal']), (0, 11))
        self.assertIn('COREDUMP_USER_UNIT=gamer-launch-1.service', self.requests[0])
        self.assertIn('--boot', self.requests[0])
        self.assertFalse((self.session / 'work/emulator.json').exists())
        self.journal = ''
        self.assertEqual(self.invoke('launch', argv=[sys.executable, '-c', 'pass'])['exit_code'], 0)

    def test_stop_has_one_deadline_even_when_compositor_hangs(self):
        (self.session / 'work/emulator.json').write_text(json.dumps({'pid': os.getpid()}))
        self.assertEqual(self.invoke('stop', timeout_seconds=0.1)['status'], 'running')

    def test_unknown_queue_or_cache_preserves_save_for_retry(self):
        save = self.session / 'cache/save'
        save.parent.mkdir()
        save.write_bytes(b'pending')
        for self.queue, self.stats in [({}, CLEAN), ({'queue': None}, CLEAN), ({'queue': []}, {}),
                                       ({'queue': []}, {'diskCache': dict(CLEAN['diskCache'], uploadsInProgress=1)}),
                                       ({'queue': []}, {'diskCache': dict(CLEAN['diskCache'], erroredFiles=1)})]:
            self.invoke('flush', False)
            self.invoke('unmount', False)
            self.assertEqual(save.read_bytes(), b'pending')
        self.assertFalse(any('stop' in command for command in self.requests))
        self.stats = CLEAN
        self.invoke('flush')
        self.invoke('unmount')
        self.assertFalse(self.session.exists())

    def test_dirty_write_during_stop_and_inactive_mount_keep_session(self):
        metadata = self.session / 'cache/vfsMeta/save'
        metadata.parent.mkdir(parents=True)
        metadata.write_text('{"Dirty": true}')
        self.invoke('unmount', False)
        self.mount = 'inactive'
        self.invoke('unmount', False)
        self.assertTrue(metadata.exists())
        self.mount = 'active'
        metadata.write_text('{"Dirty": false}')
        self.invoke('unmount')
        self.assertFalse(metadata.exists())
