# /// script
# requires-python = ">=3.12"
# ///
"""Check the Steam console bootstrap in a disposable guest home without logging in."""

import json
from pathlib import Path
import shutil
import subprocess
import tempfile

packages = Path('/var/lib/gamer/packages')
steam, libc, gcc = [packages / checksum / 'content' for checksum in PACKAGE_HASHES]
with tempfile.TemporaryDirectory(dir='/var/lib/gamer/sessions/matrix21/work') as home:
    # SteamCMD updates its own files. Never run the updater in the shared package cache.
    shutil.copytree(steam, Path(home) / 'cmd')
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
        '--setenv', 'LD_LIBRARY_PATH', '/lib32:/gcc32', '--chdir', '/home/test/cmd',
        '/bin/bash', './steamcmd.sh', '+quit',
    ]
    process = subprocess.run(command, env={'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8'},
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=125)
    ready = (process.returncode == 0 and b'Steam Console Client' in process.stdout
             and (Path(home) / 'cmd/linux32/steamclient.so').is_file())
print('::result:: ' + json.dumps({'status': 'ready' if ready else 'incomplete', 'exit_code': process.returncode}))
