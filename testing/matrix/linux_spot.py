"""Preview or run the Linux P01 prerequisite check. Never called by the ordinary matrix profiles."""

import argparse
import base64
import gzip
import hashlib
import io
import json
import tarfile
import lzma
import math
import os
import re
import shlex
import signal
import subprocess
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import run

BUDGET_CENTS = 199
RESERVE_CENTS = 75
# Round the Iowa T4, N1, 20 GB disk and IPv4 rates up to $0.2625/hour. Recheck before launch.
HOURLY_CENTS = 26.25
TRANSFER_CENTS_PER_GIB = 30


def estimate_cents(seconds, sent_bytes):
    """Round elapsed seconds and outbound sent_bytes up separately, allowing 16 MiB for shutdown traffic."""
    return (math.ceil(max(60, seconds) * HOURLY_CENTS / 3600)
            + math.ceil((sent_bytes + 16 * 2**20) * TRANSFER_CENTS_PER_GIB / 2**30))


def record(ledger, entry):
    """Persist one entry in the locked ledger before continuing."""
    ledger.write(entry + '\n')
    ledger.flush()
    os.fsync(ledger.fileno())


# IMPLEMENTED: prepare_startup
def prepare_startup(template, directory):
    """Render the startup template with the driver adapter and local probe builds in directory."""
    repository = Path(__file__).resolve().parents[2]
    files = [('ADAPTER', repository / 'hosts/linux/nvidia.py')]
    if not options.cage or options.endpoint:
        tests = repository / 'testing/image'
        executable = directory / 'vulkan-pixels'
        subprocess.run(['x86_64-linux-gnu-gcc', '-Os', '-s', '-Wall', '-Wextra', '-Werror', '-idirafter', '/usr/include',
                        str(tests / 'vulkan_pixels.c'), '-ldl', '-o', str(executable)], check=True)
        files.extend([('TEXEL', tests / 'texel_views.py'), ('PIXELS', executable)])

    for identifier, path in files:
        data = path.read_bytes()
        encoded = base64.b64encode(gzip.compress(data, mtime=0)).decode('ascii')
        template = template.replace(identifier + '_DATA', encoded).replace(identifier + '_SHA256', hashlib.sha256(data).hexdigest())

    # Validate the generated shell before charging the shared reservation.
    if len(template.encode()) > 256 * 1024:
        raise ValueError('Linux probe exceeds the startup metadata limit')
    script = directory / 'startup.sh'
    script.write_text(template)
    subprocess.run(['bash', '-n', script], check=True)
    return script


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--project', required=True)
parser.add_argument('--zone', choices=['us-central1-' + suffix for suffix in 'abcf'], default='us-central1-a')
parser.add_argument('--cage', type=Path, metavar='BINARY', help='Test the pinned amd64 Cage build on shared image 27 instead of device-only checks.')
parser.add_argument('--client', type=Path, metavar='PROBE', help='Pair the stock amd64 reference client and verify two isolated sessions.')
parser.add_argument('--endpoint', type=Path, metavar='BUILDS', help='Run the reviewed amd64 agent and signed integration test against two isolated systemd boots.')
mode = parser.add_mutually_exclusive_group()
mode.add_argument('--budget', action='store_true', help='Show the local ledger without provisioning or contacting Google Cloud.')
mode.add_argument('--prepare', action='store_true', help='Build and validate the startup payload without using Google Cloud.')
mode.add_argument('--execute', action='store_true', help='Create one billable Spot VM after reserving the full run cost.')
parser.add_argument('--remaining-cents', type=int, help='Unreserved shared testing budget after checking all agents and other costs.')
options = parser.parse_args()
if not re.fullmatch('[a-z][a-z0-9-]{4,28}[a-z0-9]', options.project):
    parser.error('Specify the authorized project ID.')

# Transfer only reviewed test builds. Never send a user fixture or an agent state directory.
if options.endpoint and not options.client:
    parser.error('--endpoint requires --client PROBE and --cage BINARY')
