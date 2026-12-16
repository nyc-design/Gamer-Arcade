"""Exercise disposable VM storage on the two test hosts using the pinned image and this checkout's procedures."""

import json
import os
from pathlib import Path
import platform
import shutil
import socket
import subprocess
import sys
import tempfile

if platform.system() not in ('Windows', 'Darwin'):
    sys.exit('This test needs a Mac or Windows test arcade.')

base = Path.home() / 'gamer-build/baseline-21'
repository = Path(__file__).resolve().parents[2]
windows = os.name == 'nt'
subprocess.run([sys.executable, '-X', 'utf8', repository / 'procedures/build.py'], check=True, capture_output=True)
with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as check:
    check.bind(('0.0.0.0', 9777))

# Keep the test state for inspection if boot or shutdown fails. Never point this script at a live state folder.
state = Path(tempfile.mkdtemp(prefix='storage-test-', dir=base))
print('Private test state:', state.name, flush=True)
parameters = state / 'parameters.json'
parameters.write_text(json.dumps({'image_dir': str(base / 'image'), 'runtime_dir': str(base / 'runtime'), 'data_disk_gb': 8}))
environment = dict(os.environ, GAMER_STATE_DIR=str(state), GAMER_PARAMETERS=str(parameters), PYTHONUTF8='1')
descriptor = state / 'environment.json'
snapshots = state / 'vm/snapshots'
data = state / 'data.img'


def procedure(name):
    return subprocess.run([sys.executable, '-X', 'utf8', repository / 'procedures/dist' / (name + '.py')], env=environment, capture_output=True, text=True, timeout=360)


def guest(command):
    subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', '-o', f'UserKnownHostsFile="{state / "vm/known_hosts"}"',
                    '-i', details['identity_file'], '-p', str(details['port']), 'gamer@127.0.0.1', command], check=True, timeout=60)


def allocated():
    if windows:
        import ctypes
        from ctypes import wintypes
        high = wintypes.DWORD()
        low = ctypes.windll.kernel32.GetCompressedFileSizeW(str(data), ctypes.byref(high))
        return (high.value << 32) + (low & 0xffffffff)
    return data.stat().st_blocks * 512


for cycle in range(3):
    if windows and cycle == 0:
        snapshots.mkdir(parents=True)
        (snapshots / 'vl.Abc123').touch()
    started = procedure('boot')
    if started.returncode:
        sys.exit('Boot failed: ' + started.stdout[-350:])
    details = json.loads(descriptor.read_text())
    crashed = False
    try:
        if windows:
            active = list(snapshots.glob('vl.*'))
            assert len(active) == 1 and active[0].stat().st_size > 0, 'snapshot not isolated'
        guest('mountpoint -q /var/lib/gamer && test ! -e /tmp/volatile-test && touch /tmp/volatile-test')
        if cycle == 0:
            guest('echo persistent > /var/lib/gamer/keep-test; sync')
        else:
            guest('grep -qx persistent /var/lib/gamer/keep-test')
        before = allocated()
        guest('dd if=/dev/urandom of=/var/lib/gamer/remove-test bs=1M count=128 conv=fsync status=none')
        written = allocated()
        guest('rm /var/lib/gamer/remove-test && sync')
        if windows and cycle == 1:
            # The test owns this VM. Verify the private VM path on the target process before simulating a crash.
            subprocess.run(['powershell', '-NoProfile', '-Command',
                            f"$p = Get-CimInstance Win32_Process -Filter 'ProcessId={int(details['pid'])}'; "
                            "if ($p.Name -ne 'qemu-system-x86_64.exe' -or !$p.CommandLine.Contains($env:GAMER_STATE_DIR)) { exit 1 }; "
                            'Stop-Process -Id $p.ProcessId -Force -ErrorAction Stop; Wait-Process -Id $p.ProcessId -Timeout 10 -ErrorAction SilentlyContinue; exit 0'],
                           env=environment, check=True, timeout=20)
            crashed = True
            assert active[0].exists(), 'expected an interrupted snapshot'
            print('Interrupted VM left private snapshot bytes:', active[0].stat().st_size, flush=True)
    finally:
        if not crashed:
            stopped = procedure('shutdown')
            if stopped.returncode or descriptor.exists():
                sys.exit('Shutdown failed: ' + stopped.stdout[-300:])
            assert not list(snapshots.glob('vl.*')), 'snapshot still present'
    after = allocated()
    print('cycle', cycle, 'allocated before, written, after:', before, written, after, flush=True)
    if not windows:
        assert written - after > 96 * 2**20, 'trim did not reclaim the test allocation'

if not descriptor.exists():
    shutil.rmtree(state)
print('Clean shutdown and persistence checks passed.')
