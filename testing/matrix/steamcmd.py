# /// script
# requires-python = ">=3.12"
# ///
"""Check SteamCMD startup or desktop bootstrap dependencies without logging in."""

import json
from pathlib import Path
import shutil
import subprocess
import tempfile

packages = Path('/var/lib/gamer/packages')
steam, libc, gcc = [packages / checksum / 'content' for checksum in PACKAGE_HASHES]
with tempfile.TemporaryDirectory(dir='/var/lib/gamer/sessions/matrix21/work') as home:
    # SteamCMD updates its own files. Never run the updater in the shared package cache.
    shutil.copytree(steam, Path(home) / 'cmd', symlinks=True)
    # The updater restarts a 32-bit binary by path, so the interpreter must exist at its normal Linux path.
    command = [
        'bwrap', '--die-with-parent', '--unshare-pid', '--new-session',
        '--ro-bind', '/usr', '/usr', '--ro-bind', '/etc', '/etc',
        '--ro-bind-try', '/run/systemd/resolve', '/run/systemd/resolve',
        '--dev', '/dev', '--proc', '/proc', '--tmpfs', '/tmp',
        '--symlink', 'usr/bin', 'bin', '--symlink', 'usr/lib', 'lib64',
        '--ro-bind', libc / 'usr/lib32', '/lib32', '--ro-bind', gcc / 'usr/lib32', '/gcc32',
        '--dir', '/lib', '--symlink', '/lib32/ld-linux.so.2', '/lib/ld-linux.so.2',
        '--bind', home, '/home/test', '--setenv', 'HOME', '/home/test',
        '--chdir', '/home/test/cmd',
    ]
    linkage = CHECK_LINKAGE
    if linkage:
        # Resolve the desktop binary's direct dependencies without starting the updater or sharing a display.
        runtime = '/home/test/cmd/ubuntu12_32/steam-runtime'
        libraries = f'{runtime}/lib/i386-linux-gnu:{runtime}/usr/lib/i386-linux-gnu:/home/test/cmd/ubuntu12_32'
        command.extend(['--unshare-net', '--setenv', 'LD_LIBRARY_PATH', '/lib32:/gcc32:' + libraries,
                        '/lib/ld-linux.so.2', '--list', './ubuntu12_32/steam'])
    else:
        command.extend(['--setenv', 'LD_LIBRARY_PATH', '/lib32:/gcc32', '/bin/bash', './steamcmd.sh', '+quit'])
    process = subprocess.run(command, env={'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8'},
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=125)
    result = {'status': 'incomplete', 'exit_code': process.returncode}
    if linkage:
        if process.returncode == 0 and b'libc.so.6' in process.stdout and b'not found' not in process.stdout:
            result['status'] = 'linked'
        result.update(vulkan32=Path('/usr/lib32/libvulkan.so.1').is_file(),
                      venus32=Path('/usr/lib32/libvulkan_virtio.so').is_file(), gl32=Path('/usr/lib32/libGL.so.1').is_file())
    elif (process.returncode == 0 and b'Steam Console Client' in process.stdout
          and (Path(home) / 'cmd/linux32/steamclient.so').is_file()):
        result['status'] = 'ready'
print('::result:: ' + json.dumps(result))
