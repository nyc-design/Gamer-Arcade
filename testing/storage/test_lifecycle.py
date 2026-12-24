"""Exercise the generated host procedures without touching a running arcade."""

import base64
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from unittest.mock import Mock, patch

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
        os.environ.pop('GAMER_WINDOWS_LAN_STREAM', None)
        self.enterContext(patch('sys.stdout', new_callable=io.StringIO))

    def test_launch_only_supplies_image_mesa_for_zink(self):
        provider = str(Path('/usr/lib/gamer/mesa'))
        options = self.state / 'launch.json'
        (self.state / 'sessions/test/work').mkdir(parents=True)
        os.environ.update(GAMER_PARAMETERS=str(options), GAMER_SESSION_ID='test')
        os.environ.pop('SHARUN_MESA_PATH', None)
        self.enterContext(patch('os.getuid', return_value=1000, create=True))
        for selection, present, override, expected in [
            (b'zink\n', True, None, provider),
            (b'zink\n', True, '/custom', '/custom'),
            (b'zink\n', True, '', ''),
            (b'zink\n', False, None, None),
            (b'native\n', True, None, None),
            (b'virgl\n', True, None, None),
            (b'unknown\n', True, None, None),
            (FileNotFoundError(), True, None, None),
            (PermissionError(), True, None, None),
        ]:
            with self.subTest(selection=selection, present=present, override=override):
                environment = {'LD_LIBRARY_PATH': '/bundle/lib', 'LD_PRELOAD': 'existing.so'}
                if override is not None:
                    environment['SHARUN_MESA_PATH'] = override
                options.write_text(json.dumps({'argv': ['app'], 'environment': environment}))
                with patch.object(Path, 'is_dir', autospec=True, side_effect=lambda path: present and str(path) == provider), \
                     patch.object(Path, 'read_bytes', autospec=True, side_effect=[selection]) as read, \
                     patch('subprocess.Popen') as launch:
                    launch.return_value.pid = 123
                    launch.return_value.wait.return_value = 0
                    runpy.run_path(str(SCRIPTS / 'launch.py'))
                    launched = launch.call_args.kwargs['env']
                    self.assertEqual(launched.get('SHARUN_MESA_PATH'), expected)
                    self.assertEqual(launched['LD_LIBRARY_PATH'], '/bundle/lib')
                    self.assertEqual(launched['LD_PRELOAD'], 'existing.so')
                    if present and override is None:
                        read.assert_called_once_with(Path('/run/gamer/opengl-driver'))
                    else:
                        read.assert_not_called()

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

    def windows_boot(self, draw, modules=''):
        """Prepare a simulated Windows launch with draw as the guest response and modules as QEMU's loaded driver paths."""
        self.descriptor.unlink()
        for name in ('vmlinuz', 'initramfs.img', 'rootfs.qcow2', 'vm/key', 'vm/key.pub'):
            (self.state / name).touch()
        (self.state / 'bin').mkdir()
        options = self.state / 'boot.json'
        options.write_text(json.dumps(dict(runtime_dir=str(self.state), image_dir=str(self.state),
                                           show_window=True, local_stream_only=True)))
        self.enterContext(patch.dict(os.environ, GAMER_PARAMETERS=str(options)))
        os.environ.pop('GAMER_WINDOWS_VULKAN_MANIFEST', None)
        self.enterContext(patch.dict(sys.modules, msvcrt=Mock()))
        self.enterContext(patch('platform.system', return_value='Windows'))
        self.enterContext(patch('shutil.disk_usage')).return_value.free = 12 * 2**30
        self.launch = self.enterContext(patch('subprocess.Popen'))
        self.launch.return_value.poll.return_value = None
        self.launch.return_value.pid = 42
        facts = dict(hypervisor=True, session=1, commit=8192, available=8192, page_file_automatic=False,
                     total=16384, cores=8)
        self.commands = self.enterContext(patch('subprocess.run'))
        responses = [subprocess.CompletedProcess([], 0, text, '') for text in
                     (json.dumps(facts), 'boot-id ssh-ed25519 key', 'image-version')]
        self.commands.side_effect = [*responses, draw, subprocess.CompletedProcess([], 0, modules, ''),
                                     subprocess.CompletedProcess([], 0, '', '')]
        # The real procedure releases the lock on process exit. Here the process continues into other tests.
        original_open = Path.open

        def open_file(path, *args, **kwargs):
            handle = original_open(path, *args, **kwargs)
            if path.name == 'boot.lock':
                self.addCleanup(handle.close)
            return handle

        self.enterContext(patch.object(Path, 'open', open_file))

    def release(self, version, darwin=False):
        """Write a local release named version and select its hash for boot. Darwin uses the Mac archive format."""
        source = self.state / version
        source.mkdir()
        if darwin:
            archive = source / 'runtime.tar.gz'
            (source / 'OmacVM').write_bytes(b'mac executable')
            with tarfile.open(archive, 'w:gz') as bundle:
                bundle.add(source / 'OmacVM', arcname='bin/OmacVM')
        else:
            archive = source / 'runtime.zip'
            with zipfile.ZipFile(archive, 'w') as bundle:
                bundle.writestr('bin/qemu-system-x86_64.exe', b'windows executable')
                bundle.writestr('bin/renderer.dll', b'renderer')

        def asset(path):
            return dict(url=path.as_uri(), sha256=hashlib.sha256(path.read_bytes()).hexdigest())

        for name in ('vmlinuz', 'initramfs.img', 'part00', 'part01'):
            (source / name).write_bytes(f'{version}:{name}'.encode())
        files = [dict(name=name, **asset(source / name)) for name in ('vmlinuz', 'initramfs.img')]
        files.append(dict(name='rootfs.qcow2', parts=[asset(source / name) for name in ('part00', 'part01')]))
        target = dict(image=dict(version=version, files=files), runtime=dict(version=version, files=[
            dict(name=archive.name, extract=True, **asset(archive))]))
        manifest = source / 'release.json'
        manifest.write_text(json.dumps({'targets': {'darwin-arm64' if darwin else 'windows-x86_64': target}}))
        return dict(manifest_url=manifest.as_uri(), manifest_sha256=asset(manifest)['sha256'],
                    show_window=True, local_stream_only=True)

    def boot_release(self, options, reported_version):
        """Run the generated boot with options. Simulate a guest returning reported_version after SSH startup."""
        (self.state / 'boot.json').write_text(json.dumps(options))
        facts = dict(hypervisor=True, session=1, commit=8192, available=8192, page_file_automatic=False, total=16384, cores=8)
        self.commands.side_effect = [subprocess.CompletedProcess([], 0, text, '') for text in
                                     (json.dumps(facts), 'boot-id ssh-ed25519 key', reported_version, 'first-draw-ok', '')]
        runpy.run_path(str(SCRIPTS / 'boot.py'))

    def test_upgrade_and_explicit_rollback_preserve_the_working_release(self):
        self.windows_boot(None)
        self.enterContext(patch('platform.machine', return_value='AMD64'))
        first = self.release('one')
        second = self.release('two')
        self.boot_release(first, 'one')
        store = self.state / 'artifacts'
        history = store / 'booted.json'
        before = json.loads(history.read_bytes())
        rootfs = store / 'image' / before['image'][0] / 'rootfs.qcow2'
        self.assertEqual(rootfs.read_bytes(), b'one:part00one:part01')
        self.assertIn(str(rootfs), str(self.launch.call_args.args[0]))
        self.assertEqual(json.loads(self.descriptor.read_bytes())['manifest_sha256'], first['manifest_sha256'])
        # A request for a different release cannot repurpose an already running guest.
        (self.state / 'boot.json').write_text(json.dumps(second))
        self.commands.side_effect = [subprocess.CompletedProcess([], 0, 'boot-id', '')]
        with self.assertRaises(SystemExit) as refused:
            runpy.run_path(str(SCRIPTS / 'boot.py'))
        self.assertEqual(refused.exception.code, 1)
        self.launch.assert_called_once()
        self.descriptor.unlink()
        with self.assertRaises(SystemExit):
            self.boot_release(second, 'wrong-version')
        self.assertEqual(self.launch.call_count, 2)
        self.assertFalse(self.descriptor.exists())
        self.assertEqual(json.loads(history.read_bytes()), before)
        self.assertTrue(rootfs.exists())
        self.boot_release(second, 'two')
        self.assertEqual(json.loads(history.read_bytes())['image'][1], before['image'][0])
        self.descriptor.unlink()
        for name in ('vmlinuz', 'initramfs.img', 'part00', 'part01', 'runtime.zip'):
            (self.state / 'one' / name).unlink()
        self.boot_release(first, 'one')
        self.assertEqual(json.loads(history.read_bytes())['image'][0], before['image'][0])
        self.assertIn(str(rootfs), str(self.launch.call_args.args[0]))
        self.assertEqual(self.disk.read_bytes(), b'cache and saves')

    def test_repair_preserves_rollback_and_only_reclaims_owned_files(self):
        self.windows_boot(None)
        self.enterContext(patch('platform.machine', return_value='AMD64'))
        store = self.state / 'artifacts/image'
        history = store.parent / 'booted.json'
        unrelated = store / '.install-personal'
        unrelated.mkdir(parents=True)
        (unrelated / 'keep').write_bytes(b'not an install')
        abandoned = store / '.install-interrupted'
        abandoned.mkdir()
        (abandoned / '.gamer-staging').touch()
        (abandoned / 'partial').write_bytes(b'partial')
        for version in ('oldest', 'previous', 'current'):
            options = self.release(version)
            self.boot_release(options, version)
            self.descriptor.unlink()
        current, previous = json.loads(history.read_bytes())['image']
        self.assertFalse(abandoned.exists())
        self.assertEqual({path.name for path in store.iterdir()}, {current, previous, unrelated.name})
        (store / current / 'vmlinuz').unlink()
        self.boot_release(options, 'current')
        fresh, retained = json.loads(history.read_bytes())['image']
        self.assertNotEqual(fresh, current)
        self.assertEqual(retained, previous)
        self.assertTrue((store / previous / 'rootfs.qcow2').is_file())
        self.assertFalse((store / current).exists())
        self.assertEqual((unrelated / 'keep').read_bytes(), b'not an install')
        self.assertEqual(self.disk.read_bytes(), b'cache and saves')

    def test_manifest_paths_and_redirected_cache_are_rejected(self):
        self.windows_boot(None)
        self.enterContext(patch('platform.machine', return_value='AMD64'))
        options = self.release('one')
        path = self.state / 'one/release.json'
        manifest = json.loads(path.read_bytes())
        image = manifest['targets']['windows-x86_64']['image']
        image['files'][0]['name'] = '../data.img'
        payload = json.dumps(manifest).encode()
        original = path.read_bytes()
        path.write_bytes(payload)
        with self.assertRaises(SystemExit):
            self.boot_release(dict(options, manifest_sha256=hashlib.sha256(payload).hexdigest()), 'one')
        self.assertFalse((self.state / 'artifacts').exists())
        path.write_bytes(original)
        (self.state / 'artifacts').symlink_to(self.state / 'vm', target_is_directory=True)
        with self.assertRaises(SystemExit):
            self.boot_release(options, 'one')
        self.assertFalse((self.state / 'vm/runtime').exists())
        self.assertEqual(self.disk.read_bytes(), b'cache and saves')
        self.launch.assert_not_called()

    def test_invalid_manifest_or_interrupted_download_never_launches(self):
        self.windows_boot(None)
        self.enterContext(patch('platform.machine', return_value='AMD64'))
        options = self.release('broken')
        part = self.state / 'broken/part01'
        part.unlink()
        for problem in ('manifest', 'unavailable', 'corrupt'):
            with self.subTest(problem=problem), self.assertRaises(SystemExit) as refused:
                if problem == 'corrupt':
                    part.write_bytes(b'wrong')
                self.boot_release({**options, 'manifest_sha256': '0' * 64} if problem == 'manifest' else options, 'broken')
            self.assertEqual(refused.exception.code, 1)
            self.launch.assert_not_called()
            self.assertFalse(self.descriptor.exists())
            self.assertFalse((self.state / 'artifacts/booted.json').exists())
            self.assertFalse(list((self.state / 'artifacts/image').glob('*')))
        part.write_bytes(b'broken:part01')
        self.boot_release(options, 'broken')
        self.launch.assert_called_once()

    def test_corrupt_installations_are_repaired_without_mutating_a_sibling(self):
        self.windows_boot(None)
        self.enterContext(patch('platform.machine', return_value='AMD64'))
        os.environ['GAMER_SESSION_ID'] = 'first'
        options = self.release('one')
        self.boot_release(options, 'one')
        store = self.state / 'artifacts'
        history = store / 'booted.json'
        original = json.loads(history.read_bytes())
        first = json.loads(self.descriptor.read_bytes())['sessions']['first']
        library = store / 'runtime' / original['runtime'][0] / 'bin/renderer.dll'
        rootfs = store / 'image' / original['image'][0] / 'rootfs.qcow2'
        library.write_bytes(b'changed!')
        rootfs.write_bytes(b'bad:part00bad:part01')
        os.environ['GAMER_SESSION_ID'] = 'second'
        slot = self.state / 'slots/1'
        (slot / 'vm').mkdir(parents=True)
        for name in ('vm/key', 'vm/key.pub', 'data.img'):
            (slot / name).touch()
        self.boot_release(options, 'one')
        repaired = json.loads(history.read_bytes())
        self.assertEqual((store / 'runtime' / repaired['runtime'][0] / 'bin/renderer.dll').read_bytes(), b'renderer')
        self.assertEqual((store / 'image' / repaired['image'][0] / 'rootfs.qcow2').read_bytes(), b'one:part00one:part01')
        self.assertEqual(library.read_bytes(), b'changed!')
        self.assertEqual(rootfs.read_bytes(), b'bad:part00bad:part01')
        self.assertEqual(json.loads(self.descriptor.read_bytes())['sessions']['first'], first)

    def test_mac_release_uses_verified_tar_and_ignores_legacy_marker(self):
        self.descriptor.unlink()
        for name in ('vm/key', 'vm/key.pub'):
            (self.state / name).touch()
        legacy = self.state / 'artifacts/runtime/one'
        legacy.mkdir(parents=True)
        (legacy / '.complete').touch()
        options = self.state / 'boot.json'
        options.write_text(json.dumps(self.release('one', darwin=True)))
        os.environ['GAMER_PARAMETERS'] = str(options)
        responses = [subprocess.CompletedProcess([], 0, str(text), '') for text in
                     (16 * 2**30, 8, 60, 'boot-id ssh-ed25519 key', 'one')]
        with (patch('platform.system', return_value='Darwin'), patch('platform.machine', return_value='arm64'),
              patch('subprocess.run', side_effect=responses), patch('subprocess.Popen') as launch,
              patch('shutil.disk_usage', return_value=Mock(free=12 * 2**30))):
            launch.return_value.pid = 42
            launch.return_value.poll.return_value = None
            runpy.run_path(str(SCRIPTS / 'boot.py'))
        self.assertEqual(Path(launch.call_args.args[0][0]).read_bytes(), b'mac executable')
        self.assertTrue((legacy / '.complete').exists())

    def test_windows_default_is_local_across_runtime_changes(self):
        self.windows_boot(None)
        self.enterContext(patch('platform.machine', return_value='AMD64'))
        programs = set()
        for version in ('one', 'two'):
            options = self.release(version)
            del options['local_stream_only']
            self.boot_release(options, version)
            command = self.launch.call_args.args[0]
            programs.add(command[0])
            self.assertRegex(command[command.index('-netdev') + 1],
                             r'^user,id=net0,hostfwd=tcp:127\.0\.0\.1:\d+-:22,hostfwd=udp:127\.0\.0\.1:9777-:9777$')
            self.assertEqual(json.loads(self.descriptor.read_text())['stream_address'], '127.0.0.1')
            self.assertIn('"stream_address": null', sys.stdout.getvalue().splitlines()[-1])
            self.descriptor.unlink()
        self.assertEqual(len(programs), 2)

    def test_windows_lan_refuses_unverified_policy_before_any_bind(self):
        self.windows_boot(None)
        self.enterContext(patch('platform.machine', return_value='AMD64'))
        os.environ['GAMER_WINDOWS_LAN_STREAM'] = '1'
        options = self.release('one')
        del options['local_stream_only']
        (self.state / 'boot.json').write_text(json.dumps(options))
        facts = next(self.commands.side_effect)
        with patch('socket.socket') as socket:
            for denial in (subprocess.CalledProcessError(1, 'powershell'), subprocess.TimeoutExpired('powershell', 20),
                           OSError(), subprocess.CompletedProcess([], 0, '0.0.0.0'),
                           subprocess.CompletedProcess([], 0, '192.0.2.1,hostfwd=tcp::88-:88')):
                self.commands.side_effect = [facts, denial]
                with self.assertRaises(SystemExit) as refused:
                    runpy.run_path(str(SCRIPTS / 'boot.py'))
                self.assertEqual(refused.exception.code, 1)
                self.assertIn('GamerArcade-UDP-9777', sys.stdout.getvalue().splitlines()[-1])
            socket.assert_not_called()
        self.launch.assert_not_called()
        self.assertFalse(self.descriptor.exists())

    def test_windows_lan_checks_selected_program_and_running_guest(self):
        self.windows_boot(subprocess.CompletedProcess([], 0, 'first-draw-ok', ''))
        self.enterContext(patch('platform.machine', return_value='AMD64'))
        os.environ['GAMER_WINDOWS_LAN_STREAM'] = '1'
        options = self.release('one')
        del options['local_stream_only']
        (self.state / 'boot.json').write_text(json.dumps(options))
        approved = subprocess.CompletedProcess([], 0, '192.0.2.10\n', '')
        responses = list(self.commands.side_effect)
        responses[2] = subprocess.CompletedProcess([], 0, 'one', '')
        self.commands.side_effect = [responses[0], approved, *responses[1:]]
        runpy.run_path(str(SCRIPTS / 'boot.py'))
        policy = self.commands.call_args_list[1].kwargs['env']
        command = self.launch.call_args.args[0]
        self.assertEqual(policy['GAMER_CHECK_PROGRAM'], command[0])
        self.assertEqual(policy['GAMER_CHECK_PORT'], '9777')
        self.assertIn('hostfwd=udp:192.0.2.10:9777-:9777', command[command.index('-netdev') + 1])
        self.assertIn('"stream_address": "192.0.2.10"', sys.stdout.getvalue().splitlines()[-1])
        identity = subprocess.CompletedProcess([], 0, 'boot-id', '')
        self.commands.side_effect = [identity, approved]
        with self.assertRaises(SystemExit) as reused:
            runpy.run_path(str(SCRIPTS / 'boot.py'))
        self.assertEqual(reused.exception.code, 0)
        self.assertEqual(self.commands.call_args.kwargs['env']['GAMER_CHECK_PID'], '42')
        del os.environ['GAMER_WINDOWS_LAN_STREAM']
        self.commands.side_effect = [identity]
        with self.assertRaises(SystemExit) as refused:
            runpy.run_path(str(SCRIPTS / 'boot.py'))
        self.assertEqual(refused.exception.code, 1)
        self.assertIn('Stop the running Windows guest', sys.stdout.getvalue())
        self.launch.assert_called_once()

    @unittest.skipUnless(os.name == 'nt', 'Windows PowerShell parameter and firewall checks')
    def test_windows_firewall_filters_and_legacy_parameters(self):
        # Only the policy runs in PowerShell. Replace network queries with sample objects, not machine settings.
        run, popen = subprocess.run, subprocess.Popen
        self.windows_boot(None)
        self.enterContext(patch('platform.machine', return_value='AMD64'))
        os.environ['GAMER_WINDOWS_LAN_STREAM'] = '1'
        options = self.release('one')
        del options['local_stream_only']
        (self.state / 'boot.json').write_text(json.dumps(options))
        self.commands.side_effect = [next(self.commands.side_effect), OSError()]
        with self.assertRaises(SystemExit):
            runpy.run_path(str(SCRIPTS / 'boot.py'))
        policy = self.commands.call_args.args[0][-1]
        environment = self.commands.call_args.kwargs['env']
        fixture = r'''
function Find-NetRoute { [pscustomobject]@{IPAddress='192.0.2.10';InterfaceIndex=1} }
function Get-NetConnectionProfile { @{NetworkCategory='Private'} }
function Get-NetFirewallProfile { @{Enabled='True';AllowInboundRules='True'} }
function Get-NetFirewallRule {
    param($PolicyStore,$Name)
    if ($PolicyStore -ne 'ActiveStore' -or $Name -ne 'GamerArcade-UDP-9777') { throw 'Wrong rule' }
    @{Enabled='True';Direction='Inbound';Action='Allow';Profile='Private';PrimaryStatus='OK';EnforcementStatus='Enforced'}
}
function Get-NetFirewallApplicationFilter { @{Program=$env:GAMER_CHECK_PROGRAM} }
function Get-NetFirewallPortFilter { @{Protocol='UDP';LocalPort='9777';RemotePort='Any'} }
function Get-NetFirewallAddressFilter { @{LocalAddress='192.0.2.10';RemoteAddress='LocalSubnet'} }
function Get-NetFirewallServiceFilter { @{Service='Any'} }
function Get-NetFirewallInterfaceFilter { @{InterfaceAlias='Any'} }
function Get-NetFirewallInterfaceTypeFilter { @{InterfaceType='Any'} }
'''
        self.enterContext(patch('subprocess.Popen', popen))
        for original, replacement in [('', ''), ("NetworkCategory='Private'", "NetworkCategory='Public'"),
                                      ("'LocalSubnet'", "'Any'"), ("'9777'", "'Any'"),
                                      ("'Enforced'", "'InactiveProfile'"), ('$env:GAMER_CHECK_PROGRAM', "'other.exe'")]:
            with self.subTest(replacement=replacement):
                response = run(['powershell', '-NoProfile', '-NonInteractive', '-Command',
                                fixture.replace(original, replacement) + policy],
                               capture_output=True, text=True, env=environment, timeout=15)
                self.assertEqual(response.returncode, int(bool(original)), response.stderr)
                self.assertEqual(response.stdout.strip(), '' if original else '192.0.2.10')

        # Parse only the parameter blocks. A regression must not accidentally start a real VM in this test.
        for script, parameter in [('image-boot', 'BindIp'), ('gamer-launch', 'BindIp'),
                                  ('image-stream', 'HostAddress'), ('hzrun', 'HostAddress')]:
            source = (REPOSITORY / 'scripts/research/windows-guest' / (script + '.ps1')).read_text()
            parameters = source[:source.index('$root =')]
            check = ('function Probe {\n' + parameters + '\n$' + parameter + '\n}\nProbe\n'
                     'try { Probe -' + parameter + ' 192.0.2.10; exit 2 } catch { exit 0 }')
            response = run(['powershell', '-NoProfile', '-NonInteractive', '-Command', check],
                           capture_output=True, text=True, timeout=15)
            self.assertEqual(response.returncode, 0, response.stderr)
            self.assertEqual(response.stdout.strip(), '127.0.0.1', script)

    def test_windows_local_probes_override_host_lan_setting(self):
        self.windows_boot(None)
        self.enterContext(patch('platform.machine', return_value='AMD64'))
        os.environ['GAMER_WINDOWS_LAN_STREAM'] = '1'
        self.boot_release(self.release('one'), 'one')
        self.assertIn('"stream_address": "127.0.0.1"', sys.stdout.getvalue().splitlines()[-1])
        self.assertIn('hostfwd=udp:127.0.0.1:9777-:9777', str(self.launch.call_args.args[0]))

    def test_windows_uses_default_driver_and_checks_draw_before_ready(self):
        self.windows_boot(subprocess.CompletedProcess([], 0, 'first-draw-ok', ''))
        runpy.run_path(str(SCRIPTS / 'boot.py'))
        for name in ('VK_DRIVER_FILES', 'DISABLE_LAYER_AMD_SWITCHABLE_GRAPHICS_1'):
            self.assertEqual(self.launch.call_args.kwargs['env'].get(name), os.environ.get(name))
        self.assertTrue(json.loads(self.descriptor.read_text())['first_draw_verified'])
        self.assertIn('systemd-run --user', self.commands.call_args.args[0][-1])
        self.assertIn('StrictHostKeyChecking=yes', self.commands.call_args.args[0])
        self.assertEqual(self.commands.call_count, 4)

    def test_concurrent_windows_sessions_have_independent_disks_and_lifetimes(self):
        success = subprocess.CompletedProcess([], 0, 'first-draw-ok', '')
        self.windows_boot(success)
        options = self.state / 'boot.json'
        parameters = json.loads(options.read_text())
        del parameters['local_stream_only']
        options.write_text(json.dumps(parameters))
        os.environ['GAMER_WINDOWS_LAN_STREAM'] = '1'
        os.environ['GAMER_SESSION_ID'] = 'One'
        runpy.run_path(str(SCRIPTS / 'boot.py'))
        first = json.loads(self.descriptor.read_text())['sessions']['One']
        self.assertEqual((first['slot'], first['stream_port'], first['stream_address']), (0, 9777, '127.0.0.1'))
        self.assertIn(f'file={self.disk},', ' '.join(self.launch.call_args.args[0]))
        first_pin = (self.state / 'vm/known_hosts').read_bytes()

        def respond(text):
            return subprocess.CompletedProcess([], 0, text, '')

        # Reconnecting to the same game must not launch or resize another VM.
        self.commands.side_effect = [respond(first['boot_id'])]
        with self.assertRaises(SystemExit) as already:
            runpy.run_path(str(SCRIPTS / 'boot.py'))
        self.assertEqual(already.exception.code, 0)
        self.launch.assert_called_once()
        os.environ['GAMER_SESSION_ID'] = 'one'
        second = self.state / 'slots/1'
        facts = dict(hypervisor=True, session=1, commit=8192, available=8192, page_file_automatic=False,
                     total=16384, cores=8)
        for resource in ['available', 'commit']:
            self.commands.side_effect = [respond(json.dumps({**facts, resource: 4500}))]
            with self.assertRaises(SystemExit) as refused:
                runpy.run_path(str(SCRIPTS / 'boot.py'))
            self.assertEqual(refused.exception.code, 1)
            self.assertIn('Too little free memory', sys.stdout.getvalue())
            self.assertFalse((second / 'data.img').exists())
            self.assertEqual(json.loads(self.descriptor.read_text())['sessions'], {'One': first})
        self.launch.assert_called_once()

        (second / 'vm/key').touch()
        (second / 'vm/key.pub').touch()
        (second / 'data.img').write_bytes(b'second disk')
        self.launch.return_value.pid = 43
        self.commands.side_effect = [respond(json.dumps(facts)), respond('second ssh-ed25519 key2'), respond('image'), success]
        runpy.run_path(str(SCRIPTS / 'boot.py'))
        current = json.loads(self.descriptor.read_text())['sessions']
        self.assertEqual(current['One'], first)
        other = current['one']
        self.assertEqual(other['slot'], 1)
        self.assertNotEqual(other['identity_file'], first['identity_file'])
        self.assertNotEqual(other['stream_port'], first['stream_port'])
        self.assertIn(f"file={second / 'data.img'},", ' '.join(self.launch.call_args.args[0]))
        self.assertIn(f"udp:127.0.0.1:{other['stream_port']}-:9777", str(self.launch.call_args.args[0]))
        self.assertEqual(self.launch.call_args.kwargs['env']['TMP'], str(second / 'vm/snapshots'))
        self.assertEqual((self.state / 'vm/known_hosts').read_bytes(), first_pin)
        self.assertIn('gamer-second ssh-ed25519 key2', (second / 'vm/known_hosts').read_text())

        for identity, remaining in [('wrong', ''), ('second', 'pending save')]:
            self.commands.side_effect = [respond('43'), respond(identity), respond(remaining)]
            with self.assertRaises(SystemExit) as refused:
                runpy.run_path(str(SCRIPTS / 'shutdown.py'))
            self.assertEqual(refused.exception.code, 1)
            self.assertEqual(json.loads(self.descriptor.read_text())['sessions'], current)
        self.commands.side_effect = [respond(value) for value in ('43', 'second', '', '', 'trimmed', '', '')]
        runpy.run_path(str(SCRIPTS / 'shutdown.py'))
        self.assertEqual(json.loads(self.descriptor.read_text())['sessions'], {'One': first})
        self.assertEqual((second / 'data.img').read_bytes(), b'second disk')
        self.assertEqual(self.disk.read_bytes(), b'cache and saves')
        self.commands.reset_mock()
        with self.assertRaises(SystemExit) as stale:
            runpy.run_path(str(SCRIPTS / 'shutdown.py'))
        self.assertEqual(stale.exception.code, 0)
        os.environ.pop('GAMER_SESSION_ID')
        with self.assertRaises(SystemExit) as unscoped:
            runpy.run_path(str(SCRIPTS / 'shutdown.py'))
        self.assertEqual(unscoped.exception.code, 1)
        self.commands.assert_not_called()
        self.assertEqual(json.loads(self.descriptor.read_text())['sessions'], {'One': first})

    def test_windows_legacy_vm_requires_shutdown_without_killing_it(self):
        self.windows_boot(None)
        self.write_descriptor()
        current = self.descriptor.read_bytes()
        identity = json.loads(current)['boot_id']
        self.commands.side_effect = [subprocess.CompletedProcess([], 0, identity, '')]
        with self.assertRaises(SystemExit) as failure:
            runpy.run_path(str(SCRIPTS / 'boot.py'))
        self.assertEqual(failure.exception.code, 1)
        self.assertEqual(self.descriptor.read_bytes(), current)
        self.launch.assert_not_called()
        self.commands.assert_called_once()

    def test_failed_windows_draw_stops_only_the_new_vm(self):
        self.windows_boot(subprocess.CompletedProcess([], 1, '', 'First point or sample count failed'))
        with self.assertRaises(SystemExit) as failure:
            runpy.run_path(str(SCRIPTS / 'boot.py'))
        self.assertEqual(failure.exception.code, 1)
        self.assertIn('GAMER_WINDOWS_VULKAN_MANIFEST', sys.stdout.getvalue())
        self.assertEqual(self.commands.call_args.args[0][-1], 'sudo -n systemctl poweroff')
        self.launch.return_value.wait.assert_called_once_with(timeout=30)
        self.launch.return_value.kill.assert_not_called()
        self.assertFalse(self.descriptor.exists())
        self.assertEqual(self.disk.read_bytes(), b'cache and saves')

    def test_failed_admission_releases_only_the_new_session(self):
        self.windows_boot(subprocess.TimeoutExpired('ssh', 30))
        os.environ['GAMER_SESSION_ID'] = 'new'
        original = {'sessions': {'other': {'slot': 1, 'pid': 100, 'boot_id': 'other'}}}
        self.descriptor.write_text(json.dumps(original))
        with self.assertRaises(SystemExit):
            runpy.run_path(str(SCRIPTS / 'boot.py'))
        self.assertEqual(json.loads(self.descriptor.read_text()), original)
        self.launch.return_value.wait.assert_called_once()

    def test_interrupted_start_releases_only_a_dead_non_recovery_slot(self):
        self.windows_boot(None)
        os.environ['GAMER_SESSION_ID'] = 'new'
        for recovery, running in [(True, False), (False, True), (False, False)]:
            pending = {'slot': 0, 'pid': 42, 'recovery': recovery}
            self.descriptor.write_text(json.dumps({'sessions': {'new': pending}}))
            self.commands.side_effect = [subprocess.CompletedProcess([], 0, '42' if running else '', '')]
            with self.assertRaises(SystemExit) as stopped:
                runpy.run_path(str(SCRIPTS / 'shutdown.py'))
            self.assertEqual(stopped.exception.code, int(running or recovery))
            self.assertEqual(self.descriptor.exists(), running or recovery)
            self.assertEqual(self.disk.read_bytes(), b'cache and saves')

    def test_interrupted_upgrade_can_only_resume_the_selected_release(self):
        self.windows_boot(None)
        self.enterContext(patch('platform.machine', return_value='AMD64'))
        os.environ['GAMER_SESSION_ID'] = 'game'
        selected = self.release('one')
        reservations = []
        original = Path.replace

        def publish(path, target):
            if target == self.descriptor:
                reservations.append(path.read_bytes())
            return original(path, target)

        with patch.object(Path, 'replace', publish):
            self.boot_release(selected, 'one')
        history = self.state / 'artifacts/booted.json'
        expected = json.loads(history.read_bytes())
        history.unlink()
        self.descriptor.write_bytes(reservations[-2])
        for options, status in [(self.release('two'), 1), (selected, 0)]:
            (self.state / 'boot.json').write_text(json.dumps(options))
            self.commands.side_effect = [subprocess.CompletedProcess([], 0, text, '') for text in
                                         ('42', 'boot-id', 'first-draw-ok')]
            with self.assertRaises(SystemExit) as result:
                runpy.run_path(str(SCRIPTS / 'boot.py'))
            self.assertEqual(result.exception.code, status)
            self.launch.assert_called_once()
            if status:
                self.assertEqual(self.descriptor.read_bytes(), reservations[-2])
                self.assertFalse(history.exists())
        self.assertEqual(self.descriptor.read_bytes(), reservations[-1])
        self.assertEqual(json.loads(history.read_bytes()), expected)

    def test_cancelled_graphics_check_can_resume_only_the_pinned_guest(self):
        success = subprocess.CompletedProcess([], 0, 'first-draw-ok', '')
        self.windows_boot(success)
        os.environ['GAMER_SESSION_ID'] = 'game'
        reservations = []
        original = Path.replace

        def publish(path, target):
            if target == self.descriptor:
                reservations.append(json.loads(path.read_text()))
            return original(path, target)

        with patch.object(Path, 'replace', publish):
            runpy.run_path(str(SCRIPTS / 'boot.py'))
        ready = json.loads(self.descriptor.read_text())
        interrupted = reservations[-2]
        self.assertNotIn('boot_id', interrupted['sessions']['game'])
        self.descriptor.write_text(json.dumps(interrupted))
        active = self.snapshots / 'vl.abc123'
        active.write_bytes(b'active')
        running = subprocess.CompletedProcess([], 0, '42', '')
        identity = subprocess.CompletedProcess([], 0, 'boot-id', '')
        wrong = subprocess.CompletedProcess([], 0, 'another-guest', '')
        failure = subprocess.CompletedProcess([], 1, '', 'First point or sample count failed')
        pending = interrupted['sessions']['game']
        self.assertEqual(pending['pinned']['boot_id'], 'boot-id')
        for field, value in [('slot', 4), ('pid', 44), ('host_key', ''), ('identity_file', 'another-key')]:
            replacement = {**pending, 'pinned': {**pending['pinned'], field: value}}
            self.descriptor.write_text(json.dumps({'sessions': {'game': replacement}}))
            for kind in ('boot', 'shutdown'):
                with self.assertRaises(SystemExit) as rejected:
                    runpy.run_path(str(SCRIPTS / f'{kind}.py'))
                self.assertEqual(rejected.exception.code, 1)
        self.descriptor.write_text(json.dumps(interrupted))
        remaining = subprocess.CompletedProcess([], 0, 'pending save', '')
        for replies in ([running, wrong], [running, identity, remaining]):
            self.commands.side_effect = replies
            with self.assertRaises(SystemExit) as refused:
                runpy.run_path(str(SCRIPTS / 'shutdown.py'))
            self.assertEqual(refused.exception.code, 1)
            self.assertEqual(json.loads(self.descriptor.read_text()), interrupted)
        for replies in ([running, wrong], [running, identity, failure], [running, identity, success]):
            self.commands.side_effect = replies
            with self.assertRaises(SystemExit) as result:
                runpy.run_path(str(SCRIPTS / 'boot.py'))
            resumed = replies[-1] is success
            self.assertEqual(result.exception.code, 0 if resumed else 1)
            self.assertEqual(json.loads(self.descriptor.read_text()), ready if resumed else interrupted)
            self.assertEqual(active.read_bytes(), b'active')
            self.assertEqual(self.disk.read_bytes(), b'cache and saves')
            self.launch.assert_called_once()
            self.launch.return_value.kill.assert_not_called()

    def test_windows_draw_timeout_cannot_publish_a_descriptor(self):
        self.windows_boot(subprocess.TimeoutExpired('ssh', 30))
        with self.assertRaises(SystemExit):
            runpy.run_path(str(SCRIPTS / 'boot.py'))
        self.assertFalse(self.descriptor.exists())
        self.launch.return_value.wait.assert_called_once()

    def test_unverified_override_cannot_launch_qemu(self):
        self.windows_boot(None)
        manifest = self.state / 'amd-vulkan64.json'
        manifest.write_text('{}')
        os.environ['GAMER_WINDOWS_VULKAN_MANIFEST'] = str(manifest)
        with self.assertRaises(SystemExit):
            runpy.run_path(str(SCRIPTS / 'boot.py'))
        self.assertIn('does not match the verified package', sys.stdout.getvalue())
        self.launch.assert_not_called()

    def test_override_is_child_only(self):
        self.check_override(duplicate=False)

    def test_duplicate_driver_is_rejected(self):
        self.check_override(duplicate=True)

    def check_override(self, duplicate):
        driver = self.state / 'amdvlk64.dll'
        manifest = self.state / 'amd-vulkan64.json'
        modules = str(driver) + ('\nother/amdvlk64.dll\n' if duplicate else '\n')
        self.windows_boot(subprocess.CompletedProcess([], 0, 'first-draw-ok', ''), modules)
        driver.touch()
        manifest.touch()
        os.environ['GAMER_WINDOWS_VULKAN_MANIFEST'] = str(manifest)
        original = dict(os.environ)
        with patch('hashlib.file_digest') as digest:
            digest.return_value.hexdigest.side_effect = [
                '696c0f0d6437bb45bc757ad17e0a64fef184b942f228e4d3dd5f8e3312c04f84',
                'bcc242dae8ccc0f0f05dbae57058b2d2a2b887d82cbc8c5ae81ccf068b8e41c1',
            ]
            if duplicate:
                with self.assertRaises(SystemExit):
                    runpy.run_path(str(SCRIPTS / 'boot.py'))
                self.assertIn('exactly the verified Vulkan driver', sys.stdout.getvalue())
            else:
                runpy.run_path(str(SCRIPTS / 'boot.py'))
        child = self.launch.call_args.kwargs['env']
        self.assertEqual(child['VK_DRIVER_FILES'], str(manifest))
        self.assertEqual(child['DISABLE_LAYER_AMD_SWITCHABLE_GRAPHICS_1'], '1')
        self.assertEqual(dict(os.environ), original)
        self.assertEqual(self.descriptor.exists(), not duplicate)

    def test_missing_xwayland_stops_before_loading_egl(self):
        self.windows_boot(subprocess.CompletedProcess([], 0, 'first-draw-ok', ''))
        runpy.run_path(str(SCRIPTS / 'boot.py'))
        script = base64.b64decode(self.commands.call_args.args[0][-1].split()[1])
        with patch.object(Path, 'glob', return_value=[]), patch('time.monotonic', side_effect=[0, 20]), \
                patch('ctypes.CDLL') as load, self.assertRaisesRegex(SystemExit, 'Xwayland'):
            exec(script, {})
        load.assert_not_called()

    def test_first_draw_checks_every_pixel_and_sample_without_a_clear(self):
        self.windows_boot(subprocess.CompletedProcess([], 0, 'first-draw-ok', ''))
        runpy.run_path(str(SCRIPTS / 'boot.py'))
        script = base64.b64decode(self.commands.call_args.args[0][-1].split()[1])
        egl, gl = Mock(), Mock()
        egl.eglGetDisplay.return_value = egl.eglCreateContext.return_value = egl.eglCreatePbufferSurface.return_value = 1
        egl.eglChooseConfig.side_effect = lambda *args: setattr(args[-1]._obj, 'value', 1) or True
        gl.glCheckFramebufferStatus.return_value = 0x8CD5
        gl.glGetError.return_value = 0
        blue = bytes([0, 0, 255, 255])
        expected = blue * 12 + bytes([255] * 4) + blue * 12
        for samples, pixels, renderer, passes in [(1, expected, b'zink Venus', True), (0, expected, b'zink Venus', False),
                (1, blue * 25, b'zink Venus', False), (1, bytes(4) + expected[4:], b'zink Venus', False),
                (1, expected, b'zink Venus llvmpipe', False), (1, expected, b'virgl', False)]:
            with self.subTest(samples=samples, renderer=renderer), patch('ctypes.CDLL', side_effect=[egl, gl]), \
                    patch('os.getuid', return_value=1000, create=True), patch.dict(os.environ, clear=True), \
                    patch.object(Path, 'glob', side_effect=lambda pattern: [Path('X0')] if pattern.startswith('X') else []), \
                    patch.object(Path, 'is_socket', side_effect=[False, True]), patch('time.sleep') as sleep:
                gl.glBegin.reset_mock()
                gl.glGetString.return_value = renderer
                gl.glGetQueryObjectuiv.side_effect = lambda *args: setattr(args[-1]._obj, 'value', samples)
                gl.glReadPixels.side_effect = lambda *args: args[-1].__setitem__(slice(None), pixels)
                if passes:
                    exec(script, {})
                else:
                    with self.assertRaises(SystemExit):
                        exec(script, {})
                sleep.assert_called_once_with(0.25)
                self.assertEqual(os.environ['DISPLAY'], ':0')
                self.assertEqual(gl.glBegin.call_count, int(renderer == b'zink Venus'))
        gl.glClear.assert_not_called()
        gl.glBlitFramebuffer.assert_not_called()

    def test_cancel_before_publication_keeps_state_until_boot_can_retry(self):
        self.descriptor.unlink()
        pending = self.state / 'sessions' / 'one' / 'cache' / 'pending'
        pending.parent.mkdir(parents=True)
        pending.write_bytes(b'unconfirmed save')
        for name in ('vmlinuz', 'initramfs.img', 'rootfs.qcow2', 'vm/key', 'vm/key.pub'):
            (self.state / name).touch()
        (self.state / 'bin').mkdir()
        options = self.state / 'boot.json'
        options.write_text(json.dumps(dict(runtime_dir=str(self.state), image_dir=str(self.state), local_stream_only=True)))
        self.enterContext(patch.dict(os.environ, GAMER_PARAMETERS=str(options)))
        self.enterContext(patch('platform.system', return_value='Darwin'))
        self.enterContext(patch('platform.machine', return_value='arm64'))
        self.enterContext(patch('shutil.disk_usage')).return_value.free = 12 * 2**30
        launch = self.enterContext(patch('subprocess.Popen'))
        launch.return_value.pid = 45673
        launch.return_value.poll.return_value = None
        host = self.enterContext(patch('subprocess.run'))
        facts = [subprocess.CompletedProcess([], 0, str(value)) for value in (16 * 2**30, 8, 60)]
        host.side_effect = [*facts, InterruptedError()]
        with self.assertRaises(InterruptedError):
            runpy.run_path(str(SCRIPTS / 'boot.py'))
        self.assertFalse(self.descriptor.exists())
        # The first instance is now gone. Restart from the same state, then retry after publication.
        host.side_effect = [*facts, subprocess.CompletedProcess([], 0, 'guest-id ssh-ed25519 mock'),
                            subprocess.CompletedProcess([], 0, 'image'), subprocess.CompletedProcess([], 0, 'guest-id')]
        runpy.run_path(str(SCRIPTS / 'boot.py'))
        published = self.descriptor.read_bytes()
        with self.assertRaises(SystemExit) as result:
            runpy.run_path(str(SCRIPTS / 'boot.py'))
        self.assertEqual(result.exception.code, 0)
        self.assertEqual(launch.call_count, 2)
        self.assertEqual(self.descriptor.read_bytes(), published)
        self.assertEqual(self.disk.read_bytes(), b'cache and saves')
        self.assertEqual(pending.read_bytes(), b'unconfirmed save')

    def test_live_or_unreachable_environment_does_not_release_storage(self):
        descriptor = json.loads(self.descriptor.read_text())
        self.descriptor.write_text(json.dumps(dict(descriptor, boot_id='published')))
        active = self.snapshots / 'vl.abc123'
        active.write_bytes(b'active')
        with patch('platform.system', return_value='Darwin'), patch('os.kill') as signal, \
             patch('subprocess.run', return_value=subprocess.CompletedProcess([], 255, '')), \
             patch('subprocess.Popen') as launch:
            with self.assertRaises(SystemExit) as result:
                runpy.run_path(str(SCRIPTS / 'boot.py'))
            self.assertEqual(result.exception.code, 1)
            signal.assert_called_once_with(45673, 0)
            launch.assert_not_called()
        self.assertTrue(self.descriptor.exists())
        self.assertEqual(active.read_bytes(), b'active')
        self.assertEqual(self.disk.read_bytes(), b'cache and saves')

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
        self.descriptor.write_text(json.dumps(dict(transport='ssh', pid=45673, boot_id='boot-id', user='gamer', host='localhost', port=2022, identity_file='test')))


if __name__ == '__main__':
    unittest.main()