parts = []
if options.client:
    if not options.cage:
        parser.error('--client requires --cage BINARY')
    client = options.client.read_bytes()
    client_digest = hashlib.sha256(client).hexdigest()
    if client_digest != '44173458c22074eba0ec69587ad20c157eaa1a2fb21a550e6232a2381080818c':
        parser.error('Expected the reviewed amd64 punktfunk-probe 0.49.0 build.')
    if options.endpoint:
        bundle = io.BytesIO()
        with tarfile.open(fileobj=bundle, mode='w') as archive:
            for filename, expected in [('agent', 'af05ac4273357fe1b982576895d77c89bd0adf18a82efe9ad608397853b2f61b'),
                                       ('integration', '840c91e7e3e005a0222508c95dbd6d09e103c6dd2c4921b9e4a31725d57ae685'),
                                       ('punktfunk-probe', client_digest)]:
                payload = client if filename == 'punktfunk-probe' else (options.endpoint / filename).read_bytes()
                if hashlib.sha256(payload).hexdigest() != expected:
                    parser.error('Unreviewed Linux endpoint build: ' + filename)
                info = tarfile.TarInfo(filename)
                info.size = len(payload)
                info.mode = 0o755
                archive.addfile(info, io.BytesIO(payload))
        client = bundle.getvalue()
        client_digest = hashlib.sha256(client).hexdigest()
    encoded = base64.b64encode(lzma.compress(client))
    # One metadata value is limited to 256 KiB. Replace it only when the VM requests the next part.
    size = 240 * 1024
    parts = [encoded[start:start + size] for start in range(0, len(encoded), size)]

# Image 21 uses the same amd64 root filesystem as the Windows VM, not its kernel or launcher.
image = run.TARGETS['windows-x86_64']['image']
root, = (entry for entry in image['files'] if entry['name'] == 'rootfs.qcow2')
part, = root['parts']
if (image['version'] != 'gamer-image-21' or not re.fullmatch('[0-9a-f]{64}', part['sha256']) or
        part['url'] != 'https://github.com/nyc-design/Gamer-Arcade/releases/download/gamer-image-21/gamer-amd64-rootfs.qcow2.part00'):
    parser.error('Review the Linux probe before changing the candidate.')
startup = Path(__file__).with_name('linux-spot.sh').read_text()
startup = startup.replace('TRIAL_MODE', 'cage' if options.cage else 'pixels')
if options.cage:
    # Use the published Windows root unchanged. The trial mounts Cage only for the Linux session.
    part = {'url': 'https://github.com/nyc-design/Gamer-Arcade/releases/download/gamer-image-27/gamer-amd64-rootfs.qcow2.part00',
            'sha256': '4c130d708587e37f4f6153d90556cd99f35fdca0998449d35b91cb2a685cbf0d'}
    desktop = Path(__file__).with_name('linux-cage.sh').read_text()
    if options.endpoint:
        repository = Path(__file__).resolve().parents[2]
        endpoint = Path(__file__).with_name('linux-endpoint.sh').read_text()
        for filename in ('hosts/linux/endpoint.py', 'hosts/linux/gamer-linux@.service',
                         'procedures/dist/boot.py', 'procedures/dist/shutdown.py'):
            data = (repository / filename).read_bytes()
            endpoint = endpoint.replace('@' + Path(filename).name + '@', base64.b64encode(gzip.compress(data, mtime=0)).decode('ascii'))
        desktop = desktop.replace('# ENDPOINT_TRIAL', endpoint)
        desktop = desktop.replace('desktop/usr/bin/punktfunk-probe', 'endpoint.tar')
    desktop = desktop.replace('CLIENT_PARTS', str(len(parts)))
    if parts:
        for label, filename in [('CLIENT', 'linux-client.sh'), ('GAME', 'linux-game.py')]:
            data = Path(__file__).with_name(filename).read_bytes()
            desktop = desktop.replace(label + '_DATA', base64.b64encode(data).decode('ascii'))
            desktop = desktop.replace(label + '_SHA256', hashlib.sha256(data).hexdigest())
        desktop = desktop.replace('PROBE_SHA256', client_digest)
    # Cage 0.3.1 advertises xdg_wm_base v5. Aquamarine binds v6, available in Cage PR 539.
    try:
        cage = options.cage.read_bytes()
    except OSError as error:
        parser.error(f'Cannot read the trial Cage binary: {error.strerror}')
    digest = hashlib.sha256(cage).hexdigest()
    if digest != 'b4047333e5a0bd81a08f2902ffaa1726077fe3c52fba2774e4183ba5e4c745dc':
        parser.error('Expected the reviewed amd64 Cage build at bb90d095.')
    archive = base64.b64encode(gzip.compress(cage, mtime=0)).decode('ascii')
    desktop = desktop.replace('CAGE_DATA', archive).replace('CAGE_SHA256', digest)
    session = (Path(__file__).resolve().parents[2] / 'hosts/linux/cage-session.sh').read_bytes()
    desktop = desktop.replace('SESSION_DATA', base64.b64encode(session).decode('ascii'))
    desktop = desktop.replace('SESSION_SHA256', hashlib.sha256(session).hexdigest())
    startup = startup.replace('gamer-image-21', 'gamer-image-27').replace('# DESKTOP_TRIAL', desktop)
