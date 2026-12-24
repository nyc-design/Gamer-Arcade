import argparse
import hashlib
import io
import json
import os
import runpy
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import recover
import host_storage
import build


class TrialTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / 'gamer-build'
        self.root.mkdir()
        self.marker = self.root / '.trial-pending.json'
        self.enterContext(patch.object(host_storage, 'BUILD', self.root))
        self.enterContext(patch.object(host_storage, 'TRIAL_RESERVE', 1))
        self.log = self.enterContext(patch('sys.stderr', new_callable=io.StringIO))

    def test_repeated_success_retires_only_scratch_recordings(self):
        evidence = self.root / 'evidence.hevc'
        evidence.write_bytes(b'preserve')
        disk = self.root / 'data.img'
        disk.write_bytes(b'identity')
        for number in range(3):
            with host_storage.trial(self.root, str(number)) as scratch:
                (scratch / 'probe.hevc').write_bytes(bytes(65536))
                with self.assertRaisesRegex(RuntimeError, 'unresolved'):
                    with host_storage.trial(self.root, 'another checkout'):
                        self.fail('Unexpected second admission')
            self.assertFalse(scratch.exists())
            self.assertFalse(self.marker.exists())
            self.assertEqual(json.loads(self.log.getvalue().splitlines()[-1])['allocation_delta_bytes'], 0)
        self.assertEqual(disk.read_bytes(), b'identity')
        self.assertEqual(evidence.read_bytes(), b'preserve')

    def test_failed_or_interrupted_trial_preserves_state_and_blocks_next_run(self):
        with self.assertRaises(KeyboardInterrupt), host_storage.trial(self.root, 'aborted') as scratch:
            (scratch / 'failed.hevc').write_bytes(b'evidence')
            raise KeyboardInterrupt
        self.assertTrue(self.marker.is_file())
        self.assertEqual((scratch / 'failed.hevc').read_bytes(), b'evidence')
        self.assertIn('after', json.loads(self.log.getvalue().splitlines()[-1]))
        with self.assertRaisesRegex(RuntimeError, 'unresolved'), host_storage.trial(self.root, 'next'):
            self.fail('The previous run needs recovery')

    def test_replaced_scratch_does_not_delete_someone_elses_recording(self):
        with self.assertRaisesRegex(RuntimeError, 'replaced'), host_storage.trial(self.root, 'replacement') as scratch:
            scratch.rename(self.root / 'original')
            scratch.mkdir()
            (scratch / 'other.hevc').write_bytes(b'other')
        self.assertEqual((scratch / 'other.hevc').read_bytes(), b'other')

    def test_wrapper_exit_codes_and_hard_interruptions(self):
        command = [sys.executable, '-B', host_storage.__file__, str(self.root), sys.executable, '-c']
        home = str(self.root.parent)
        environment = dict(os.environ, HOME=home, USERPROFILE=home)
        for code in ('raise SystemExit(7)', 'import os; os._exit(7)'):
            result = subprocess.run([*command, code], env=environment, capture_output=True)
            if b'free bytes on the trial volume' in result.stderr:
                self.skipTest('Test volume has less free space than the trial reserve.')
            self.assertEqual(result.returncode, 7, result.stderr)
            self.assertTrue(self.marker.exists())
            self.marker.unlink()

    def test_new_disk_and_unknown_scratch_files_need_review(self):
        with self.assertRaisesRegex(RuntimeError, 'new trial disk'), host_storage.trial(self.root, 'failed cleanup'):
            (self.root / 'data.img').write_bytes(b'pending')
        self.assertTrue(self.marker.is_file())
        self.marker.unlink()
        with self.assertRaisesRegex(RuntimeError, 'Unexpected scratch'), host_storage.trial(self.root, 'unknown') as scratch:
            (scratch / 'save').write_bytes(b'pending')
        self.assertEqual((scratch / 'save').read_bytes(), b'pending')
        self.assertTrue(self.marker.exists())

    def test_matrix_can_create_its_named_disk(self):
        disk = self.root / 'data.img'
        with host_storage.trial(self.root, 'matrix', reusable=disk):
            disk.write_bytes(b'matrix')
        self.assertFalse(self.marker.exists())

    def test_cross_checkout_limits_and_reserve(self):
        sibling = self.root.with_name('gamer-shader-test')
        sibling.mkdir()
        clip = sibling / 'output.hevc'
        clip.write_bytes(bytes(65536))
        os.link(clip, self.root / 'copy.hevc')
        totals, _ = host_storage.inventory()
        self.assertEqual(totals['total'], host_storage.allocated(clip))
        with (patch.dict(host_storage.LIMITS, recordings=totals['recordings']),
              self.assertRaisesRegex(RuntimeError, 'recordings'), host_storage.trial(self.root, 'blocked')):
            self.fail('Retained recordings must count across checkouts')
        with (patch('shutil.disk_usage', return_value=Mock(free=0)),
              self.assertRaisesRegex(RuntimeError, 'free bytes'), host_storage.trial(self.root, 'low')):
            self.fail('The reserve must stop the trial')
        self.assertFalse(self.marker.exists())

    def test_postflight_rejects_build_overflow(self):
        with (patch.dict(host_storage.LIMITS, builds=1), self.assertRaisesRegex(RuntimeError, 'builds'),
              host_storage.trial(self.root, 'oversized')):
            (self.root / 'rootfs.qcow2.part00').write_bytes(bytes(65536))
        self.assertTrue(self.marker.exists())

    def test_cache_reuses_verified_input_and_never_evicts_rollback(self):
        source = self.root / 'rollback.zip'
        source.write_bytes(b'rollback')
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        path = host_storage.cache_artifact(source, digest)
        self.assertEqual(host_storage.cache_artifact(self.root / 'absent', digest), path)
        with self.assertRaisesRegex(RuntimeError, 'digest mismatch'):
            host_storage.cache_artifact(source, 'a' * 64)
        with patch.object(host_storage, 'CACHE_LIMIT', 1), self.assertRaisesRegex(RuntimeError, 'cache full'):
            host_storage.cache_artifact(source, 'b' * 64)
        self.assertEqual(source.read_bytes(), b'rollback')
        self.assertEqual(list(path.parent.iterdir()), [path])
        path.write_bytes(b'changed')
        with self.assertRaisesRegex(RuntimeError, 'Corrupt'):
            host_storage.cache_artifact(source, digest)


class StorageTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix='gamer-agent-')
        self.addCleanup(folder.cleanup)
        self.state = Path(folder.name)
        self.disk = self.state / 'data.img'
        self.identity = self.state / 'enrolment.json'
        self.identity.write_text(json.dumps(dict(backend='http://127.0.0.1:18780', arcade_id='test')))
        key = (Path(__file__).resolve().parents[1] / 'keys/test-1.pub').read_text().strip()
        (self.state / 'config.json').write_text(json.dumps({'test_keys': {'test-1': key}}))
        self.contents = b'cache' + bytes(2**20) + b'pending save' + bytes(2**20)
        self.disk.write_bytes(self.contents)

    def test_session_start_failure_keeps_disk_and_mock_tree(self):
        script = Path(__file__).resolve().parents[1] / 'session/run.py'
        tree = self.state / 'mock'
        tree.mkdir()
        (self.state / 'scratch').mkdir()
        with (patch.object(sys, 'argv', [str(script), '--agent', 'test']),
              patch.object(host_storage, 'BUILD', self.state),
              patch('tempfile.mkdtemp', side_effect=[str(self.state / 'scratch'), str(self.state), str(tree)]),
              patch('shutil.disk_usage', return_value=Mock(free=2**38)),
              patch('atexit.register') as register, patch('subprocess.run'),
              patch('subprocess.Popen', side_effect=OSError('mock startup')),
              patch('sys.stderr', new_callable=io.StringIO) as log):
            with self.assertRaisesRegex(OSError, 'mock startup'):
                runpy.run_path(str(script))
            for callback in reversed(register.call_args_list):
                function, *arguments = callback.args
                function(*arguments)
            self.assertTrue((self.state / '.trial-pending.json').exists())
            self.assertIn('after', json.loads(log.getvalue().splitlines()[-1]))
        self.assertTrue(tree.exists())
        self.assertEqual(self.disk.read_bytes(), self.contents)

    def test_failed_test_still_measures_allocation(self):
        with patch('sys.stderr', new_callable=io.StringIO) as log, self.assertRaises(KeyboardInterrupt):
            with host_storage.measure(self.state, 'failed', self.disk):
                self.disk.unlink()
                raise KeyboardInterrupt
        start, end = map(json.loads, log.getvalue().splitlines())
        self.assertEqual(start['started_ns'], end['started_ns'])
        self.assertLess(end['allocation_delta_bytes'], 0)
        self.assertIn('free_delta_bytes', end)

    def test_failed_measurement_preserves_original_error(self):
        with patch.object(host_storage, 'snapshot', side_effect=[{}, OSError()]), self.assertRaisesRegex(ValueError, 'trial'):
            with host_storage.measure(self.state, 'failed'):
                raise ValueError('trial')

    def test_no_host_gain_is_not_reclamation(self):
        with patch('shutil.disk_usage', return_value=Mock(free=123)), self.assertRaisesRegex(RuntimeError, 'No increase'):
            with host_storage.measure(self.state, 'clean', self.disk, cleanup=True):
                self.disk.unlink()

    def test_compaction_preserves_pending_writes_and_identity(self):
        commands = self.state / 'commands'
        commands.mkdir()
        pending = commands / 'pending.json'
        pending.write_text('pending')
        identity = self.identity.read_bytes()
        original = host_storage.allocated(self.disk)
        # Concurrent activity on a shared CI volume can hide a real reduction in file allocation.
        with patch('shutil.disk_usage', side_effect=[Mock(free=2**38)] * 3 + [Mock(free=2**38 + 1)]):
            recover.compact(self.state)
        self.assertEqual(self.disk.read_bytes(), self.contents)
        self.assertLess(host_storage.allocated(self.disk), original)
        self.assertEqual(self.identity.read_bytes(), identity)
        self.assertEqual(pending.read_text(), 'pending')
        self.assertFalse(list(self.state.glob('.recover-*')))
        with self.assertRaisesRegex(RuntimeError, 'commands'):
            recover.finish_trial(self.state, 'test')
        self.assertTrue(self.disk.exists())

    @unittest.skipUnless(os.name == 'nt', 'Windows variable-length rename buffer')
    def test_locked_replacement_at_each_utf16_alignment(self):
        for length in range(4):
            target = self.state / ('x' * length + 'data.img')
            candidate = self.state / 'candidate'
            target.write_bytes(b'original')
            candidate.write_bytes(b'verified')
            with self.subTest(length=length), recover.exclusive(target) as original:
                recover.replace_disk(candidate, target)
                self.assertEqual(original.read(), b'original')
                self.assertEqual(target.read_bytes(), b'verified')
                self.assertFalse(candidate.exists())

    def test_candidate_only_data_in_a_source_hole_is_not_ignored(self):
        candidate = self.state / 'candidate'
        candidate.write_bytes(b'cache' + b'bad' + bytes(len(self.contents) - 8))
        with self.disk.open('rb') as source, patch.object(recover, 'ranges', side_effect=[[(0, 5)], [(0, 8)]]):
            with self.assertRaisesRegex(RuntimeError, 'differs'):
                recover.compare(source, candidate)

    def test_large_trailing_hole_is_not_allocated(self):
        with self.disk.open('r+b') as source:
            source.truncate(32 * 2**20)
            candidate = self.state / 'candidate'
            candidate.touch()
            with patch.object(recover, 'MIN_FREE', 0):
                recover.sparse_copy(source, candidate)
            recover.compare(source, candidate)
            self.assertLess(host_storage.allocated(candidate), 2**20)

    def test_bad_copy_and_failed_replace_leave_original(self):
        inode = self.disk.stat().st_ino
        for failure in (patch.object(recover, 'sparse_copy', side_effect=lambda source, target: target.write_bytes(b'bad')),
                        patch.object(recover, 'replace_disk', side_effect=PermissionError)):
            with failure, patch.object(recover, 'MIN_FREE', 0), self.assertRaises((RuntimeError, PermissionError)):
                recover.compact(self.state)
            self.assertEqual(self.disk.stat().st_ino, inode)
            self.assertEqual(self.disk.read_bytes(), self.contents)
            self.assertFalse(list(self.state.glob('.recover-*')))

    def test_installed_state_and_snapshots_are_never_compacted(self):
        with self.assertRaisesRegex(RuntimeError, 'installed'):
            recover.check_state(self.state / 'installed')
        snapshots = self.state / 'vm/snapshots'
        snapshots.mkdir(parents=True)
        (snapshots / 'vl.test').touch()
        with self.assertRaisesRegex(RuntimeError, 'snapshots'):
            recover.compact(self.state)
        self.assertEqual(self.disk.read_bytes(), self.contents)

    def test_live_linked_and_non_mock_disks_are_refused(self):
        descriptor = self.state / 'environment.json'
        descriptor.touch()
        with self.assertRaisesRegex(RuntimeError, 'Stop'):
            recover.compact(self.state)
        descriptor.unlink()
        extra = self.state / 'another.img'
        os.link(self.disk, extra)
        with self.assertRaisesRegex(RuntimeError, 'hard links'):
            recover.compact(self.state)
        extra.unlink()
        with self.disk.open('rb'), self.assertRaises((OSError, RuntimeError)):
            with recover.exclusive(self.disk):
                self.fail('An open disk must not be replaced.')
        self.identity.write_text(json.dumps(dict(backend='https://example.invalid', arcade_id='test')))
        with self.assertRaisesRegex(RuntimeError, 'mock'):
            recover.compact(self.state)
        self.assertEqual(self.disk.read_bytes(), self.contents)

    def test_new_identity_takes_precedence_over_frozen_trial(self):
        current = self.state / 'enrollment.json'
        current.write_text(json.dumps(dict(backend='http://127.0.0.1:18780', arcade_id='current')))
        with self.assertRaisesRegex(RuntimeError, 'identity'):
            recover.finish_trial(self.state, 'test')
        self.assertTrue(self.disk.exists())
        with patch('shutil.disk_usage', side_effect=[Mock(free=10), Mock(free=20)]):
            recover.finish_trial(self.state, 'current')
        self.assertEqual((self.state / 'identity-backup' / current.name).read_bytes(), current.read_bytes())

    def test_clean_trial_requires_identity_and_backups(self):
        with self.assertRaisesRegex(RuntimeError, 'identity'):
            recover.finish_trial(self.state, 'other')
        self.assertTrue(self.disk.exists())
        with patch('shutil.disk_usage', side_effect=[Mock(free=10), Mock(free=20)]):
            recover.finish_trial(self.state, 'test')
        self.assertFalse(self.disk.exists())
        for name in ('config.json', 'enrolment.json'):
            self.assertEqual((self.state / name).read_bytes(), (self.state / 'identity-backup' / name).read_bytes())


