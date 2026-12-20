"""Administrator-owned service for one Linux arcade. No command arguments come from the session."""

import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import stat
import subprocess
import sys
import time
import uuid
from contextlib import ExitStack


def trusted(path: Path) -> Path:
    """Check that path and its parents cannot be replaced by the agent or guest."""
    for entry in (path, *path.parents):
        info = entry.lstat()
        if info.st_uid or info.st_mode & 0o022 or stat.S_ISLNK(info.st_mode):
            raise ValueError(f'Untrusted installation path: {entry}')
    return path


def run(*args):
    """Run the fixed host command and arguments in args, failing on any nonzero result."""
    subprocess.run(args, check=True, timeout=30)


def stop_child(child):
    """Stop child before detaching the image. The service cgroup also covers interrupted cleanup."""
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=15)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(timeout=5)


# IMPLEMENTED: serve_endpoint
def serve_endpoint(uid: int) -> None:
    """Run one isolated environment for the configured non-root host account identified by uid."""
    # Require the fixed service's administrator-owned configuration and a registered client public key for uid. Reject user-writable inputs before mounting anything.
    if uid <= 0 or os.getuid() != 0 or not re.fullmatch('[0-9a-f]{32}', os.environ['INVOCATION_ID']):
        raise ValueError('Start the configured system service for a non-root UID')
    instance = os.environ['INVOCATION_ID']
    config = trusted(Path(f'/etc/gamer-linux/{uid}'))
    runtime = trusted(Path(f'/run/gamer-linux-{uid}'))
    installation = trusted(Path(f'/var/lib/gamer-linux/{uid}'))
    settings = json.loads(trusted(config / 'host.json').read_text())
    client = trusted(config / 'client.pub').read_text().strip()
    if not re.fullmatch(r'ssh-ed25519 [A-Za-z0-9+/=]+( [^\n]*)?', client):
        raise ValueError('Register one Ed25519 public key')
    base = int(settings['uid_base'])
    if not 65536 <= base < 2**32 - 65536 or base % 65536:
        raise ValueError('Reserve an aligned 65536-ID range for this instance')
    link = ipaddress.IPv4Network(settings['management_subnet'])
    if link.prefixlen != 30 or not link.is_link_local or ipaddress.IPv4Address('169.254.169.254') in link:
        raise ValueError('Reserve an unused link-local /30 outside the metadata address range')
    host, guest = link.hosts()
    interface = f'ga{uid}'
    if Path('/sys/class/net', interface).exists():
        raise ValueError('The management interface is already in use')
    image = trusted(installation / 'rootfs.qcow2')
    desktop = trusted(installation / 'desktop')
    devices = [Path(name) for name in settings['devices']]
    if sum(node.name.startswith('renderD') for node in devices) != 1:
        raise ValueError('Select exactly one render node')
    for node in devices:
        if not re.fullmatch(r'/dev/(dri/renderD\d+|nvidia(\d+|ctl|-modeset|-uvm)|fuse)', str(node)) or not stat.S_ISCHR(node.lstat().st_mode):
            raise ValueError(f'Invalid delegated device: {node}')

    # Verify the shared release and mount the root read-only. Prepare private writable runtime and home directories, a fresh host key and only the authorized persistent state.
    with image.open('rb') as source:
        if hashlib.file_digest(source, 'sha256').hexdigest() != settings['sha256']:
            raise ValueError('Shared image digest mismatch')
    work = runtime / 'private'
    work.mkdir(mode=0o700)
    root = work / 'root'
    root.mkdir()
    with ExitStack() as cleanup:
        disk = Path('/dev') / f"nbd{int(settings['nbd'])}"
        size = Path('/sys/block', disk.name, 'size')
        if int(size.read_text()):
            raise ValueError('The assigned NBD device is busy')
        run('qemu-nbd', '--read-only', '--format=qcow2', f'--connect={disk}', image)
        cleanup.callback(run, 'qemu-nbd', '--disconnect', disk)
        for attempt in range(100):
            if int(size.read_text()):
                break
            time.sleep(0.05)
        run('udevadm', 'settle', '--timeout=10')
        run('mount', '-t', 'ext4', '-o', 'ro,noload', disk, root)
        cleanup.callback(run, 'umount', root)
        version = (root / 'etc/gamer-image-version').read_text().strip()
        if version != settings['image_version']:
            raise ValueError('Unexpected image version')
        home = work / 'home'
        home.mkdir(mode=0o700)
        (home / '.config').mkdir()
        # nspawn mounts the private home before it resolves nested bind sources below the image root.
        shutil.copytree(root / 'home/gamer/.config/hypr', work / 'hypr', symlinks=True)
        (home / '.config/punktfunk').symlink_to('/var/lib/gamer/punktfunk')
        for path in (home, home / '.config'):
            os.chown(path, base + 1000, base + 1000)
        state = installation / 'state'
        state.mkdir(mode=0o700, exist_ok=True)
        if not stat.S_ISDIR(state.lstat().st_mode):
            raise ValueError('Expected a dedicated state directory')
        os.chown(state, base + 1000, base + 1000)
        key = work / 'host-key'
        run('ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', key)
        os.chown(key, base, base)
        public = ' '.join(key.with_suffix('.pub').read_text().split()[:2])
        pin = runtime / f'hosts-{instance}'
        pin.write_text(f'{guest} {public}\n')
        cleanup.callback(pin.unlink, missing_ok=True)

        # Start systemd-nspawn with a private user mapping, separate PID, mount and network namespaces, a host-only management link and the selected GPU grants. Refuse missing isolation rather than relaxing it.
        command = ['systemd-nspawn', '--boot', '--read-only', '--keep-unit', '--register=no', '--settings=no',
                   '--link-journal=no', '--resolv-conf=off', '--console=pipe', '--timezone=off',
                   f'--directory={root}', f'--machine=gamer-{uid}', f'--private-users={base}:65536',
                   '--private-users-ownership=map', '--private-network', f'--network-veth-extra={interface}:gamer0',
                   '--tmpfs=/tmp:mode=1777', '--tmpfs=/var:mode=0755', f'--bind={state}:/var/lib/gamer',
                   f'--bind={home}:/home/gamer', f'--bind-ro={work}/hypr:/home/gamer/.config/hypr',
                   f'--bind-ro={desktop}:/run/desktop']
        device_dir = work / 'devices'
        device_dir.mkdir()
        run('mount', '-t', 'tmpfs', '-o', 'mode=0700,nosuid,noexec', 'tmpfs', device_dir)
        cleanup.callback(run, 'umount', device_dir)
        for node in devices:
            private = device_dir / node.name
            os.mknod(private, stat.S_IFCHR | 0o600, node.stat().st_rdev)
            os.chown(private, base + 1000, base + 1000)
            command.append(f'--bind={private}:{node}')

        # Boot the image's systemd, journal and gamer user manager. Start the private Cage and Hyprland desktop with the tested hardware-only settings, not the VM console login.
        linger = work / 'linger'
        linger.mkdir()
        (linger / 'gamer').touch()
        command.append(f'--bind-ro={linger}:/var/lib/systemd/linger')
        command.append(f'--bind-ro={Path(__file__).with_name("cage-session.sh")}:/run/cage-session.sh')
        files = {
            '/etc/machine-id': uuid.uuid4().hex + '\n',
            '/etc/systemd/network/10-gamer.network': f'[Match]\nName=gamer0\n[Network]\nAddress={guest}/30\nLinkLocalAddressing=no\n',
            '/etc/systemd/system/user@1000.service.d/gamer.conf': (
                '[Unit]\nRequires=user-runtime-dir@1000.service\nAfter=user-runtime-dir@1000.service gamer-state.service\n'
                '[Service]\nEnvironment=XDG_RUNTIME_DIR=/run/user/1000\n'),
            '/etc/systemd/user/punktfunk-host.service.d/linux.conf': (
                '[Unit]\nWants=pipewire-pulse.service wireplumber.service\nAfter=pipewire-pulse.service wireplumber.service\n'
                '[Service]\nExecStart=\nExecStart=/usr/bin/bash /run/cage-session.sh --systemd punktfunk-host serve\n'
                'Environment=PATH=/run/desktop/bin:/usr/bin LD_LIBRARY_PATH=/run/desktop/lib\n'
                'EnvironmentFile=-/run/desktop/graphics.env\n'),
        }
        # Restrict management SSH to gamer and the registered public key. Disable guest password and root login, forwarding and the image's VM-only sudo grant.
        files['/etc/sudoers.d/gamer'] = ''
        # A volatile journal has no per-user files. The only login in this private image must read its units.
        groups = (root / 'etc/group').read_text()
        files['/etc/group'] = re.sub(r'^(systemd-journal:[^:]*:\d+:)(.*)$',
                                     lambda match: match[1] + ','.join(filter(None, (match[2], 'gamer'))),
                                     groups, flags=re.MULTILINE)
        files['/etc/ssh/gamer-host-key'] = key.read_text()
        files['/etc/gamer-client.pub'] = 'restrict ' + client + '\n'
        files['/etc/ssh/sshd_config'] = (
            f'ListenAddress {guest}\nHostKey /etc/ssh/gamer-host-key\nAuthorizedKeysFile /etc/gamer-client.pub\n'
            'UsePAM yes\nPermitRootLogin no\nPasswordAuthentication no\nKbdInteractiveAuthentication no\n'
            'SetEnv XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus\n'
            'AuthenticationMethods publickey\nAllowUsers gamer\nDisableForwarding yes\nPermitTTY no\n')
        # The published ext4 disk is read-only, so new configuration files need an existing mount point.
        etc = work / 'etc'
        shutil.copytree(root / 'etc', etc, symlinks=True)
        for target, content in files.items():
            source = etc / Path(target).relative_to('/etc')
            source.parent.mkdir(parents=True, exist_ok=True)
            if not source.parent.resolve().is_relative_to(etc):
                raise ValueError('Configuration path leaves the private directory')
            source.unlink(missing_ok=True)
            source.write_text(content)
        (etc / 'ssh/gamer-host-key').chmod(0o600)
        # A noninteractive SSH login in nspawn need not create a logind session. Keep one user manager across reconnects.
        wants = etc / 'systemd/system/multi-user.target.wants'
        wants.mkdir(exist_ok=True)
        (wants / 'user@1000.service').symlink_to('/usr/lib/systemd/system/user@.service')
        command.append(f'--bind-ro={etc}:/etc:idmap')
        command += ['--', 'systemd.mask=getty@tty1.service', 'systemd.mask=container-getty@.service',
                    'systemd.mask=gamer-pad-broker.service', 'systemd.mask=sshdgenkeys.service',
                    'systemd.mask=tailscaled.service', 'systemd.mask=qemu-guest-agent.service']
        child = subprocess.Popen(command, stdin=subprocess.DEVNULL, env={'PATH': '/usr/sbin:/usr/bin:/sbin:/bin'})
        cleanup.callback(stop_child, child)
        deadline = time.monotonic() + 75
        configured = False
        while child.poll() is None and time.monotonic() < deadline:
            if not configured and Path('/sys/class/net', interface).exists():
                run('ip', 'address', 'add', f'{host}/30', 'dev', interface)
                run('ip', 'link', 'set', interface, 'up')
                configured = True
            if configured:
                try:
                    with socket.create_connection((str(guest), 22), timeout=0.5) as connection:
                        if connection.recv(64).startswith(b'SSH-'):
                            break
                except OSError:
                    pass
            time.sleep(0.25)
        else:
            raise RuntimeError('The isolated SSH listener did not start')

        # Publish only the verified instance identity, image version, host public key and management address in a root-owned runtime directory. Signal service readiness and supervise the child.
        children = Path(f'/proc/{child.pid}/task/{child.pid}/children').read_text().split()
        leaders = [Path('/proc', pid) for pid in children if Path('/proc', pid, 'comm').read_text().strip() == 'systemd']
        leader, = leaders
        for kind in ('user', 'net', 'pid', 'mnt'):
            if (leader / 'ns' / kind).samefile(Path('/proc/self/ns', kind)):
                raise RuntimeError(f'Shared host namespace: {kind}')
        boot_id = (leader / 'root/proc/sys/kernel/random/boot_id').read_text().strip()
        if boot_id == Path('/proc/sys/kernel/random/boot_id').read_text().strip():
            raise RuntimeError('Missing private boot identity')
        endpoint = dict(transport='ssh', user='gamer', host=str(guest), port=22, systemd='user',
                        linux_instance=instance, boot_id=boot_id, image_version=version, host_key=public)
        record = runtime / 'endpoint.json'
        temporary = work / 'endpoint.json'
        temporary.write_text(json.dumps(endpoint))
        temporary.replace(record)
        cleanup.callback(record.unlink, missing_ok=True)
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as notify:
            notify.connect(os.environ['NOTIFY_SOCKET'].replace('@', '\0', 1))
            notify.sendall(b'READY=1')
        # On failure, stop or interruption, withdraw the endpoint, stop the whole service group and release only the resources created for this instance.
        raise SystemExit(child.wait())


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    serve_endpoint(int(sys.argv[1]))