startup = startup.replace('IMAGE_URL', part['url']).replace('IMAGE_SHA256', part['sha256'])
name = 'arcade-p01-' + uuid.uuid4().hex[:16]
compute = ['gcloud', 'compute', '--quiet', '--project=' + options.project]
zone = '--zone=' + options.zone
create = [*compute, 'instances', 'create', name, zone, '--machine-type=n1-standard-2',
          '--accelerator=type=nvidia-tesla-t4,count=1', '--provisioning-model=SPOT', '--maintenance-policy=TERMINATE',
          '--max-run-duration=2h', '--instance-termination-action=DELETE', '--no-restart-on-failure',
          '--boot-disk-auto-delete', '--boot-disk-size=20GB', '--boot-disk-type=pd-standard',
          '--image-project=ubuntu-os-cloud', '--image-family=ubuntu-2404-lts-amd64',
          '--no-service-account', '--no-scopes', '--metadata=block-project-ssh-keys=TRUE', '--labels=purpose=gamer-p01']
if not options.budget:
    print(shlex.join(create), '--metadata-from-file=startup-script=<rendered linux-spot.sh>', flush=True)
    print(f'Reserve {RESERVE_CENTS} US cents for up to two hours. Recheck Spot, disk, IP and transfer rates before execution.', flush=True)
if options.prepare:
    with tempfile.TemporaryDirectory() as temporary:
        prepared = prepare_startup(startup, Path(temporary))
        print(f'Validated {prepared.stat().st_size} bytes of startup metadata. No VM requested.')
if not options.execute and not options.budget:
    raise SystemExit(0)
if options.execute and (options.remaining_cents is None or not RESERVE_CENTS <= options.remaining_cents <= BUDGET_CENTS):
    parser.error(f'Confirm at least {RESERVE_CENTS} unreserved cents within the shared sub-$2 limit.')

# A missing settlement keeps the full reservation, including legacy and interrupted runs.
import fcntl  # The paid coordinator runs in the Linux workspace, not on the desktop hosts.

directory = run.BUILD / 'matrix-results' / 'linux-spot'
reservations = directory / 'reservations'
if options.budget and not reservations.exists():
    parser.error('No local ledger. Check shared campaign history before assuming any funds are available.')
