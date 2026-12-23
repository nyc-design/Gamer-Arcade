"""Exercise disposable VM storage on the two test hosts using the pinned image and this checkout's procedures."""

import atexit
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from host_storage import MIN_FREE, allocated, watch
from storage.recover import enrollment_file, finish_trial

if platform.system() not in ('Windows', 'Darwin'):
    sys.exit('This test needs a Mac or Windows test arcade.')

base = Path.home() / 'gamer-build/baseline-21'
repository = Path(__file__).resolve().parents[2]
windows = os.name == 'nt'
# Keep the test state for inspection if boot or shutdown fails. Never point this script at a live state folder.
state = Path(tempfile.mkdtemp(prefix='storage-test-', dir=base))
watch(base, 'storage VM', state / 'data.img')
print('Private test state:', state.name, flush=True)
if shutil.disk_usage(state).free < MIN_FREE:
    sys.exit('Need at least 32 GiB free on the guest state volume.')
subprocess.run([sys.executable, '-X', 'utf8', repository / 'procedures/build.py'], check=True, capture_output=True)
with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as check:
    check.bind(('127.0.0.1', 9777))

default_runtime = base / 'runtime'
if windows:
    manifest = json.loads((repository / 'testing/21-storage2.json').read_text())
    default_runtime = base.parent / 'runtimes' / manifest['targets']['windows-x86_64']['runtime']['version']
runtime = Path(os.environ.get('GAMER_TEST_RUNTIME_DIR', default_runtime)).resolve(strict=True)
image = Path(os.environ.get('GAMER_TEST_IMAGE_DIR', base / 'image')).resolve(strict=True)

parameters = state / 'parameters.json'
parameters.write_text(json.dumps({'image_dir': str(image), 'runtime_dir': str(runtime),
                                  'data_disk_gb': 8, 'local_stream_only': True}))
environment = dict(os.environ, GAMER_STATE_DIR=str(state), GAMER_PARAMETERS=str(parameters), PYTHONUTF8='1')
descriptor = state / 'environment.json'
snapshots = state / 'vm/snapshots'
data = state / 'data.img'


