import io
import json
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import run


@patch.multiple(run, WINDOWS=False, MAC=False)
class ConsoleSetupTests(unittest.TestCase):
    def setUp(self):
        self.state = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = self.state / 'mount'
        self.enterContext(patch.multiple(run, ROOT=self.root, MOUNT=self.root.as_posix() + '/'))
        self.enterContext(patch.dict(run.AMD64_FIXTURES))
        self.enterContext(patch.dict(run.ARM64_FIXTURES))
        self.installers = []
        self.teardown = None
        self.missing = set()

    def stage(self, name, fixtures):
        filename = fixtures[name][0]
        package = self.root / 'Emulators' / filename
        package.parent.mkdir(exist_ok=True, parents=True)
        package.write_bytes(filename.encode())
        checksum = run.digest(package)
        fixtures[name] = (filename, checksum)
        cached = self.state / 'packages' / checksum / filename
        cached.parent.mkdir(parents=True)
        shutil.copyfile(package, cached)
        game = self.root / 'Games' / run.CASES[name][1]
        game.parent.mkdir(exist_ok=True, parents=True)
        game.write_bytes(b'game')
        if name == 'vita3k':
            (game.parent / 'sce_sys').mkdir(exist_ok=True)
            (game.parent / 'sce_sys/param.sfo').write_bytes(b'metadata')
        for relative in run.CONSOLE_FIRMWARE[name]:
            path = self.root / relative
            path.parent.mkdir(exist_ok=True, parents=True)
            payload = path.name.encode()
            header = bytearray(128 if name == 'rpcs3' else 160)
            header[:5] = b'SCEUF'
            if name == 'rpcs3':
                header[24:32] = (1).to_bytes(8, 'big')
                header[32:40] = len(header).to_bytes(8, 'big')
                header[40:48] = len(payload).to_bytes(8, 'big')
            else:
                header[24:28] = (1).to_bytes(4, 'little')
            path.write_bytes(header + payload)
        return game

    def test_matching_cpu_and_digest_are_both_required(self):
        for name in run.CONSOLE_FIRMWARE:
            self.stage(name, run.AMD64_FIXTURES)
            _, inventory = run.preflight('darwin-arm64', [name])
            self.assertIn('missing or ambiguous Emulators', inventory[name][1])
            self.stage(name, run.ARM64_FIXTURES)
            for host, fixtures in [('windows-x86_64', run.AMD64_FIXTURES), ('darwin-arm64', run.ARM64_FIXTURES),
                                   ('linux-aarch64', run.ARM64_FIXTURES), ('linux-x86_64', run.AMD64_FIXTURES)]:
                _, inventory = run.preflight(host, [name])
                paths, problems = inventory[name]
                self.assertEqual(problems, [])
                self.assertEqual(paths['sha256'], fixtures[name][1])
                self.assertEqual(paths['Emulators'].name, fixtures[name][0])
            paths['Emulators'].write_bytes(b'wrong build')
            _, inventory = run.preflight('windows-x86_64', [name])
            self.assertIn('wrong amd64 fixture package', inventory[name][1])

    def test_vita_uses_the_versioned_build_alongside_an_older_continuous_release(self):
        for host, arch, fixtures in [('windows-x86_64', 'x86_64', run.AMD64_FIXTURES),
                                     ('darwin-arm64', 'aarch64', run.ARM64_FIXTURES)]:
            self.stage('vita3k', fixtures)
            original = self.root / 'Emulators' / f'Vita3K-{arch}.AppImage'
            original.write_bytes(b'previous release')
            _, inventory = run.preflight(host, ['vita3k'])
            paths, problems = inventory['vita3k']
            self.assertEqual(problems, [])
            self.assertEqual(paths['Emulators'].name, f'Vita3K-7546104e-{arch}.AppImage')
            self.assertEqual(original.read_bytes(), b'previous release')

    def test_citra_and_unpinned_arm_packages_do_not_use_lookalikes(self):
        (self.root / 'Emulators').mkdir(parents=True)
        for name in ('citra', 'mupen64plus'):
            (self.root / 'Emulators' / (name + '.AppImage')).write_bytes(b'unverified')
            _, inventory = run.preflight('darwin-arm64', [name])
            self.assertIn(f'no verified {name} package for aarch64', inventory[name][1])

    def test_incomplete_title_and_missing_invalid_or_duplicate_fonts_block_preflight(self):
        game = self.stage('vita3k', run.AMD64_FIXTURES)
        (game.parent / 'sce_sys/param.sfo').unlink()
        main, fonts = [self.root / path for path in run.CONSOLE_FIRMWARE['vita3k']]
        for data, reason in [(b'', 'missing Vita font'), (b'not firmware', 'invalid Vita font'),
                             (main.read_bytes(), 'Vita firmware and font packages must be different')]:
            fonts.write_bytes(data)
            _, inventory = run.preflight('windows-x86_64', ['vita3k'])
            errors = '; '.join(inventory['vita3k'][1])
            self.assertIn('missing Vita title metadata', errors)
            self.assertIn(reason, errors)
            self.assertNotIn(str(self.root), errors)
            self.assertNotIn(run.digest(main), errors)

    def install(self, command, *, cwd, env, **options):
        self.installers.append(command)
        self.profile = cwd
        self.assertEqual(Path(env['HOME']), cwd)
        self.assertEqual(Path(env['XDG_CONFIG_HOME']), cwd / '.config')
        self.assertTrue(command[-1].is_relative_to(cwd))
        outputs = {'PS3UPDAT.PUP': '.config/rpcs3/dev_flash/sys/external/liblv2.sprx',
                   'PSVUPDAT.PUP': 'vita/vs0/sys/module.suprx', 'PSP2UPDAT.PUP': 'vita/sa0/data/font/pvf/ltn0.pvf'}
        if command[-1].name not in self.missing:
            output = cwd / outputs[command[-1].name]
            output.parent.mkdir(parents=True)
            output.write_bytes(b'installed')
        if self.teardown:
            code, message, log = self.teardown
            destination = cwd / '.cache/rpcs3/RPCS3.log'
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(log)
            return subprocess.CompletedProcess(command, code, stdout=message)
        return subprocess.CompletedProcess(command, 0)

    def procedure(self, kind, parameters=None, *, script=None, **options):
        if kind == 'cache':
            return {}
        if kind == 'action':
            return {'windows': []}
        self.assertEqual(kind, 'configure')
        script = script.replace("'/var/lib/gamer/packages'", repr(str(self.state / 'packages')))
        with redirect_stdout(io.StringIO()) as output, patch('subprocess.run', side_effect=self.install):
            exec(script, {})
        return json.loads(output.getvalue().removeprefix('::result:: '))

    def launch(self, name, api, inventory):
        case = next(row for row in run.select_cases('fast', [name], set()) if row['requested_api'] == api)
        case.update(lane='gamer', refresh_hz='')
        session = {'inventory': inventory, 'cached': {}, 'clean': True}
        exited = {'finished': {'reason': 'exited'}, 'markers': []}
        with (patch.object(run, 'run', side_effect=self.procedure), patch.object(run, 'queue', return_value='owned') as queue,
              patch.object(run, 'wait', return_value=exited), patch.object(run, 'call', return_value=exited)):
            try:
                run.run_case(case, session)
            except run.InvalidRun:
                queue.assert_not_called()
                raise
        self.assertTrue(session['clean'])
        return queue.call_args.args[1]['argv']

    def test_ps3_installs_headlessly_then_launches_the_iso_with_its_renderer(self):
        game = self.stage('rpcs3', run.AMD64_FIXTURES)
        _, inventory = run.preflight('windows-x86_64', ['rpcs3'])
        argv = self.launch('rpcs3', 'opengl', inventory)
        self.assertEqual(self.installers[0][1:3], ['--headless', '--installfw'])
        self.assertEqual(argv[-1], game.as_posix())
        self.assertIn('--no-gui', argv)
        self.assertIn('Renderer: OpenGL', Path(argv[argv.index('--config') + 1]).read_text())
        self.assertFalse((self.profile / '.config/rpcs3/dev_flash').exists())
        self.assertTrue(game.is_file())

    def test_ps3_teardown_requires_the_pinned_failure_and_a_complete_install(self):
        self.stage('rpcs3', run.AMD64_FIXTURES)
        _, inventory = run.preflight('windows-x86_64', ['rpcs3'])
        message = b'Emulation object is unavailable (process teardown)\nBuild: 0.0.44-20769-33afa21f Alpha'
        success = b'GUI: Successfully installed PS3 firmware version 4.93.'
        self.teardown = (143, message, success)
        with redirect_stdout(io.StringIO()) as output:
            self.launch('rpcs3', 'vulkan', inventory)
        self.assertIn('exit 143', output.getvalue())
        with (patch.object(run, 'run', side_effect=self.procedure), self.assertRaisesRegex(ValueError, 'fresh profile'),
              run.prepare_console('rpcs3', inventory['rpcs3'][0], self.profile.as_posix(), 'emulator', 'vulkan', {})):
            self.fail('A stale installation log must not qualify a second attempt')
        self.assertEqual(len(self.installers), 1)
        for code, diagnostic, log in [(1, message, success), (143, b'33afa21f', success),
                                      (143, message.replace(b'33afa21f', b'other'), success), (143, message, b'')]:
            self.teardown = (code, diagnostic, log)
            with self.assertRaisesRegex(run.InvalidRun, 'rpcs3 firmware'):
                self.launch('rpcs3', 'vulkan', inventory)
        self.teardown = (143, message, success)
        self.missing = {'PS3UPDAT.PUP'}
        with self.assertRaisesRegex(run.InvalidRun, 'rpcs3 firmware'):
            self.launch('rpcs3', 'vulkan', inventory)

    def test_vita_launch_preserves_nested_title_and_releases_only_disposable_files(self):
        game = self.stage('vita3k', run.ARM64_FIXTURES)
        _, inventory = run.preflight('darwin-arm64', ['vita3k'])
        paths = inventory['vita3k'][0]
        profile = self.state / 'work' / 'trial'
        profile.mkdir(parents=True)
        with patch.object(run, 'run', side_effect=self.procedure), run.prepare_console(
                'vita3k', paths, profile.as_posix(), 'emulator', 'vulkan', {'clean': True}) as argv:
            self.assertEqual([command[-1].name for command in self.installers], ['PSVUPDAT.PUP', 'PSP2UPDAT.PUP'])
            self.assertEqual(argv[argv.index('--backend-renderer') + 1], 'Vulkan')
            self.assertEqual(argv[argv.index('--installed-path') + 1], 'PCSE00755')
            title = profile / 'vita/ux0/app/PCSE00755'
            self.assertEqual((title / 'sce_sys/param.sfo').read_bytes(), b'metadata')
            (title / 'eboot.bin').write_bytes(b'private copy')
            save = profile / 'vita/ux0/user/save'
            save.parent.mkdir()
            save.write_bytes(b'pending')
        self.assertEqual(game.read_bytes(), b'game')
        self.assertEqual(save.read_bytes(), b'pending')
        for folder in (title, profile / 'vita/vs0', profile / 'vita/sa0'):
            self.assertFalse(folder.exists())

    def test_truncated_firmware_and_swapped_console_inputs_are_rejected(self):
        for name in run.CONSOLE_FIRMWARE:
            self.stage(name, run.AMD64_FIXTURES)
        ps3, vita = [self.root / run.CONSOLE_FIRMWARE[name][0] for name in ('rpcs3', 'vita3k')]
        originals = ps3.read_bytes(), vita.read_bytes()
        for first, second in [(originals[0][:-1], originals[1][:160]), originals[::-1]]:
            ps3.write_bytes(first)
            vita.write_bytes(second)
            _, inventory = run.preflight('windows-x86_64', run.CONSOLE_FIRMWARE)
            self.assertIn('invalid PS3UPDAT.PUP', inventory['rpcs3'][1])
            self.assertIn('invalid PSVUPDAT.PUP', inventory['vita3k'][1])

    def test_cached_emulator_is_checked_before_installing_firmware(self):
        self.stage('rpcs3', run.AMD64_FIXTURES)
        _, inventory = run.preflight('windows-x86_64', ['rpcs3'])
        filename, checksum = run.AMD64_FIXTURES['rpcs3']
        (self.state / 'packages' / checksum / filename).write_bytes(b'changed')
        with self.assertRaisesRegex(run.InvalidRun, 'cached emulator changed'):
            self.launch('rpcs3', 'vulkan', inventory)
        self.assertFalse(self.installers)

    def test_unconfirmed_stop_keeps_the_running_guests_files(self):
        self.stage('rpcs3', run.AMD64_FIXTURES)
        _, inventory = run.preflight('windows-x86_64', ['rpcs3'])
        paths = inventory['rpcs3'][0]
        profile = self.state / 'work' / 'trial'
        profile.mkdir(parents=True)
        session = {'clean': True}
        with patch.object(run, 'run', side_effect=self.procedure), run.prepare_console(
                'rpcs3', paths, profile.as_posix(), 'emulator', 'opengl', session):
            session['clean'] = False
        self.assertTrue((profile / '.config/rpcs3/dev_flash/sys/external/liblv2.sprx').is_file())

    def test_changed_firmware_and_zero_exit_without_installed_files_stop_launch(self):
        self.stage('vita3k', run.AMD64_FIXTURES)
        _, inventory = run.preflight('windows-x86_64', ['vita3k'])
        for missing, failure in [('PSP2UPDAT.PUP', 'Vita fonts'), ('PSVUPDAT.PUP', 'Vita system')]:
            self.missing = {missing}
            with self.assertRaisesRegex(run.InvalidRun, failure):
                self.launch('vita3k', 'vulkan', inventory)
            self.assertFalse((self.profile / 'vita/sa0').exists())
            self.assertFalse((self.profile / 'vita/vs0').exists())
        self.stage('rpcs3', run.AMD64_FIXTURES)
        _, inventory = run.preflight('windows-x86_64', ['rpcs3'])
        self.missing = {'PS3UPDAT.PUP'}
        with self.assertRaisesRegex(run.InvalidRun, 'rpcs3 firmware'):
            self.launch('rpcs3', 'opengl', inventory)
        (self.root / run.CONSOLE_FIRMWARE['rpcs3'][0]).write_bytes(b'changed')
        self.installers.clear()
        with self.assertRaisesRegex(run.InvalidRun, 'firmware changed'):
            self.launch('rpcs3', 'opengl', inventory)
        self.assertFalse(self.installers)