class BuildTests(unittest.TestCase):
    def test_only_old_disposable_tags_and_exited_compilers(self):
        image = {'Created': '2025-01-01T00:00:00Z', 'Config': {'Labels': {build.LABEL: 'image'}},
                 'RepoTags': ['gamer-image:trial-abcdef0']}
        container = {'Name': '/gamer-compiler-test', 'State': {'Status': 'exited', 'FinishedAt': image['Created']},
                     'Config': {'Labels': {build.LABEL: 'compiler'}}}
        for kind, item, expected in (
            ('image', image, True), ('image', dict(image, Config={}), False),
            ('image', dict(image, RepoTags=['gamer-image:g9-abcdef0']), False),
            ('image', dict(image, RepoTags=image['RepoTags'] + ['gamer-image:g10-abcdef0']), False),
            ('image', dict(image, Created='2099-01-01T00:00:00Z'), False),
            ('container', container, True), ('container', dict(container, State={'Status': 'running'}), False),
            ('container', dict(container, Name='/other'), False)):
            with self.subTest(kind=kind, item=item), patch.object(build, 'output', side_effect=['abc', json.dumps([item])]):
                self.assertEqual(list(build.disposable(kind)), [['docker', kind, 'rm', 'abc']] if expected else [])

    def test_cache_never_prunes_shared_builders_or_records(self):
        with patch.object(build, 'output', return_value='{"Name":"default","Driver":"docker"}'), self.assertRaises(RuntimeError):
            list(build.cache_commands())
        records = '\n'.join(json.dumps(dict(ID=name, Reclaimable=free, Shared=shared)) for name, free, shared in (
            ('abc', True, False), ('def', True, True), ('ghi', False, False)))
        with patch.object(build, 'output', side_effect=['{"Name":"gamer-trials","Driver":"docker-container"}', records]):
            command, = build.cache_commands()
        self.assertIn('id=abc', command)
        self.assertIn('until=168h', command)
        self.assertIn('gamer-trials', command)

    def test_preview_does_not_delete_and_failed_build_reports_memory(self):
        options = argparse.Namespace(volume=Path.cwd(), action='retire', cache=False, apply=False)
        with (patch.dict(os.environ, DOCKER_CONTEXT='', DOCKER_HOST='unix:///test'),
              patch.object(build, 'disposable', return_value=[['docker', 'image', 'rm', 'abc']]),
              patch.object(build, 'memory', return_value={}) as memory, patch.object(subprocess, 'run') as remove):
            build.maintain(options)
            remove.assert_not_called()
            options.action = 'run'
            options.command = ['missing']
            with patch.object(subprocess, 'call', return_value=7):
                self.assertEqual(build.maintain(options), 7)
            self.assertEqual(memory.call_count, 2)

    def test_remote_engine_is_not_a_local_cleanup_target(self):
        options = argparse.Namespace(volume=Path.cwd(), action='retire', cache=True, apply=True)
        with patch.dict(os.environ, DOCKER_CONTEXT='', DOCKER_HOST='ssh://example.invalid'), self.assertRaisesRegex(RuntimeError, 'local Docker'):
            build.maintain(options)

    def test_mac_uses_physical_footprint_of_docker_raw_owner(self):
        with (patch.object(sys, 'platform', 'darwin'), patch.object(build, 'output', side_effect=[
            '12526305280', 'p123\nn/other\np456\nn/disk/Docker.raw',
            'Physical footprint: 1.0G\nPhysical footprint (peak): 12.0G']) as command):
            self.assertEqual(build.memory(), {'docker_capacity_bytes': 12526305280, 'docker_vm_physical_footprint': '1.0G'})
            command.assert_called_with('vmmap', '-summary', '456')