def request(route, body=None):
    message = urllib.request.Request('http://127.0.0.1:18783/admin/' + route, data=json.dumps(body).encode() if body else None, headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(message, timeout=10) as answer:
        return json.load(answer)


# Windows permits QEMU to leave the agent's job but not every shell's job. Use the real agent there.
if windows:
    with socket.socket() as check:
        check.bind(('127.0.0.1', 18783))
    tools = Path.home() / 'gamer-shader-test/arcade-tools'
    environment['PATH'] = str(tools) + os.pathsep + environment['PATH']
    agent = [base / 'agent/gamer-arcade-agent-windows-x86_64.exe', '--state-dir', state]
    (state / 'config.json').write_text(json.dumps({'test_keys': {'test-1': (repository / 'testing/keys/test-1.pub').read_text().strip()}}))
    server = subprocess.Popen([tools / 'uv.exe', 'run', repository / 'testing/mock_backend/server.py', '--redis', 'redis://127.0.0.1:6399', '--port', '18783'], env=environment, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    @atexit.register
    def stop_mock():
        if server.poll() is None:
            subprocess.run(['taskkill', '/T', '/F', '/PID', str(server.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
            server.wait(timeout=10)
    for _ in range(60):
        if server.poll() is not None:
            sys.exit('Storage test backend exited.')
        try:
            code = request('codes', {'arcade_id': state.name})['code']
            break
        except OSError:
            time.sleep(0.5)
    else:
        sys.exit('Storage test backend is not ready.')
    enrollment = subprocess.run([*agent, 'enrol', '--backend', 'http://127.0.0.1:18783', '--code', code, '--name', state.name], env=environment, capture_output=True, timeout=30)
    if enrollment.returncode:
        sys.exit('Test enrollment failed.')
    worker = subprocess.Popen([*agent, 'run'], env=environment, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    atexit.register(worker.terminate)

    for _ in range(40):
        if request('online/' + state.name)['online']:
            break
        time.sleep(0.5)
    else:
        sys.exit('Test agent did not connect.')


def procedure(name):
    if not windows:
        return subprocess.run([sys.executable, '-X', 'utf8', repository / 'procedures/dist' / (name + '.py')], env=environment, capture_output=True, text=True, timeout=360)
    command = request('commands', {'arcade_id': state.name, 'kind': name, 'procedure': name + '@1', 'runs_on': 'host', 'parameters': json.loads(parameters.read_text()) if name == 'boot' else {}})
    deadline = time.monotonic() + 360
    while time.monotonic() < deadline:
        record = request('commands/' + command['command_id'])
        if record['finished'] is not None:
            status = record['status']
            if status != 'succeeded':
                result = next((marker['data'] for marker in reversed(record['markers']) if marker['kind'] == 'result'), {})
                status = result.get('error', status)
            return subprocess.CompletedProcess([name], int(record['status'] != 'succeeded'), status)
        time.sleep(0.5)
    sys.exit(name + ' timed out')


def guest(command):
    subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', '-o', f'UserKnownHostsFile="{state / "vm/known_hosts"}"',
                    '-i', details['identity_file'], '-p', str(details['port']), 'gamer@127.0.0.1', command], check=True, timeout=60)


# Exercise the same persistent directories as the package store and the unflushed WebDAV cache.
package_hash = hashlib.sha256(b'trial package').hexdigest()
package = f'packages/{package_hash}'
cache = 'sessions/storage-test/cache'
if windows:
    identity = enrollment_file(state).read_bytes()

for cycle in range(3):
    if shutil.disk_usage(state).free < MIN_FREE:
        sys.exit('Need at least 32 GiB free for another boot.')
    if windows and cycle == 0:
        snapshots.mkdir(parents=True)
        (snapshots / 'vl.Abc123').touch()
    started = procedure('boot')
    if started.returncode:
        sys.exit('Boot failed: ' + started.stdout[-350:])
    details = json.loads(descriptor.read_text())
    crashed = False
    try:
        assert details['stream_address'] == '127.0.0.1', 'storage test exposed the stream to the network'
        if windows:
            active = list(snapshots.glob('vl.*'))
            assert len(active) == 1 and active[0].stat().st_size > 0, 'snapshot not isolated'
        guest('mountpoint -q /var/lib/gamer && test ! -e /tmp/volatile-test && touch /tmp/volatile-test')
        if cycle == 0:
            guest(f'''set -eu
cd /var/lib/gamer
mkdir -p {package} {cache}/vfs {cache}/vfsMeta
printf 'trial package' > {package}/fixture
touch {package}/.complete
printf 'pending save' > {cache}/vfs/save
printf '%s' '{{"Dirty":true}}' > {cache}/vfsMeta/save
sync''')
            # A newly formatted ext4 volume can still allocate metadata during the first write test.
            deadline = time.monotonic() + 30
            previous = allocated(data)
            while time.monotonic() < deadline:
                time.sleep(3)
                current = allocated(data)
                if abs(current - previous) < 2**20:
                    break
                previous = current
            else:
                sys.exit('Initial disk allocation did not settle before the sample')
        else:
            guest(f'''set -eu
cd /var/lib/gamer
test -f {package}/.complete
echo '{package_hash}  {package}/fixture' | sha256sum -c --status
grep -qx 'pending save' {cache}/vfs/save
grep -Fxq '{{"Dirty":true}}' {cache}/vfsMeta/save''')
            if windows and enrollment_file(state).read_bytes() != identity:
                sys.exit('Storage trial identity changed across boots.')
            print('Verified package and pending save after boot', cycle + 1, flush=True)
            if cycle == 2:
                # Remove only the verified synthetic pending write. Unknown session data must prevent cleanup.
                guest(f'''set -eu
cd /var/lib/gamer
rm {cache}/vfs/save {cache}/vfsMeta/save
rmdir {cache}/vfs {cache}/vfsMeta {cache} sessions/storage-test
test -z "$(ls -A sessions)"''')
        if shutil.disk_usage(state).free < MIN_FREE + 128 * 2**20:
            sys.exit('Not enough space above the 32 GiB reserve for the test write.')
        before = allocated(data)
        guest('dd if=/dev/urandom of=/var/lib/gamer/remove-test bs=1M count=128 conv=fsync status=none')
        written = allocated(data)
        free_written = shutil.disk_usage(state).free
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
    after = allocated(data)
    print('cycle', cycle, 'allocated before, written, after:', before, written, after, flush=True)
    if not crashed:
        gain = shutil.disk_usage(state).free - free_written
        print('Host free bytes gained after the write:', gain, flush=True)
        if written - after <= 96 * 2**20 or gain <= 0:
            sys.exit('Reclamation not verified. Check disk allocation and actual host free space.')

if windows:
    worker.terminate()
    worker.wait(timeout=15)
    stop_mock()
finish_trial(state, state.name if windows else None)
print('Clean shutdown and persistence checks passed.')