if options.execute:
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
with reservations.open('r' if options.budget else 'a+') as ledger, tempfile.TemporaryDirectory() as temporary:
    try:
        fcntl.flock(ledger, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        parser.error('Another coordinator holds the ledger through cleanup.')
    ledger.seek(0)
    pending = set()
    settled = {}
    for number, line in enumerate(ledger, 1):
        match line.split():
            case [stamp, _, _, instance, amount] if (
                    stamp.isdecimal() and amount == str(RESERVE_CENTS) and instance not in pending and instance not in settled):
                pending.add(instance)
            case ['settled', instance, seconds, sent, cost] if (
                    instance in pending and seconds.isdecimal() and sent.isdecimal() and cost.isdecimal()
                    and int(seconds) > 0 and int(sent) > 0 and int(cost) == estimate_cents(int(seconds), int(sent))):
                pending.remove(instance)
                settled[instance] = int(cost)
            case _:
                parser.error(f'Invalid ledger entry {number}. Reconcile the ledger before launching.')
        if not line.endswith('\n'):
            parser.error('Incomplete ledger entry. Check the last reservation before launching.')
    estimated = sum(settled.values())
    held = len(pending) * RESERVE_CENTS
    available = max(0, BUDGET_CENTS - estimated - held)
    print(f'Local budget (US cents): {estimated} estimated, {held} reserved, {available} available.')
    if options.budget:
        raise SystemExit(0)
    if pending:
        parser.error('Unresolved reservation. Reconcile creation, teardown and cost before another launch.')
    if min(available, options.remaining_cents) < RESERVE_CENTS:
        parser.error('Insufficient balance for the full reservation. Do not reset the ledger.')
    script = prepare_startup(startup, Path(temporary))
    record(ledger, f'{int(time.time())} {options.project} {options.zone} {name} {RESERVE_CENTS}')
    evidence = directory / (name + '.log')
    started = time.monotonic()
    sent_bytes = None
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        subprocess.run([*create, '--metadata-from-file=startup-script=' + str(script)], check=True, timeout=240, stdout=subprocess.DEVNULL)
        # Retain only test markers. Boot messages can precede a marker on the same serial line.
        sent_parts = 0
        while time.monotonic() - started < 1200:
            time.sleep(2 if 0 < sent_parts < len(parts) else 15)
            serial = subprocess.run([*compute, 'instances', 'get-serial-port-output', name, zone],
                                    check=True, capture_output=True, timeout=45)
            rows = re.findall(r'GAMER_P01 (?:kernel=|hardware=|native |gamer |sent_bytes=|finished=)[^\r\n]*', serial.stdout.decode(errors='replace'))
            if rows:
                evidence.write_text('\n'.join(rows) + '\n')
            if sent_parts < len(parts) and f'GAMER_P01 gamer request={sent_parts}' in rows:
                chunk = Path(temporary) / 'chunk'
                chunk.write_bytes(str(sent_parts).encode() + b':' + parts[sent_parts])
                subprocess.run([*compute, 'instances', 'add-metadata', name, zone,
                                '--metadata-from-file=gamer-probe=' + str(chunk)], check=True, timeout=60, capture_output=True)
                sent_parts += 1
            if any(row.startswith('GAMER_P01 finished=') for row in rows):
                # A missing or ambiguous transfer counter leaves the full amount reserved.
                counters = [row.removeprefix('GAMER_P01 sent_bytes=') for row in rows if row.startswith('GAMER_P01 sent_bytes=')]
                if len(counters) == 1 and counters[0].isdecimal() and int(counters[0]) > 0:
                    sent_bytes = int(counters[0])
                print(*rows, sep='\n')
                if 'GAMER_P01 finished=0 stage=complete' not in rows:
                    raise SystemExit('Linux setup or probe failed. Do not score this run.')
                if not options.cage and not all(any(row.startswith(f'GAMER_P01 {lane} {tool}') for row in rows)
                           for lane in ('native', 'gamer') for tool in ('vulkaninfo', 'eglinfo', 'vainfo', 'texel', 'pixels')):
                    raise SystemExit('Incomplete Linux probe evidence. Do not score this run.')
                break
        else:
            raise SystemExit('Linux probe exceeded the 20-minute deadline.')
    finally:
        # A preempted instance may already be gone. Verify both inventories rather than trusting the delete response.
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        try:
            subprocess.run([*compute, 'instances', 'delete', name, zone, '--delete-disks=all'], timeout=180, capture_output=True)
        except subprocess.TimeoutExpired:
            print('Deletion timed out. Checking the instance and disk directly.')
        for resource in ('instances', 'disks'):
            listing = subprocess.check_output([*compute, resource, 'list', '--filter=name=' + name, '--format=json(name)'], timeout=45)
            if json.loads(listing) != []:
                raise SystemExit(f'Check {resource} for {name} immediately. Cleanup is incomplete.')
        elapsed = max(1, math.ceil(time.monotonic() - started))
        print(f'No VM or disk remains for {name}. Host total rounded up: {elapsed} s.')
        if sent_bytes is None:
            print('No verified transfer counter. The full reservation remains pending.')
        else:
            cost = estimate_cents(elapsed, sent_bytes)
            record(ledger, f'settled {name} {elapsed} {sent_bytes} {cost}')
            print(f'Estimated {cost} US cents for this run; {max(0, available - cost)} cents available locally.')

# A pixel check cannot substitute for a desktop or a hardware stream.
if options.cage:
    required = ('isolation=pass', 'native-sharing=pass', 'cage=pass', 'hyprland=pass',
                'pipewire=pass', 'desktop=pass', 'desktop exit=0')
    if options.endpoint:
        required = ('agent=pass', 'opengl=pass', 'vulkan=pass', 'client=pass', 'input=pass', 'audio=pass',
                    'decode=pass', 'desktop exit=0') * 2
        required += ('save=pass', 'restore=pass', 'teardown=pass')
    elif options.client:
        required += ('client=pass', 'input=pass', 'audio=pass', 'decode=pass')
        # Both desktops must pass independently. One successful phase cannot supply both sets of markers.
        required = required * 2 + ('save=pass', 'restore=pass', 'teardown=pass')
    else:
        required += ('workload=pass', 'spike=pass')
    missing = [marker for marker in dict.fromkeys(required)
               if rows.count(f'GAMER_P01 gamer {marker}') != required.count(marker)]
    if missing:
        print('Desktop blocked. Unexpected marker counts:', ', '.join(missing))
    raise SystemExit(int(bool(missing)))

candidate = run.CANDIDATE
blocked = False
for lane in ('native', 'gamer'):
    for api, proof in [('vulkan', r'vulkan-pixels=pass vendor=0x10de type=2 device=(?:NVIDIA )?Tesla T4'),
                       ('opengl', r'texel-views=pass renderer=(?:NVIDIA )?Tesla T4(?:/.*)?')]:
        probe = 'pixels' if api == 'vulkan' else 'texel'
        detected = (f'GAMER_P01 {lane} {probe} exit=0' in rows and
                    any(re.fullmatch(f'GAMER_P01 {lane} {proof}', row) for row in rows))
        blocked |= not detected
        run.report(dict(candidate=candidate, date_utc=datetime.now(timezone.utc).date().isoformat(),
                        pair_id=f'{candidate}-linux-spot-{api}', host_id=name, host_os='Linux', host_arch='x86_64',
                        workload_id='P01', fixture_id='control', mode='local', lane=lane, requested_api=api,
                        renderer='Tesla T4' if detected else '', sample=1, seconds=0, evidence_id=name,
                        status='UNMATCHED' if detected else 'BLOCKED', gap_id='' if detected else 'B3',
                        notes='T4 offscreen pixel readback only' if detected else 'T4 pixel readback not verified'),
                   evidence.with_suffix('.csv'))
raise SystemExit(int(blocked))
