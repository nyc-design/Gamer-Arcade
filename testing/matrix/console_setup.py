# /// script
# requires-python = ">=3.12"
# ///
"""Install matrix firmware in a fresh guest profile or release its disposable files."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

name, profile, mount, package, game, firmware, cleanup = SETTINGS
home = Path(profile)
root = Path(mount)
executable = Path('/var/lib/gamer/packages') / package
flash = home / '.config/rpcs3/dev_flash'
vita = home / 'vita'
title = vita / 'ux0/app' / Path(game).parent.name
# Do not remove the whole profile. The emulator may have written saves alongside its installed files.
disposable = [flash] if name == 'rpcs3' else [title, *(vita / part for part in ('os0', 'pd0', 'vs0', 'sa0', 'PUP_DEC'))]
install_log = home / '.cache/rpcs3/RPCS3.log'
if not cleanup and name == 'rpcs3' and (flash.exists() or install_log.exists()):
    raise ValueError('RPCS3 setup requires a fresh profile')
teardown_error = False
status = 'failed'
try:
    if not cleanup:
        # A retained package can change between sessions. Check the cached executable before running its installer.
        with executable.open('rb') as source:
            if hashlib.file_digest(source, 'sha256').hexdigest() != executable.parent.name:
                status = 'package'
    if not cleanup and status != 'package':
        environment = dict(os.environ, HOME=profile, XDG_CONFIG_HOME=str(home / '.config'),
                           XDG_DATA_HOME=str(home / '.local/share'), XDG_CACHE_HOME=str(home / '.cache'))
        if name == 'rpcs3':
            installer = [executable, '--headless', '--installfw']
        else:
            vita.mkdir()
            config = home / 'vita.yml'
            config.write_text(f'pref-path: {json.dumps(str(vita))}\ninitial-setup: true\n')
            installer = [executable, '--config-location', config, '--firmware']

        # Give the installer the same bytes we checked, even if the mounted source changes during setup.
        for relative, expected in firmware.items():
            with tempfile.TemporaryDirectory(dir=home) as directory:
                local = Path(directory) / Path(relative).name
                shutil.copyfile(root / relative, local)
                with local.open('rb') as source:
                    if hashlib.file_digest(source, 'sha256').hexdigest() != expected:
                        status = 'changed'
                        break
                result = subprocess.run([*installer, local], cwd=home, env=environment, timeout=180,
                                        stdin=subprocess.DEVNULL, stderr=subprocess.STDOUT,
                                        stdout=subprocess.PIPE if name == 'rpcs3' else subprocess.DEVNULL)
                if result.returncode:
                    # RPCS3 33afa21f can fail in the object destructor after InstallPup reports success.
                    # Never accept exit 143 alone or reuse evidence from an earlier installation.
                    teardown_error = (name == 'rpcs3' and result.returncode == 143
                                      and b'33afa21f' in result.stdout
                                      and b'Emulation object is unavailable (process teardown)' in result.stdout
                                      and b'GUI: Successfully installed PS3 firmware version ' in install_log.read_bytes())
                    if not teardown_error:
                        break
        else:
            # Both command-line installers can exit zero when required files are still missing.
            if name == 'rpcs3':
                library = flash / 'sys/external/liblv2.sprx'
                if library.is_file() and library.stat().st_size:
                    status = 'ready'
            elif not any(path.is_file() and path.stat().st_size for path in (vita / 'vs0').rglob('*')):
                status = 'system'
            elif not any(path.is_file() and path.stat().st_size for path in (vita / 'sa0').rglob('*.pvf')):
                status = 'fonts'
            else:
                # Vita3K resolves an installed title ID in ux0/app. Never let the emulator write into the source title.
                shutil.copytree((root / game).parent, title)
                if all((title / part).is_file() and (title / part).stat().st_size for part in ('eboot.bin', 'sce_sys/param.sfo')):
                    status = 'ready'
except (OSError, subprocess.TimeoutExpired):
    status = 'failed'
finally:
    if cleanup or status != 'ready':
        for folder in disposable:
            if folder.exists():
                if folder.resolve() != folder:
                    raise ValueError('Redirected console setup directory')
                shutil.rmtree(folder)

print('::result:: ' + json.dumps({'status': 'released' if cleanup else status, 'teardown_error': teardown_error}))
