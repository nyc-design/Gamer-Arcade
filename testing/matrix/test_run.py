import base64
import csv
import io
import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import run


CAGE_DIGEST = 'b4047333e5a0bd81a08f2902ffaa1726077fe3c52fba2774e4183ba5e4c745dc'


@patch.multiple(run, WINDOWS=False, MAC=False)
class MatrixTests(unittest.TestCase):
    def test_guest_space_check_uses_the_writable_disk_volume(self):
        with (tempfile.TemporaryDirectory() as directory, patch.object(run, 'STATE', Path(directory) / 'state'),
              patch('shutil.disk_usage') as usage):
            usage.return_value.free = 32 * 2**30
            self.assertTrue(run.storage_ready())
            usage.assert_called_once_with(run.STATE.parent)
            run.STATE.mkdir()
            usage.return_value.free -= 1
            self.assertFalse(run.storage_ready())
            usage.assert_called_with(run.STATE)

    def test_low_space_stops_direct_trials_before_starting_services(self):
        with patch.object(run, 'storage_ready', return_value=False), patch.object(run, 'start') as start:
            with self.assertRaisesRegex(run.InvalidRun, '32 GiB'):
                run.connect(None, {})
            start.assert_not_called()

    def test_storage_report_runs_after_failed_shutdown(self):
        with tempfile.TemporaryDirectory() as folder, patch('sys.stderr', new_callable=io.StringIO) as log:
            state = Path(folder)

            def fail_shutdown():
                (state / 'data.img').write_bytes(b'pending')
                raise run.InvalidRun('shutdown')

            def connect(stack, environment):
                stack.callback(fail_shutdown)

            with (patch.object(run, 'BUILD', state), patch.object(run, 'ROOT', state),
                  patch.object(run, 'STATE', state), patch.object(run, 'connect', connect),
                  patch.object(run, 'PROBE', Path(__file__)),
                  patch.object(run, 'preflight', return_value=([], {'cemu': ({}, [])})),
                  patch.object(run, 'storage_ready', return_value=True), patch.object(run, 'report'),
                  patch.object(run, 'run_case', side_effect=run.InvalidRun('sample')),
                  patch.object(sys, 'argv', ['run.py', 'full', '--lane', 'gamer', '--only', 'cemu']),
                  self.assertRaisesRegex(run.InvalidRun, 'shutdown')):
                run.main()
            records = [json.loads(line) for line in log.getvalue().splitlines()]
            self.assertTrue(any(row['storage'].startswith('guest ') and 'after' in row for row in records))
            self.assertEqual(records[-1]['storage'], 'matrix')
            self.assertGreater(records[-1]['allocation_delta_bytes'], 0)

    def test_space_lost_between_samples_blocks_the_next_guest_case(self):
        with (tempfile.TemporaryDirectory() as directory, patch.object(run, 'BUILD', Path(directory)),
              patch.object(run, 'ROOT', Path(directory)), patch.object(run, 'PROBE', Path(__file__)),
              patch.object(run, 'STATE', Path(directory) / 'state'), patch.object(run, 'connect'),
              patch.object(run, 'preflight', return_value=([], {'cemu': ({}, [])})),
              patch.object(run, 'storage_ready', side_effect=[True, False]), patch.object(run, 'run_case') as launch,
              patch.object(run, 'report') as report, patch('sys.stdout', new_callable=io.StringIO),
              patch.object(sys, 'argv', ['run.py', 'full', '--lane', 'gamer', '--only', 'cemu'])):
            launch.side_effect = lambda case, session: case.update(status='PASS')
            self.assertEqual(run.main(), 1)
            launch.assert_called_once()
            blocked = report.call_args.args[0]
            self.assertEqual((blocked['status'], blocked['notes']), ('BLOCKED', run.SPACE_WARNING))

    def test_manifest_pins_the_selected_runtime_from_gamer_arcade(self):
        tag = 'gamer-runtime-windows-test'
        arguments = ['make-manifest.py', 'gamer-image-test', '--windows-runtime', tag]
        archive = 'winq-emu-alpha10-portable.zip'
        assets = {'assets': [{'name': archive, 'state': 'uploaded', 'digest': 'sha256:' + 'a' * 64}]}
        files = ['gamer-amd64-' + name for name in ('vmlinuz', 'initramfs.img', 'rootfs.qcow2.part00')]
        image = {'assets': [dict(name=name, state='uploaded', digest='sha256:' + 'b' * 64) for name in files]}
        listing = '\n'.join('b' * 64 + '  ' + name for name in files)
        with (patch.object(sys, 'argv', arguments), patch('sys.stdout', new_callable=io.StringIO) as output,
              patch('subprocess.check_output', side_effect=[json.dumps(image), listing, json.dumps(assets)])):
            runpy.run_path(str(run.SOURCE / 'scripts/make-manifest.py'))
        targets = json.loads(output.getvalue())['targets']
        runtime = targets['windows-x86_64']['runtime']
        self.assertEqual(runtime['version'], tag)
        self.assertEqual(runtime['files'][0]['url'], f'https://github.com/nyc-design/Gamer-Arcade/releases/download/{tag}/{archive}')
        self.assertEqual(runtime['files'][0]['sha256'], 'a' * 64)
        self.assertNotIn('runtime', targets['linux-x86_64'])

    def test_manifest_refuses_incomplete_or_changed_release_assets(self):
        names = ['gamer-arm64-' + name for name in ('vmlinuz', 'initramfs.img', 'rootfs.qcow2.part00', 'rootfs.qcow2.part01')]
        for problem in ('download', 'missing part', 'gap', 'mismatch', 'duplicate', 'missing checksum', 'empty'):
            with self.subTest(problem=problem):
                files = names.copy()
                if problem == 'gap':
                    files[-1] = 'gamer-arm64-rootfs.qcow2.part02'
                listing = ['a' * 64 + '  ' + name for name in files]
                if problem == 'missing part':
                    files.pop()
                if problem == 'missing checksum':
                    listing.pop()
                if problem == 'duplicate':
                    listing.append(listing[0])
                if problem == 'empty':
                    files.clear()
                digest = 'b' * 64 if problem == 'mismatch' else 'a' * 64
                image = {'assets': [dict(name=name, state='uploaded', digest='sha256:' + digest) for name in files]}
                failure = subprocess.CalledProcessError(1, 'gh')
                responses = [json.dumps(image), failure if problem == 'download' else '\n'.join(listing)]
                with (patch.object(sys, 'argv', ['make-manifest.py', 'gamer-image-test']),
                      patch('sys.stdout', new_callable=io.StringIO) as output, patch('sys.stderr', new_callable=io.StringIO),
                      patch('subprocess.check_output', side_effect=responses),
                      self.assertRaises(subprocess.CalledProcessError if problem == 'download' else SystemExit)):
                    runpy.run_path(str(run.SOURCE / 'scripts/make-manifest.py'))
                self.assertEqual(output.getvalue(), '')

    def test_linux_spot_is_opt_in_and_requires_budget(self):
        script = Path(run.__file__).with_name('linux_spot.py')
        for arguments, status in [([], 0), (['--execute'], 2), (['--execute', '--remaining-cents', '74'], 2)]:
            with (patch.object(sys, 'argv', [str(script), '--project', 'test-project', *arguments]),
                  patch('sys.stdout', new_callable=io.StringIO), patch('sys.stderr', new_callable=io.StringIO),
                  patch.object(subprocess, 'run') as command, self.assertRaises(SystemExit) as exit_status):
                runpy.run_path(str(script))
            self.assertEqual(exit_status.exception.code, status)
            command.assert_not_called()

    def test_cage_rejects_an_unreviewed_binary_before_provisioning(self):
        script = Path(run.__file__).with_name('linux_spot.py')
        arguments = [str(script), '--project', 'test-project', '--execute', '--remaining-cents', '199', '--cage', str(script)]
        with (patch.object(sys, 'argv', arguments), patch('sys.stderr', new_callable=io.StringIO) as error,
              patch.object(subprocess, 'run') as command, self.assertRaises(SystemExit) as result):
            runpy.run_path(str(script))
        self.assertEqual(result.exception.code, 2)
        self.assertIn('reviewed amd64 Cage build', error.getvalue())
        command.assert_not_called()

    def test_cage_preparation_uses_the_shared_root_without_provisioning(self):
        script = Path(run.__file__).with_name('linux_spot.py')
        for flags, version in [([], '21'), (['--cage', str(script)], '27')]:
            arguments = [str(script), '--project', 'test-project', '--prepare', *flags]
            with (patch.object(sys, 'argv', arguments), patch('sys.stdout', new_callable=io.StringIO),
                  patch('hashlib.sha256') as digest, patch.object(subprocess, 'run') as command,
                  self.assertRaises(SystemExit) as result):
                digest.return_value.hexdigest.return_value = CAGE_DIGEST

                def prepare(argv, **kwargs):
                    if argv[0] == 'x86_64-linux-gnu-gcc':
                        Path(argv[-1]).write_bytes(b'fixture')
                        return
                    self.assertEqual(argv[:2], ['bash', '-n'])
                    payload = Path(argv[2]).read_text()
                    self.assertIn(f'gamer-image-{version}/gamer-amd64-rootfs.qcow2.part00', payload)
                    self.assertIn(f'grep -Fx gamer-image-{version} ', payload)
                    session = (run.SOURCE / 'hosts/linux/cage-session.sh').read_bytes()
                    self.assertEqual(base64.b64encode(session).decode('ascii') in payload, bool(flags))
                    self.assertIn('trial=cage' if flags else 'trial=pixels', payload)
                    if flags:
                        self.assertIn('if [[ $trial == cage ]]; then break; fi', payload)
                        self.assertIn(b'PUNKTFUNK_COMPOSITOR=hyprland', session)
                        self.assertIn(b'PUNKTFUNK_ZEROCOPY=1', session)
                        self.assertIn(b'close_fds=True', session)
                        for required in ('--no-new-privs', '--userns 9', '--unshare-net', '--cap-drop ALL',
                                         '--ro-bind "$root" /', '--reuid=1000', 'tar --force-local',
                                         '--perms 1777 --tmpfs /dev/shm', 'test -w /dev/shm',
                                         '/usr/bin/printf', '/run/desktop/cage-session.sh', 'punktfunk-host spike',
                                         'libnvidia-encode libnvcuvid', 'ctypes.CDLL("libnvidia-encode.so.1")',
                                         'PUNKTFUNK_ENCODER=nvenc', 'NVENC CUDA session ready', 'punktfunk-core loopback:'):
                            self.assertIn(required, payload)
                        self.assertLess(payload.index('--perms 0755 --dir /dev/dri'),
                                        payload.index('"${devices[@]}"', payload.index('stage=desktop-namespace')))
                        self.assertNotIn('SESSION_SHA256', payload)
                        self.assertNotIn('CAGE_DATA', payload)
                        self.assertNotIn('CAGE_SHA256', payload)
                        self.assertNotIn('cage-0.3.1', payload)
                command.side_effect = prepare
                runpy.run_path(str(script))
            self.assertEqual(result.exception.code, 0)
            self.assertEqual(command.call_count, 1 if flags else 2)

    @unittest.skipUnless(sys.platform.startswith('linux'), 'The Spot coordinator uses a Linux file lock.')
    def test_client_requires_pinned_probe_and_both_sessions(self):
        script = Path(run.__file__).with_name('linux_spot.py')
        arguments = [str(script), '--project', 'test-project', '--cage', str(script), '--client', str(script),
                     '--execute', '--remaining-cents', '199']
        with (tempfile.TemporaryDirectory() as directory, patch.object(run, 'BUILD', Path(directory)),
              patch.object(sys, 'argv', arguments), patch('sys.stdout', new_callable=io.StringIO),
              patch('sys.stderr', new_callable=io.StringIO), patch('signal.signal'), patch('time.sleep'),
              patch.object(subprocess, 'check_output', return_value=b'[]'), patch.object(subprocess, 'run') as command):
            with self.assertRaises(SystemExit) as rejected:
                runpy.run_path(str(script))
            self.assertEqual(rejected.exception.code, 2)
            command.assert_not_called()
            markers = ['isolation', 'native-sharing', 'cage', 'hyprland', 'pipewire', 'desktop',
                       'client', 'input', 'audio', 'decode', 'save', 'restore', 'teardown']
            for missing in [*markers[6:], None]:
                parts = []
                rows = [f'GAMER_P01 gamer {name}=pass' for name in markers[:10]]
                rows += [f'GAMER_P01 gamer {name}=pass' for name in markers if name != missing]
                rows.extend(['GAMER_P01 gamer desktop exit=0'] * 2)
                rows.extend(['GAMER_P01 sent_bytes=5000000', 'GAMER_P01 finished=0 stage=complete'])

                def simulate(argv, **kwargs):
                    if 'add-metadata' in argv:
                        parts.append(Path(argv[-1].split('=', 2)[-1]).read_bytes())
                    if 'get-serial-port-output' in argv:
                        output = f'GAMER_P01 gamer request={len(parts)}' if len(parts) < 2 else '\n'.join(rows)
                        return subprocess.CompletedProcess(argv, 0, output.encode())

                command.side_effect = simulate
                with (patch('hashlib.sha256') as digest, patch('lzma.compress', return_value=b'x' * 200000),
                      self.assertRaises(SystemExit) as result):
                    digest.return_value.hexdigest.side_effect = [
                        '44173458c22074eba0ec69587ad20c157eaa1a2fb21a550e6232a2381080818c', *([CAGE_DIGEST] * 5)]
                    runpy.run_path(str(script))
                self.assertEqual(result.exception.code, int(missing is not None))
                self.assertEqual([part[:2] for part in parts], [b'0:', b'1:'])
                self.assertEqual(base64.b64decode(b''.join(part[2:] for part in parts)), b'x' * 200000)

    @unittest.skipUnless(sys.platform.startswith('linux'), 'The Spot coordinator uses a Linux file lock.')
    def test_cage_requires_desktop_evidence_without_reporting_device_checks(self):
        script = Path(run.__file__).with_name('linux_spot.py')
        arguments = [str(script), '--project', 'test-project', '--cage', str(script), '--execute', '--remaining-cents', '199']
        desktop = [f'GAMER_P01 gamer {stage}=pass' for stage in (
            'isolation', 'native-sharing', 'cage', 'hyprland', 'pipewire', 'desktop', 'workload', 'spike')]
        with (tempfile.TemporaryDirectory() as directory, patch.object(run, 'BUILD', Path(directory)),
              patch.object(sys, 'argv', arguments), patch('sys.stdout', new_callable=io.StringIO),
              patch('signal.signal'), patch('time.sleep'), patch.object(subprocess, 'check_output', return_value=b'[]'),
              patch.object(run, 'report') as report, patch.object(subprocess, 'run') as command):
            for markers, status in [(desktop[:-1], 1), (desktop[:-2] + desktop[-1:], 1), (desktop, 0)]:
                rows = [*markers, 'GAMER_P01 gamer desktop exit=0', 'GAMER_P01 sent_bytes=5000000',
                        'GAMER_P01 finished=0 stage=complete']
                serial = subprocess.CompletedProcess([], 0, '\n'.join(rows).encode())
                with (patch('hashlib.sha256') as digest, self.assertRaises(SystemExit) as result):
                    digest.return_value.hexdigest.return_value = CAGE_DIGEST
                    command.side_effect = [None, None, serial, None]
                    runpy.run_path(str(script))
                self.assertEqual(result.exception.code, status)
                report.assert_not_called()

    @unittest.skipUnless(sys.platform.startswith('linux'), 'The Spot coordinator uses a Linux file lock.')
    def test_linux_spot_reserves_before_launch_and_cleans_up_on_failure(self):
        script = Path(run.__file__).with_name('linux_spot.py')
        arguments = [str(script), '--project', 'test-project', '--execute', '--remaining-cents', '199']
        with (tempfile.TemporaryDirectory() as directory, patch.object(run, 'BUILD', Path(directory)),
              patch.object(sys, 'argv', arguments), patch('sys.stdout', new_callable=io.StringIO),
              patch('sys.stderr', new_callable=io.StringIO), patch('signal.signal'), patch('time.sleep'),
              patch.object(subprocess, 'check_output', return_value=b'[]') as inventory,
              patch.object(subprocess, 'run') as command):
            for failed in (False, True):
                markers = [f'GAMER_P01 {lane} {tool} exit=0' for lane in ('native', 'gamer')
                           for tool in ('vulkaninfo', 'eglinfo', 'vainfo', 'texel', 'pixels')]
                markers.extend(['private boot text GAMER_P01 native deviceName = Tesla T4',
                                'GAMER_P01 native vulkan-pixels=pass vendor=0x10de type=2 device=Tesla T4',
                                'GAMER_P01 native texel-views=pass renderer=Tesla T4/PCIe/SSE2',
                                'GAMER_P01 gamer deviceName = Tesla T4',
                                'GAMER_P01 gamer vulkan-pixels=pass vendor=0x10005 type=4 device=llvmpipe',
                                'GAMER_P01 gamer texel-views=pass renderer=llvmpipe (LLVM)',
                                'GAMER_P01 sent_bytes=8000000', 'GAMER_P01 finished=0 stage=complete'])
                serial = subprocess.CompletedProcess([], 0, '\n'.join(markers).encode())
                def compile_probe(arguments, **kwargs):
                    self.assertEqual(arguments[0], 'x86_64-linux-gnu-gcc')
                    Path(arguments[-1]).write_bytes(b'fixture')
                    command.side_effect = [None, None, subprocess.TimeoutExpired('serial', 45) if failed else serial, None]

                command.side_effect = compile_probe
                if failed:
                    with self.assertRaises(subprocess.TimeoutExpired):
                        runpy.run_path(str(script))
                else:
                    with self.assertRaises(SystemExit) as result:
                        runpy.run_path(str(script))
                    self.assertEqual(result.exception.code, 1)
                    self.assertNotIn('private', next(Path(directory).rglob('*.log')).read_text())
                    with next(Path(directory).rglob('*.csv')).open() as ledger:
                        rows = list(csv.DictReader(ledger))
                    self.assertEqual([row['status'] for row in rows], ['UNMATCHED', 'UNMATCHED', 'BLOCKED', 'BLOCKED'])
                    self.assertTrue(all(not row['app_fps'] and not row['present_api'] for row in rows))
                create, _, delete = [call.args[0] for call in command.call_args_list[-3:]]
                for flag in ('--provisioning-model=SPOT', '--max-run-duration=2h', '--instance-termination-action=DELETE',
                             '--boot-disk-auto-delete', '--no-service-account', '--accelerator=type=nvidia-tesla-t4,count=1'):
                    self.assertIn(flag, create)
                self.assertEqual(delete[5:7], ['delete', create[6]])
                self.assertIn('--delete-disks=all', delete)
                self.assertEqual([call.args[0][4] for call in inventory.call_args_list[-2:]], ['instances', 'disks'])
            entries = next(Path(directory).rglob('reservations')).read_text().splitlines()
            self.assertEqual(len(entries), 3)
            self.assertEqual(entries[1], f'settled {entries[0].split()[3]} 1 8000000 2')
            self.assertTrue(entries[2].endswith(' 75'))
            command.reset_mock()
            with self.assertRaises(SystemExit):
                runpy.run_path(str(script))
            command.assert_not_called()

    @unittest.skipUnless(sys.platform.startswith('linux'), 'The Spot coordinator uses a Linux file lock.')
    def test_spot_budget_accounts_for_verified_runs_without_resetting_legacy_holds(self):
        script = Path(run.__file__).with_name('linux_spot.py')
        with (tempfile.TemporaryDirectory() as directory, patch.object(run, 'BUILD', Path(directory)),
              patch('sys.stderr', new_callable=io.StringIO), patch.object(subprocess, 'run') as command):
            ledger = Path(directory) / 'matrix-results/linux-spot/reservations'
            ledger.parent.mkdir(parents=True)
            legacy = '1 test-project us-central1-b first 75\n2 test-project us-central1-b second 75\n'
            receipts = 'settled first 240 5000000 3\nsettled second 210 8000000 3\n'
            for data, status, expected in [(legacy, 0, '150 reserved, 49 available'),
                                           (legacy + receipts, 0, '6 estimated, 0 reserved, 193 available'),
                                           (legacy + receipts * 2, 2, ''), (legacy + receipts[:-1], 2, ''),
                                           (legacy + 'settled second 210 8000000 0\n', 2, ''), ('bad\n', 2, '')]:
                ledger.write_text(data)
                with (patch.object(sys, 'argv', [str(script), '--project', 'test-project', '--budget']),
                      patch('sys.stdout', new_callable=io.StringIO) as output, self.assertRaises(SystemExit) as result):
                    runpy.run_path(str(script))
                self.assertEqual(result.exception.code, status)
                self.assertIn(expected, output.getvalue())
                self.assertEqual(ledger.read_text(), data)
            command.assert_not_called()

    @unittest.skipUnless(sys.platform.startswith('linux'), 'The Spot coordinator uses a Linux file lock.')
    def test_spot_releases_only_after_verified_cleanup_and_enforces_cumulative_limit(self):
        script = Path(run.__file__).with_name('linux_spot.py')
        arguments = [str(script), '--project', 'test-project', '--execute', '--remaining-cents', '199']
        serial = subprocess.CompletedProcess([], 0, b'GAMER_P01 sent_bytes=5000000\nGAMER_P01 finished=1 stage=desktop')
        with (tempfile.TemporaryDirectory() as directory, patch.object(run, 'BUILD', Path(directory)),
              patch.object(sys, 'argv', arguments), patch('sys.stdout', new_callable=io.StringIO),
              patch('sys.stderr', new_callable=io.StringIO), patch('signal.signal'), patch('time.sleep'),
              patch.object(Path, 'read_bytes', return_value=b'fixture'), patch.object(subprocess, 'run') as command,
              patch.object(subprocess, 'check_output') as inventory):
            ledger = Path(directory) / 'matrix-results/linux-spot/reservations'
            # A two-hour estimate is 53 cents for the VM, disk and IP, plus one cent for transfer.
            for attempt in range(3):
                command.side_effect = [None, None, None, serial, None]
                inventory.side_effect = [b'[]', b'[]']
                with patch('time.monotonic', side_effect=[0, 1, 7200]), self.assertRaisesRegex(SystemExit, 'setup or probe failed'):
                    runpy.run_path(str(script))
                self.assertEqual(ledger.read_text().count(' 7200 5000000 54\n'), attempt + 1)
            command.reset_mock()
            with self.assertRaises(SystemExit):
                runpy.run_path(str(script))
            command.assert_not_called()
            # Start a separate fixture to model an unsuccessful cleanup with a surviving disk.
            with tempfile.TemporaryDirectory() as failed, patch.object(run, 'BUILD', Path(failed)):
                command.side_effect = [None, None, None, serial, None]
                inventory.side_effect = [b'[]', b'[{"name":"leftover"}]']
                with self.assertRaisesRegex(SystemExit, 'Cleanup is incomplete'):
                    runpy.run_path(str(script))
                self.assertNotIn('settled', next(Path(failed).rglob('reservations')).read_text())

    def test_endpoint_requires_a_client_and_reviewed_builds_before_reserving(self):
        script = Path(run.__file__).with_name('linux_spot.py')
        arguments = [str(script), '--project', 'test-project', '--execute', '--remaining-cents', '199',
                     '--endpoint', str(script.parent)]
        with (patch.object(sys, 'argv', arguments), patch('sys.stderr', new_callable=io.StringIO),
              patch.object(subprocess, 'run') as command):
            with self.assertRaises(SystemExit) as rejected:
                runpy.run_path(str(script))
            self.assertEqual(rejected.exception.code, 2)
            arguments.extend(['--client', str(script), '--cage', str(script)])
            with (patch.object(Path, 'read_bytes', return_value=b'unreviewed'), patch('hashlib.sha256') as digest,
                  self.assertRaises(SystemExit) as rejected):
                digest.return_value.hexdigest.side_effect = [
                    '44173458c22074eba0ec69587ad20c157eaa1a2fb21a550e6232a2381080818c', 'invalid']
                runpy.run_path(str(script))
            self.assertEqual(rejected.exception.code, 2)
            command.assert_not_called()

    def test_fast_scope_and_resume(self):
        cases = list(run.select_cases('fast', run.FAST, set()))
        self.assertEqual(len(cases), 8)
        self.assertEqual(len({case['pair_id'] for case in cases}), 8)
        first = cases[0]
        self.assertTrue(first['pair_id'].startswith('21-upgrades2-'))
        for previous in ('21-upgrades1-', '21-storage4-', '21-sessions1-', '21-scanline1-', '21-draw5-',
                         '21-draw4-', '21-draw3-', '21-recovery3-', '21-recovery2-'):
            frozen = first['pair_id'].replace('21-upgrades2-', previous)
            self.assertEqual(list(run.select_cases('fast', run.FAST, {(frozen, 1)})), cases)
        self.assertEqual(list(run.select_cases('fast', run.FAST, {(first['pair_id'], 1)})), cases[1:])
        self.assertEqual({case['requested_api'] for case in cases if case['fixture_id'] == 'eden'}, {'vulkan'})

    def test_eden_opengl_exception_is_limited_to_mac_and_windows(self):
        for mac, windows in ((True, False), (False, True), (False, False)):
            with (self.subTest(mac=mac, windows=windows), tempfile.TemporaryDirectory() as directory,
                  patch.object(run, 'MAC', mac), patch.object(run, 'WINDOWS', windows),
                  patch.object(run, 'BUILD', Path(directory)), patch.object(run, 'ROOT', Path(directory)),
                  patch.object(run, 'PROBE', Path(__file__)), patch.object(run, 'STATE', Path(directory) / 'state'),
                  patch.object(run, 'preflight', return_value=([], {'eden': ({}, [])})),
                  patch.object(run, 'connect'), patch.object(run, 'storage_ready', return_value=True),
                  patch.object(run, 'run_case') as launch, patch('sys.stdout', new_callable=io.StringIO),
                  patch.object(sys, 'argv', ['run.py', 'check', '--lane', 'gamer', '--only', 'eden'])):
                self.assertEqual(run.main(), 0)
                with next(Path(directory).rglob('*.csv')).open() as stream:
                    rows = {row['requested_api']: row for row in csv.DictReader(stream)}
                self.assertEqual(rows['vulkan']['status'], 'UNMATCHED')
                self.assertEqual(rows['opengl']['status'], 'BLOCKED' if mac or windows else 'UNMATCHED')
                if mac or windows:
                    self.assertIn('E10', rows['opengl']['notes'])
                launch.assert_not_called()
                sys.argv[1] = 'full'
                launch.side_effect = lambda case, session: case.update(status='PASS', notes='mock launch')
                self.assertEqual(run.main(), 1)  # Missing presets still block the shaded Vulkan samples.
                self.assertEqual([call.args[0]['requested_api'] for call in launch.call_args_list],
                                 ['vulkan'] if mac or windows else ['vulkan', 'opengl'])

    def test_scanline_requires_the_staged_preset_and_shader(self):
        with (tempfile.TemporaryDirectory() as directory, patch.object(run, 'BUILD', Path(directory)),
              patch.object(run, 'ROOT', Path(directory)), patch.object(run, 'PROBE', Path(__file__)),
              patch.object(run, 'preflight', return_value=([], {'cemu': ({}, [])})),
              patch.object(run, 'connect'), patch.object(run, 'storage_ready', return_value=True),
              patch.object(run, 'STATE', Path(directory) / 'state'), patch.object(run, 'run_case') as launch,
              patch('sys.stdout', new_callable=io.StringIO),
              patch('sys.argv', ['run.py', 'full', '--lane', 'gamer', '--only', 'cemu'])):
            folder = run.ROOT / 'presets'
            folder.mkdir()
            for asset in (run.SOURCE / 'shader-common/presets').glob('gamer-scanline.*'):
                (folder / asset.name).write_bytes(asset.read_bytes())
            launch.side_effect = lambda case, session: case.update(status='PASS', notes='mock launch')
            run.main()
            shaded = [call.args[1]['presets']['scanline'] for call in launch.call_args_list
                      if call.args[0]['preset'] == 'scanline']
            self.assertEqual(shaded, ['gamer-scanline.slangp'] * 2)
            (folder / 'gamer-scanline.slang').write_text('wrong shader')
            launch.reset_mock()
            run.main()
            self.assertNotIn('scanline', [call.args[0]['preset'] for call in launch.call_args_list])

    def test_all_workloads_and_profiles(self):
        full = list(run.select_cases('full', run.CASES, set()))
        self.assertEqual(set(run.CASES), {case['fixture_id'] for case in full})
        self.assertEqual({case['preset'] for case in full if case['fixture_id'] == 'eden'}, {'plain', 'top-half', 'scanline'})
        uncapped = [case for case in full if case['speed_limit'] == 'uncapped']
        self.assertEqual({case['fixture_id'] for case in uncapped}, {'dolphin'})
        self.assertEqual({case['refresh_hz'] for case in uncapped}, {'', 165})
        self.assertEqual(len(uncapped), 4)
        for profile, seconds in [('benchmark', 20), ('exhaustive', 60)]:
            timed = list(run.select_cases(profile, ['dolphin'], set()))
            self.assertEqual({case['seconds'] for case in timed}, {seconds})
            self.assertEqual({case['refresh_hz'] for case in timed}, {'', 60, 165})
            self.assertEqual({case['sample'] for case in timed}, {1, 2, 3})

    def test_retroarch_pixel_paths_use_the_same_game_and_distinct_pinned_cores(self):
        self.assertEqual(run.CASES['retroarch'], run.CASES['retroarch32'])
        with tempfile.TemporaryDirectory() as directory, patch.object(run, 'ROOT', Path(directory)):
            (run.ROOT / 'Cores').mkdir()
            for name, core in run.CORES.items():
                (run.ROOT / core).write_bytes(b'wrong core')
                for api in run.DUAL:
                    arguments, config = run.recipe(name, api, 'normal')
                    self.assertEqual(arguments[-1], run.MOUNT + core)
                    self.assertIn('"vulkan"' if api == 'vulkan' else '"gl"', config[1])
                _, inventory = run.preflight('windows-x86_64', [name])
                self.assertIn('wrong RetroArch core build', inventory[name][1])

    def test_duckstation_stages_the_selected_renderer_in_the_isolated_config_home(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for relative in run.REQUIRED['duckstation']:
                source = root / relative
                source.parent.mkdir(parents=True, exist_ok=True)
                source.write_bytes(b'fixture')
            for api, renderer in [('vulkan', 'Vulkan'), ('opengl', 'OpenGL')]:
                profile = root / api
                _, config = run.recipe('duckstation', api, 'normal')
                settings = [str(profile), directory, 'duckstation', run.REQUIRED['duckstation'], config, None]
                script = run.PREPARE.replace('PARAMETERS', repr(json.dumps(settings)))
                subprocess.run([sys.executable, '-c', script], check=True, capture_output=True)
                contents = (profile / '.config/duckstation/settings.ini').read_text()
                self.assertIn('NoDesktopFile = true', contents)
                self.assertIn('Renderer = ' + renderer, contents)
                self.assertIn('SearchDirectory = ' + run.MOUNT + 'Firmware/Playstation BIOS', contents)

    def test_cemu_registration_uses_the_single_core_recompiler_only_on_x86_64(self):
        with tempfile.TemporaryDirectory() as directory:
            for machine in ('x86_64', 'aarch64'):
                for api, renderer in [('vulkan', 1), ('opengl', 0)]:
                    profile = Path(directory) / machine / api
                    _, config = run.recipe('cemu', api, 'normal')
                    settings = [str(profile), directory, 'cemu', [], config, None]
                    script = run.PREPARE.replace('PARAMETERS', repr(json.dumps(settings)))
                    with patch('platform.machine', return_value=machine), patch('builtins.print'):
                        exec(script, {})
                    folder = profile / '.config/Cemu'
                    self.assertIn(f'<api>{renderer}</api>', (folder / 'settings.xml').read_text())
                    game_profile = folder / 'gameProfiles/00050000101df400.ini'
                    if machine == 'x86_64':
                        self.assertEqual(game_profile.read_text(), '[CPU]\ncpuMode = 1\n')
                    else:
                        self.assertFalse(game_profile.exists())

    def test_profile_settings_reference_the_staged_firmware(self):
        _, (path, config) = run.recipe('melonds', 'opengl', 'normal')
        self.assertEqual(path, '.config/melonDS/melonDS.toml')
        for item in run.REQUIRED['melonds']:
            self.assertIn(run.MOUNT + item, config)
        for mac, folder in [(True, 'ARMSX2'), (False, 'PCSX2')]:
            with patch.object(run, 'MAC', mac):
                _, (path, config) = run.recipe('pcsx2', 'vulkan', 'normal')
                self.assertIn('/' + folder + '/', path)
                self.assertIn('SettingsVersion = 1', config)
                self.assertIn('Renderer = 14', config)

    @unittest.skipUnless(sys.platform.startswith('linux'), 'The guest uses Linux process groups.')
    def test_only_an_applied_preset_from_the_requested_renderer_counts(self):
        with tempfile.TemporaryDirectory() as directory:
            pid = run.os.getpid()
            (Path(directory) / 'emulator.json').write_text(json.dumps({'pid': pid}))
            state = dict(renderer='vulkan', enabled=True, applied=True, ok=True, presets=['/test.slangp'], status='running test.slangp')
            script = run.SHADER_STATE.replace('EXPECTED_STATE', repr(('vulkan', '/test.slangp', True, directory)))
            for changes in ({}, {'renderer': 'opengl'}, {'ok': False}, {'status': ''}, {'applied': False}, {'presets': ['/other.slangp']}):
                report = Mock()
                exec(script, dict(json=json, Path=Path, shader_layers=lambda: [Path(f'vulkan-{pid}.sock')],
                                  shader_request=Mock(return_value=state | changes), mark=report))
                report.assert_called_once_with('result', confirmed=not changes)

    def test_key_destination_independent_of_graphics_api(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for relative in run.SWITCH:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'test fixture')
            firmware = root / run.FIRMWARE / 'Firmware.23.5.0'
            firmware.mkdir()
            for number in range(238):
                (firmware / f'{number}.nca').write_bytes(b'fixture')
            # Only the Windows test subprocess may need hard links for its disposable firmware files.
            link_setup = ''
            if sys.platform == 'win32':
                try:
                    (root / 'link').symlink_to(firmware / '0.nca')
                except OSError as error:
                    if error.winerror != 1314:
                        raise
                    link_setup = 'from pathlib import Path\nPath.symlink_to = Path.hardlink_to\n'
            for api in run.DUAL:
                home = root / api
                settings = [str(home), directory, 'eden', run.REQUIRED['eden'], run.recipe('eden', api, 'normal')[1], None]
                script = run.PREPARE.replace('PARAMETERS', repr(json.dumps(settings)))
                result = subprocess.run([sys.executable, '-c', link_setup + script], capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                staged = home / '.local/share/eden/nand/system/Contents/registered'
                self.assertEqual(len(list(staged.glob('*.nca'))), 238)
                self.assertTrue((staged / '0.nca').samefile(firmware / '0.nca'))
                for key in run.SWITCH:
                    self.assertEqual((home / '.local/share/eden/keys' / Path(key).name).read_bytes(), b'test fixture')
                self.assertNotIn(b'test fixture', result.stdout)

    def test_azahar_stages_keys_inside_isolated_data_home(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / run.REQUIRED['azahar'][0]
            source.parent.mkdir(parents=True)
            source.write_bytes(b'fixture')
            home = Path(directory) / 'profile'
            settings = [str(home), directory, 'azahar', run.REQUIRED['azahar'], None, None]
            script = run.PREPARE.replace('PARAMETERS', repr(json.dumps(settings)))
            subprocess.run([sys.executable, '-c', script], check=True, capture_output=True)
            self.assertEqual((home / '.local/share/azahar-emu/sysdata/aes_keys.txt').read_bytes(), b'fixture')

    def test_game_preflight_rejects_incomplete_or_unrelated_files(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(run, 'ROOT', Path(directory)), patch.object(run, 'BUILD', Path(directory)), patch.dict(run.os.environ, MATRIX_STEAM=directory):
            (run.ROOT / 'steamapps').mkdir()
            (run.ROOT / 'steamapps/appmanifest_1042550.acf').write_text('"appid" "1042550"\n"StateFlags" "2"')
            (run.ROOT / 'Repack').mkdir()
            (run.ROOT / 'Repack/private.exe').write_text('not an installer')
            shared, inventory = run.preflight('linux-x86_64', ['steam', 'repack'])
            self.assertIn('move Repack outside the WebDAV tree before boot', shared)
            self.assertIn('Steam game manifest incomplete', inventory['steam'][1])
            self.assertIn('Digimon Story CS executable not verified', inventory['steam'][1])
            for archive in run.STEAM_TOOLS:
                self.assertIn('missing or wrong ' + archive, inventory['steam'][1])
            self.assertIn('local authorized repack missing', inventory['repack'][1])
            self.assertNotIn(directory, str(inventory))
            private = run.BUILD / 'matrix-quarantine/Repack'
            private.parent.mkdir()
            (run.ROOT / 'Repack').rename(private)
            shared, inventory = run.preflight('linux-x86_64', ['repack'])
            self.assertNotIn('move Repack outside the WebDAV tree before boot', shared)
            self.assertEqual(inventory['repack'][1], ['isolated installer and launch selection unverified', 'guest Proton not staged'])

    def test_digimon_uses_the_manifest_directory_and_exact_executable(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(run, 'ROOT', Path(directory)), patch.dict(run.os.environ, MATRIX_STEAM=directory):
            library = Path(directory) / 'steamapps'
            executable = library / 'common/Fixture/app_digister/Digimon Story CS.exe'
            executable.parent.mkdir(parents=True)
            executable.write_bytes(b'fixture')
            manifest = library / 'appmanifest_1042550.acf'
            manifest.write_text('"appid" "1042550"\n"StateFlags" "4"\n"buildid" "123"\n"installdir" "Fixture"')
            _, inventory = run.preflight('linux-x86_64', ['steam'])
            self.assertNotIn('Steam game manifest incomplete', inventory['steam'][1])
            self.assertNotIn('Digimon Story CS executable not verified', inventory['steam'][1])
            self.assertIn('guest Steam and Digimon launch unverified', inventory['steam'][1])

    def test_steamcmd_is_an_explicit_guest_control_not_a_game(self):
        self.assertNotIn('steamcmd', run.CASES)
        case, = run.select_cases('fast', ['steamcmd'], set())
        self.assertEqual(case['mode'], 'local')
        self.assertEqual(case['seconds'], 0)
        self.assertEqual(case['workload_id'], 'P02')
        case['lane'] = 'gamer'
        with patch.object(run, 'run', side_effect=[{}, {'status': 'ready'}]) as procedure:
            run.run_case(case, {'inventory': {'steamcmd': ({}, [])}})
        self.assertEqual(case['status'], 'PASS')
        self.assertIn('no account', case['notes'])
        cache, check = procedure.call_args_list
        self.assertEqual([item['sha256'] for item in cache.args[1]['packages']], list(run.STEAM_TOOLS.values()))
        script = check.kwargs['script']
        self.assertNotIn('PACKAGE_HASHES', script)
        self.assertNotIn('+login', script)
        compile(script, 'steamcmd.py', 'exec')
        with patch.object(run, 'run', side_effect=[{}, {'status': 'incomplete'}]), self.assertRaises(run.InvalidRun):
            run.run_case(case, {'inventory': {'steamcmd': ({}, [])}})

    def test_steam_linkage_is_distinct_from_client_startup(self):
        case, = run.select_cases('fast', ['steam-libs'], set())
        self.assertEqual(case['workload_id'], 'P03')
        case['lane'] = 'gamer'
        session = {'inventory': {'steam-libs': ({}, [])}}
        result = dict(status='linked', vulkan32=False, venus32=False, gl32=True)
        with patch.object(run, 'run', side_effect=[{}, result]) as procedure:
            run.run_case(case, session)
        cache, check = procedure.call_args_list
        self.assertEqual([item['sha256'] for item in cache.args[1]['packages']], list(run.STEAM_CLIENT.values()))
        self.assertIn('no client startup', case['notes'])
        self.assertIn('vulkan32, venus32', case['notes'])
        self.assertNotIn('gl32', case['notes'])
        script = check.kwargs['script']
        self.assertIn('linkage = True', script)
        self.assertNotIn('PACKAGE_HASHES', script)
        compile(script, 'steamcmd.py', 'exec')
        with patch.object(run, 'run', side_effect=[{}, {'status': 'ready'}]), self.assertRaises(run.InvalidRun):
            run.run_case(case, session)

    def test_dolphin_rejects_renamed_binaries_on_both_lanes(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(run, 'ROOT', Path(directory)), patch.object(run, 'BUILD', Path(directory)):
            for folder, filename in [('Games', run.CASES['dolphin'][1]), ('Emulators', run.PACKAGES['dolphin'] + '.AppImage')]:
                (run.ROOT / folder).mkdir()
                (run.ROOT / folder / filename).write_bytes(b'fixture')
            _, inventory = run.preflight('windows-x86_64', ['dolphin'])
            self.assertIn('wrong Dolphin 2609b guest package', inventory['dolphin'][1])
            native = run.ROOT / 'Dolphin.exe'
            native.write_bytes(b'wrong version')
            with (patch.object(run, 'NATIVE_DOLPHIN', native), patch.object(run, 'run_case') as launch,
                  patch.dict(run.DOLPHIN_HASHES, {'linux-' + run.platform.machine(): run.DOLPHIN_HASHES['windows-x86_64']}),
                  patch.object(sys, 'argv', ['run.py', 'fast', '--only', 'dolphin', '--lane', 'native'])):
                self.assertEqual(run.main(), 1)
                launch.assert_not_called()
            with next(run.BUILD.rglob('*.csv')).open() as stream:
                self.assertEqual({row['notes'] for row in csv.DictReader(stream) if row['preset'] == 'plain'}, {'unverified native Dolphin 2609b build'})

    def test_eden_requires_the_pinned_nightly_for_each_guest_cpu(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(run, 'ROOT', Path(directory)):
            packages = run.ROOT / 'Emulators'
            packages.mkdir()
            for host, cpu in [('darwin-arm64', 'aarch64'), ('windows-x86_64', 'amd64')]:
                with self.subTest(host=host):
                    old = packages / f'Eden-Linux-v0.2.1-{cpu}-gcc-standard.AppImage'
                    old.write_bytes(b'previous release')
                    _, inventory = run.preflight(host, ['eden'])
                    self.assertNotIn('Emulators', inventory['eden'][0])
                    nightly = packages / f'Eden-Linux-3726c5790d-{cpu}-gcc-standard.AppImage'
                    nightly.write_bytes(old.read_bytes())
                    _, inventory = run.preflight(host, ['eden'])
                    self.assertIn('wrong Eden nightly guest package', inventory['eden'][1])
                    with patch.object(run, 'digest', return_value=run.EDEN_HASHES[cpu]):
                        _, inventory = run.preflight(host, ['eden'])
                    self.assertEqual(inventory['eden'][0]['Emulators'], nightly)
                    self.assertNotIn('wrong Eden nightly guest package', inventory['eden'][1])
                    case = next(run.select_cases('fast', ['eden'], set()))
                    case.update(lane='gamer')
                    with self.assertRaisesRegex(run.InvalidRun, 'fixture changed after preflight'):
                        run.run_case(case, {'inventory': inventory, 'cached': {}})

    def test_cemu_requires_the_arm_recompiler_only_on_arm64(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(run, 'ROOT', Path(directory)):
            packages = run.ROOT / 'Emulators'
            packages.mkdir()
            (run.ROOT / 'Games').mkdir()
            (run.ROOT / 'Games' / run.CASES['cemu'][1]).write_bytes(b'game')
            windows = packages / 'Cemu-2.6-4-anylinux-x86_64.AppImage'
            windows.write_bytes(b'windows guest')
            old = packages / 'Cemu-2.6-4-anylinux-aarch64.AppImage'
            old.write_bytes(b'old ARM package')
            _, inventory = run.preflight('darwin-arm64', ['cemu'])
            self.assertNotIn('Emulators', inventory['cemu'][0])
            nightly = packages / 'Cemu_Nightly-2a7f632d2-anylinux-aarch64.AppImage'
            old.rename(nightly)
            _, inventory = run.preflight('darwin-arm64', ['cemu'])
            self.assertIn('wrong aarch64 fixture package', inventory['cemu'][1])
            with patch.object(run, 'digest', return_value=run.ARM64_FIXTURES['cemu'][1]):
                _, inventory = run.preflight('darwin-arm64', ['cemu'])
            self.assertEqual(inventory['cemu'][1], [])
            self.assertEqual(inventory['cemu'][0]['Emulators'], nightly)
            case = next(run.select_cases('full', inventory, set()))
            case.update(lane='gamer')
            with self.assertRaisesRegex(run.InvalidRun, 'fixture changed after preflight'):
                run.run_case(case, {'inventory': inventory, 'cached': {}})
            _, inventory = run.preflight('windows-x86_64', ['cemu'])
            self.assertEqual(inventory['cemu'][1], [])
            self.assertEqual(inventory['cemu'][0]['Emulators'], windows)

    def test_mgba_requires_the_official_arm64_appimage_before_delivery(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(run, 'ROOT', Path(directory)):
            (run.ROOT / 'Emulators').mkdir()
            (run.ROOT / 'Games').mkdir()
            (run.ROOT / 'Games' / run.CASES['mgba'][1]).write_bytes(b'game')
            package = run.ROOT / 'Emulators' / 'mGBA-0.10.5-appimage-arm64.appimage'
            package.write_bytes(b'different build')
            _, inventory = run.preflight('darwin-arm64', ['mgba'])
            self.assertIn('wrong aarch64 fixture package', inventory['mgba'][1])
            with patch.object(run, 'digest', return_value=run.ARM64_FIXTURES['mgba'][1]):
                _, inventory = run.preflight('darwin-arm64', ['mgba'])
            self.assertEqual(inventory['mgba'][1], [])
            case = next(run.select_cases('full', inventory, set()))
            case.update(lane='gamer')
            with self.assertRaisesRegex(run.InvalidRun, 'fixture changed after preflight'):
                run.run_case(case, {'inventory': inventory, 'cached': {}})

    def test_mgba_development_is_separate_from_the_default_and_rechecked_before_delivery(self):
        name = 'mgba-dev'
        self.assertNotIn(name, run.CASES)
        self.assertEqual(run.ALL_CASES[name], run.CASES['mgba'])
        self.assertEqual(run.SINGLE[name], 'opengl')
        with tempfile.TemporaryDirectory() as directory, patch.object(run, 'ROOT', Path(directory)):
            (run.ROOT / 'Emulators').mkdir()
            (run.ROOT / 'Games').mkdir()
            (run.ROOT / 'Games' / run.CASES['mgba'][1]).write_bytes(b'game')
            filename, checksum = run.ARM64_FIXTURES[name]
            package = run.ROOT / 'Emulators' / filename
            package.write_bytes(b'unverified')
            _, inventory = run.preflight('darwin-arm64', [name, 'mgba'])
            self.assertIn('missing or ambiguous Emulators', inventory['mgba'][1])
            self.assertIn('wrong aarch64 fixture package', inventory[name][1])
            _, inventory = run.preflight('windows-x86_64', [name])
            self.assertIn('missing or ambiguous Emulators', inventory[name][1])
            with patch.object(run, 'digest', return_value=checksum):
                _, inventory = run.preflight('darwin-arm64', [name])
            self.assertEqual(inventory[name][1], [])
            case = next(row for row in run.select_cases('fast', inventory, set()) if row['requested_api'] == 'opengl')
            self.assertIn('-mgba-dev-', case['pair_id'])
            case.update(lane='gamer')
            with self.assertRaisesRegex(run.InvalidRun, 'fixture changed after preflight'):
                run.run_case(case, {'inventory': inventory, 'cached': {}})

    def test_mgba_development_stages_direct_pad_and_only_guest_gl_frontends(self):
        name = 'mgba-dev'
        filename, checksum = run.ARM64_FIXTURES[name]
        paths = {'Emulators': Path(filename), 'Games': Path('fixture.gba'), 'sha256': checksum}
        case = next(row for row in run.select_cases('fast', [name], set()) if row['requested_api'] == 'opengl')
        case.update(lane='gamer', refresh_hz='')
        session = {'inventory': {name: (paths, [])}, 'cached': {}, 'clean': True}
        exited = {'finished': {'reason': 'exited'}, 'markers': []}
        with tempfile.TemporaryDirectory() as directory, patch.object(run, 'MOUNT', directory + '/mount/'):
            game = Path(run.MOUNT) / 'Games/fixture.gba'
            game.parent.mkdir(parents=True)
            game.write_bytes(b'fixture')
            libraries = Path(directory) / 'lib'
            libraries.mkdir()
            frontends = {'libGLESv2.so.2', 'libEGL.so.1', 'libGLdispatch.so.0', 'libGLX.so.0'}
            for library in frontends | {'libQt6Core.so.6', 'libepoxy.so.0'}:
                (libraries / library).touch()
            with (patch.object(run, 'digest', return_value=checksum), patch.object(run, 'queue', return_value='owned') as queue,
                  patch.object(run, 'wait', return_value=exited), patch.object(run, 'call', return_value=exited),
                  patch.object(run, 'run', side_effect=[{}, {}, {'windows': []}]) as procedure):
                run.run_case(case, session)
            script = procedure.call_args_list[1].kwargs['script'].replace("'/usr/lib'", repr(str(libraries)))
            # Windows test accounts may not have permission to create symlinks. The Linux guest always uses symlinks.
            link = Path.hardlink_to if sys.platform == 'win32' else Path.symlink_to
            with patch('builtins.print'), patch.object(Path, 'symlink_to', link):
                exec(script, {})
            params = queue.call_args.args[1]
            home = Path(params['environment']['HOME'])
            self.assertEqual(Path(params['argv'][-1]), home / game.name)
            self.assertEqual((home / game.name).read_bytes(), game.read_bytes())
            self.assertFalse((home / game.name).samefile(game))
            dispatch = Path(params['environment']['LD_LIBRARY_PATH'])
            self.assertEqual(dispatch.parent, home)
            self.assertEqual({link.name for link in dispatch.iterdir()}, frontends)
            for library in frontends:
                self.assertTrue((dispatch / library).samefile(libraries / library))
            self.assertEqual((home / '.config/mgba/qt.ini').read_text(), '[General]\ndisplayDriver=1\n')
            bindings = (home / '.config/mgba/config.ini').read_text().splitlines()
            self.assertEqual(bindings[0], '[gba.input.SDLC]')
            self.assertCountEqual(bindings[1:], ['keyA=0', 'keyB=1', 'keySelect=4', 'keyStart=6', 'keyL=9', 'keyR=10',
                                                'keyUp=11', 'keyDown=12', 'keyLeft=13', 'keyRight=14'])

    def test_guest_gl_rejects_incomplete_dispatch_instead_of_falling_back_to_bundled_gles(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / 'profile'
            settings = [str(home), directory, 'control', [], None, str(home / 'guest-gl')]
            script = run.PREPARE.replace('PARAMETERS', repr(json.dumps(settings)))
            with self.assertRaisesRegex(ValueError, 'missing guest GL frontend: libEGL'):
                exec(script.replace("'/usr/lib'", repr(directory)), {})

    def test_amd64_opengl_fixtures_require_matching_package_and_host(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(run, 'ROOT', Path(directory)):
            (run.ROOT / 'Emulators').mkdir()
            (run.ROOT / 'Games').mkdir()
            for name in ('mupen64plus', 'mgba-dev'):
                filename, checksum = run.AMD64_FIXTURES[name]
                (run.ROOT / 'Emulators' / filename).write_bytes(b'unverified')
                (run.ROOT / 'Games' / run.ALL_CASES[name][1]).write_bytes(b'game')
                self.assertEqual(run.SINGLE[name], 'opengl')
                _, inventory = run.preflight('windows-x86_64', [name])
                self.assertIn('wrong amd64 fixture package', inventory[name][1])
                with patch.object(run, 'digest', return_value=checksum):
                    _, inventory = run.preflight('windows-x86_64', [name])
                    self.assertEqual(inventory[name][1], [])
                    self.assertEqual(inventory[name][0]['sha256'], checksum)
                    _, inventory = run.preflight('darwin-arm64', [name])
                    if name in run.ARM64_FIXTURES:
                        self.assertNotEqual(checksum, run.ARM64_FIXTURES[name][1])
                        self.assertIn('missing or ambiguous Emulators', inventory[name][1])
                    else:
                        self.assertIn('validated launch recipe required', inventory[name][1])

    def test_mupen_uses_extracted_core_and_rice_plugin_without_installation(self):
        name = 'mupen64plus'
        filename, checksum = run.AMD64_FIXTURES[name]
        case = next(row for row in run.select_cases('fast', [name], set()) if row['requested_api'] == 'opengl')
        case.update(lane='gamer', refresh_hz='')
        paths = {'Emulators': Path(filename), 'Games': Path('fixture.z64'), 'sha256': checksum}
        session = {'inventory': {name: (paths, [])}, 'cached': {}, 'clean': True}
        exited = {'finished': {'reason': 'exited'}, 'markers': []}
        with (patch.object(run, 'digest', return_value=checksum), patch.object(run, 'queue', return_value='owned') as queue,
              patch.object(run, 'wait', return_value=exited), patch.object(run, 'call', return_value=exited),
              patch.object(run, 'run', side_effect=[{}, {}, {'windows': []}]) as procedure):
            run.run_case(case, session)
        self.assertTrue(procedure.call_args_list[0].args[1]['packages'][0]['extract'])
        argv = queue.call_args.args[1]['argv']
        bundle = '{package:' + checksum + '}/' + run.MUPEN_BUNDLE
        self.assertEqual(argv[0], bundle + '/mupen64plus')
        self.assertEqual(argv[argv.index('--gfx') + 1], bundle + '/mupen64plus-video-rice.so')
        self.assertEqual(argv[-1], run.MOUNT + 'Games/fixture.z64')

    def test_ds_workloads_keep_melonds_without_reusing_retired_e07(self):
        self.assertNotIn('desmume', run.ALL_CASES)
        self.assertEqual(run.CASES['melonds'], ('E06', run.PLATINUM))
        workloads = {case['workload_id'] for case in run.select_cases('full', run.CASES, set())}
        self.assertNotIn('E07', workloads)

    def test_no_implicit_package_or_update_selection(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(run, 'ROOT', Path(directory)):
            (run.ROOT / 'Emulators').mkdir()
            (run.ROOT / 'Emulators/Eden-other.AppImage').write_bytes(b'wrong')
            (run.ROOT / 'Games').mkdir()
            (run.ROOT / 'Games/Pokemon Legends Z-A [update].nsp').write_bytes(b'wrong')
            _, inventory = run.preflight('linux-x86_64', ['eden'])
            self.assertEqual(inventory['eden'][0], {})
            self.assertIn('missing prod.keys', inventory['eden'][1])

    def test_no_boot_for_check_and_no_secrets_in_csv(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(run, 'BUILD', Path(directory)), patch.object(run, 'ROOT', Path(directory)), patch.object(run, 'connect') as connect, patch.object(sys, 'argv', ['run.py', 'check', '--only', 'eden']):
            self.assertEqual(run.main(), 1)
            connect.assert_not_called()
            with next(Path(directory).rglob('*.csv')).open() as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 4)
            self.assertTrue(all(row['status'] == 'BLOCKED' and not row['app_fps'] for row in rows))
            self.assertNotIn(directory, str(rows))

    def test_native_and_guest_dolphin_use_matching_local_pairs(self):
        cases = list(run.select_cases('fast', ['dolphin'], set(), 'both'))
        local = [case for case in cases if case['mode'] == 'local']
        self.assertEqual([case['requested_api'] for case in local], ['vulkan', 'opengl'])
        self.assertEqual({case['preset'] for case in local}, {'plain'})

    def test_frame_reader_ignores_warmup_and_rejects_short_runs(self):
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / 'Logs/render_times.txt'
            log.parent.mkdir()
            for count, expected in [(3, 'insufficient frames'), (100, 'measured')]:
                log.write_text('1000\n' + '10.0\n' * count)
                result = subprocess.check_output([sys.executable, run.FRAME_READER, directory, '1', '1'], text=True)
                frames = json.loads(result.removeprefix('::result:: '))
                self.assertEqual(frames['status'], expected)
                if count == 100:
                    self.assertEqual(frames['app_fps'], 100)
                    self.assertEqual(frames['frame_ms_p95'], 10)

    def test_action_errors_only_expose_known_operations_and_duration(self):
        for operation, label in [('screenshot', 'action screenshot'), ('list_windows', 'action list_windows'), ('private', 'action')]:
            with (patch.object(run, 'queue', return_value='owned'),
                  patch.object(run, 'wait', return_value={'status': 'failed', 'log_tail': 'private'}),
                  patch.object(run.time, 'monotonic', side_effect=[1, 3.5])):
                with self.assertRaises(run.InvalidRun) as error:
                    run.run('action', {'action': operation})
                self.assertEqual(str(error.exception), label + ' failed after 2.5 s')
        with patch.object(run, 'queue', side_effect=OSError('private')):
            with self.assertRaisesRegex(run.InvalidRun, '^action shader_state OSError after [0-9.]+ s$'):
                run.run('action', phase='shader_state', script='private')

    def test_retroarch_only_reports_unambiguous_environment_formats(self):
        with tempfile.TemporaryDirectory() as directory:
            script = run.PIXEL_FORMAT.replace('PROFILE', repr(directory))
            for formats, expected in [([], None), (['XRGB8888'], 'XRGB8888'), (['RGB565'] * 2, 'RGB565'),
                                      (['RGB565', 'XRGB8888'], None), (['private'], None)]:
                text = 'private XRGB8888\n' + ''.join(f'[INFO] [Environ] SET_PIXEL_FORMAT: {value}.\n' for value in formats)
                (Path(directory) / 'retroarch.log').write_text(text)
                output = subprocess.check_output([sys.executable, '-c', script], text=True)
                self.assertEqual(json.loads(output.removeprefix('::result:: ')), {'format': expected})

    def test_local_dolphin_waits_for_a_nonempty_fresh_log(self):
        with tempfile.TemporaryDirectory() as directory:
            script = run.RENDER_READY.replace('PROFILE', repr(directory))
            log = Path(directory) / 'Logs/render_times.txt'
            log.parent.mkdir()
            for content in ('', '16.6\n'):
                log.write_text(content)
                output = subprocess.check_output([sys.executable, '-c', script], text=True)
                self.assertEqual(json.loads(output.removeprefix('::result:: ')), {'ready': bool(content)})

    def test_local_dolphin_timeout_skips_sampling_and_stops_launch(self):
        case = next(run.select_cases('fast', ['dolphin'], set(), 'both'))
        case.update(lane='gamer')
        session = {'inventory': {'dolphin': ({'Emulators': Path('package'), 'Games': Path('game')}, [])},
                   'cached': {Path('package'): 'digest'}, 'clean': True}
        ended = {'finished': {'reason': 'cancelled'}, 'markers': []}
        with (patch.object(run, 'queue', return_value='owned'), patch.object(run, 'wait', return_value=ended),
              patch.object(run, 'call', return_value={'finished': None}), patch.object(run.time, 'sleep'),
              patch.object(run.time, 'monotonic', side_effect=[0, 1, 36]),
              patch.object(run, 'run', side_effect=[{}, {'ready': False}, {}, {'windows': []}]) as procedure):
            run.run_case(case, session)
        self.assertEqual(procedure.call_args_list[1].kwargs['phase'], 'render_ready')
        self.assertEqual(procedure.call_args_list[2].args[0], 'stop')
        self.assertEqual(case['notes'], 'no guest render log before deadline')
        self.assertEqual(case['status'], 'INVALID')
        self.assertTrue(session['clean'])

    def test_cleanup_preserves_original_failure_and_drains_owned_launch(self):
        for failure in ('stop', 'cancel', 'wait', 'window', 'lost', 'none'):
            with self.subTest(failure=failure):
                case = next(run.select_cases('fast', ['control'], set()))
                case.update(lane='gamer', refresh_hz='')
                session = {'inventory': {'control': ({}, [])}, 'clean': True}
                dialog = {'windows': [{'title': 'Setup wizard'}]}
                stop = OSError('private path') if failure == 'stop' else {'status': 'running'}
                cancel = OSError('private path') if failure == 'cancel' else {}
                result = {'finished': {'reason': 'lost' if failure == 'lost' else 'cancelled'}, 'markers': []}
                with patch.object(run, 'queue', return_value='owned'), patch.object(run, 'run', side_effect=[{}, dialog, stop, dialog if failure == 'window' else {'windows': []}]), patch.object(run, 'call', side_effect=[{'finished': None}, {'finished': None}, cancel]) as request, patch.object(run, 'wait', return_value=result) as wait:
                    if failure == 'wait':
                        wait.side_effect = run.InvalidRun('deadline')
                    run.run_case(case, session)
                request.assert_called_with('commands/owned/cancel', {})
                wait.assert_called_once_with('owned', 35)
                self.assertEqual(session['clean'], failure == 'none')
                self.assertEqual(case['status'], 'INVALID')
                self.assertTrue(case['notes'].startswith('setup or error dialog'))
                self.assertNotIn('private', case['notes'])
                if failure != 'none':
                    self.assertIn('; ', case['notes'])

    def test_finished_launch_skips_stop_and_preserves_application_exit(self):
        case = next(run.select_cases('fast', ['control'], set()))
        case.update(lane='gamer', refresh_hz='')
        session = {'inventory': {'control': ({}, [])}, 'clean': True}
        record = {'finished': {'reason': 'exited', 'exit_code': 0, 'log_tail': 'private'},
                  'markers': [{'kind': 'result', 'data': {'exit_code': 42}}]}
        with patch.object(run, 'queue', return_value='owned'), patch.object(run, 'run', side_effect=[{}, {'windows': []}]) as procedure, patch.object(run, 'call', return_value=record), patch.object(run, 'wait', return_value=record):
            run.run_case(case, session)
        self.assertEqual([call.args[0] for call in procedure.call_args_list], ['configure', 'action'])
        self.assertTrue(session['clean'])
        self.assertEqual(case['notes'], 'launch ended before window; application exit 42')

    def test_slow_start_is_not_counted_as_sample_time(self):
        case = next(run.select_cases('fast', ['control'], set()))
        case.update(lane='gamer')
        session = {'inventory': {'control': ({}, [])}, 'clean': True, 'probe_allowance': 10}
        screen = {'screens': [{'width': 2400, 'height': 1504}]}
        game = {'windows': [{'title': 'control', 'screen': 0}]}
        ended = {'finished': {'reason': 'cancelled'}, 'markers': []}
        with (patch.object(run, 'queue', return_value='owned'),
              patch.object(run, 'run', side_effect=[{}, screen, game, {}, {'windows': []}]),
              patch.object(run, 'call', return_value={'finished': None}),
              patch.object(run, 'wait', return_value=ended), patch.object(run, 'probe') as probe,
              patch.object(run.time, 'monotonic', side_effect=[0, 1, 2, 11])):
            probe.return_value.poll.return_value = None
            run.run_case(case, session)
        self.assertEqual(probe.call_args.args[3], 24)
        self.assertEqual(case['status'], 'INVALID')
        self.assertIn('startup 11.0 s exceeded probe allowance 10 s', case['notes'])
        self.assertTrue(session['clean'])

    def test_capture_evidence_keeps_earlier_fallbacks_and_omits_journal_text(self):
        script = Path(__file__).with_name('stream_path.py')
        for messages, paths, peak, cpu in [
            ('', [], None, False),
            ('direct wayland capture: the compositor fills our dmabufs', ['wayland-dmabuf'], None, False),
            ('capture pipeline resolved: dmabuf-passthrough → amd-intel\ncapture wire-pts provenance cpu_fallbacks=0',
             ['dmabuf-passthrough'], 0, False),
            ('capture wire-pts provenance cpu_fallbacks=4\ncapture wire-pts provenance cpu_fallbacks=0', [], 4, False),
            ('it falls back to the CPU capture path', ['cpu'], None, True),
            ('capture pipeline resolved: cpu → software\ndirect wayland capture: the compositor fills our dmabufs',
             ['cpu', 'wayland-dmabuf'], None, True),
            ('capture pipeline resolved: private\nencode behind cadence capture=\x1b[31m"cpu"\x1b[0m',
             ['cpu', 'unknown'], None, True),
        ]:
            journal = 'private native VAAPI encode session open\n' + messages
            with (self.subTest(messages=messages), patch.object(subprocess, 'run', return_value=Mock(stdout=journal, returncode=0)),
                  patch('sys.stdout', new_callable=io.StringIO) as output):
                runpy.run_path(str(script))
                self.assertNotIn('private', output.getvalue())
                evidence = json.loads(output.getvalue().removeprefix('::result:: '))
                self.assertEqual(evidence['capture_paths'], paths)
                self.assertEqual(evidence['vaapi_opens'], 1)
                self.assertEqual(evidence['cpu_fallbacks_peak'], peak)
                self.assertEqual(evidence['cpu_path_reported'], cpu)

    def test_probe_counters_are_not_invented(self):
        self.assertEqual(run.probe_metrics('lat_p50_us=1000'), {})
        split = ('stream complete frames=40 mismatched=0\n'
                 'host/network latency split timing_samples=37 host_p50_us=8714 host_p95_us=10169 net_p50_us=0 net_p95_us=900\n'
                 'host stage split stage_samples=36 queue_p50_us=1637 encode_p95_us=7961 xfer_p50_us=51 pace_p95_us=504\n'
                 'unrelated encode_p95_us=42')
        host = {'frames': 40, 'mismatched': 0, 'timing_samples': 37, 'host_p50_us': 8714, 'host_p95_us': 10169,
                'stage_samples': 36, 'queue_p50_us': 1637, 'encode_p95_us': 7961, 'xfer_p50_us': 51, 'pace_p95_us': 504}
        self.assertEqual(run.probe_metrics(split), host)
        synced = split.replace('frames=40', 'frames=40 skew_corrected=true')
        self.assertEqual(run.probe_metrics(synced), dict(host, net_p50_us=0, net_p95_us=900))
        summary = ('screen stream complete frames=1\nstream complete (capture latency; skew_corrected=true means valid) '
                   'frames=40 mismatched=0 lat_p50_us=10100 lat_p95_us=13400')
        for suffix in ('', ' skew_corrected=false'):
            self.assertEqual(run.probe_metrics(summary + suffix), {'frames': 40, 'mismatched': 0})
        self.assertEqual(run.probe_metrics(summary + ' skew_corrected=true'),
                         {'frames': 40, 'mismatched': 0, 'lat_p50_us': 10100, 'lat_p95_us': 13400})


if __name__ == '__main__':
    unittest.main()
