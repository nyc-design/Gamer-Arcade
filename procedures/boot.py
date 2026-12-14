# /// script
# requires-python = ">=3.12"
# ///
"""boot: starts the Gamer environment on this machine, if it is not running, and writes
environment.json, which tells the Arcade Agent how to reach it.

On a Mac or a Windows PC the environment is a virtual machine that runs the Gamer image. On a
Linux machine that runs the image itself, boot only checks that the environment is ready.

Parameters: `runtime_dir` (the VM runtime; its `bin` holds QEMU) and `image_dir` (vmlinuz,
initramfs.img, rootfs.qcow2). Optional: `maximum_memory_mb` (default 6144), `data_disk_gb`
(default 64), `show_window`.
"""

import base64
import platform
import shutil
import socket

from gamer_lib import *

values = parameters()
state = Path(os.environ["GAMER_STATE_DIR"])
descriptor_file = state / "environment.json"
host_os = platform.system()  # "Darwin", "Windows" or "Linux"


def write_descriptor(descriptor: dict) -> None:
    temporary = descriptor_file.with_suffix(".tmp")
    temporary.write_text(json.dumps(descriptor, indent=1))
    temporary.replace(descriptor_file)


if host_os == "Linux":
    # The machine is itself the environment. It is ready when the gamer user's Punktfunk runs.
    if run("systemctl", "--user", "is-active", "--quiet", "punktfunk-host.service", check=False).returncode != 0:
        fail("Punktfunk is not running on this machine")
    data = Path(values.get("state_dir", "/var/lib/gamer"))
    if not os.access(data, os.W_OK):
        fail(f"{data} is not writable by this user")
    write_descriptor({"boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(), "transport": "local", "systemd": "user", "state_dir": str(data)})
    mark("result", status="ready")
    sys.exit(0)

vm = state / "vm"
vm.mkdir(parents=True, exist_ok=True)
key = vm / "key"
null_device = "NUL" if host_os == "Windows" else "/dev/null"


def guest(descriptor: dict, command: str, timeout: float = 15) -> subprocess.CompletedProcess:
    """Runs `command` in the virtual machine that `descriptor` names. The host key is pinned once the descriptor has one."""
    host_key = ["-o", f"UserKnownHostsFile={vm / 'known_hosts'}", "-o", "StrictHostKeyChecking=yes"] if descriptor.get("host_key") else ["-o", f"UserKnownHostsFile={null_device}", "-o", "StrictHostKeyChecking=no"]
    return run(
        "ssh", "-p", descriptor["port"], "-i", key, *host_key, "-o", "ConnectTimeout=5", "-o", "BatchMode=yes", "-o", "LogLevel=ERROR",
        f"{descriptor['user']}@{descriptor['host']}", command, check=False, timeout=timeout,
    )


def powershell(command: str) -> str:
    return run("powershell", "-NoProfile", "-NonInteractive", "-Command", command).stdout.strip()


def host_facts() -> dict:
    """Returns what the launcher derives from this machine: {"problems": [...], "memory_mb": available for the guest, "cpus": physical cores}."""
    problems = []
    if host_os == "Windows":
        facts = json.loads(powershell(
            "$s = Get-CimInstance Win32_ComputerSystem; @{hypervisor = [bool]$s.HypervisorPresent; "
            "cores = [int](Get-CimInstance Win32_Processor | Measure-Object NumberOfCores -Sum).Sum; "
            "available = [int](Get-Counter '\\Memory\\Available MBytes').CounterSamples[0].CookedValue; "
            "session = (Get-Process -Id $PID).SessionId} | ConvertTo-Json"
        ))
        if not facts["hypervisor"]:
            problems.append('The Windows hypervisor is not running. Enable the Windows feature "Windows Hypervisor Platform" and CPU virtualization (AMD SVM or Intel VT-x) in the BIOS, then restart.')
        if facts["session"] == 0:
            problems.append("The agent is not running in a signed-in desktop session, so the virtual machine cannot reach the GPU.")
        # Windows commits all guest memory at start. About 0.5 GB goes to QEMU beyond the guest's
        # memory and 1 GB is left to Windows (measured on a 16 GB handheld).
        return {"problems": problems, "memory_mb": facts["available"] - 1536, "cpus": facts["cores"]}
    total_mb = int(run("sysctl", "-n", "hw.memsize").stdout) // 2**20
    performance_cores = run("sysctl", "-n", "hw.perflevel0.physicalcpu", check=False).stdout.strip() or run("sysctl", "-n", "hw.physicalcpu").stdout.strip()
    if platform.machine() != "arm64":
        problems.append("Only Apple silicon Macs can run the Gamer environment.")
    # macOS gives guest memory on demand, so the guest may take up to half of the machine.
    return {"problems": problems, "memory_mb": total_mb // 2, "cpus": int(performance_cores)}


def stream_address() -> str | None:
    """Returns the IPv4 address of the adapter that carries the default route. No packet is sent."""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("192.0.2.1", 9))
        return probe.getsockname()[0]
    except OSError:
        return None
    finally:
        probe.close()


def free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def process_runs(pid: int) -> bool:
    if host_os == "Windows":
        return str(pid) in run("tasklist", "/FI", f"PID eq {pid}", "/NH", check=False).stdout
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def hide_window(pid: int) -> bool:
    """Hides the top-level window of process `pid` on Windows. Returns whether a window was found."""
    import ctypes
    from ctypes import wintypes

    user32, found = ctypes.windll.user32, []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(window, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(window, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(window):
            user32.ShowWindow(window, 0)
            found.append(window)
        return True

    user32.EnumWindows(visit, 0)
    return bool(found)


# --- already running? ---
if descriptor_file.exists():
    descriptor = json.loads(descriptor_file.read_text())
    answer = guest(descriptor, "cat /proc/sys/kernel/random/boot_id")
    if answer.returncode == 0 and answer.stdout.strip() == descriptor["boot_id"]:
        mark("result", status="ready", already=True)
        sys.exit(0)
    if process_runs(descriptor.get("pid", -1)):
        fail("the virtual machine runs but does not answer; run the shutdown procedure first")
    descriptor_file.unlink()

# --- check the host and derive the guest's size from it ---
mark("progress", stage="checking")
runtime, image = Path(values["runtime_dir"]), Path(values["image_dir"])
for needed in (image / "vmlinuz", image / "initramfs.img", image / "rootfs.qcow2", runtime / "bin"):
    if not needed.exists():
        fail(f"{needed} is missing")
facts = host_facts()
if facts["problems"]:
    fail(" ".join(facts["problems"]))
memory_mb = min(values.get("maximum_memory_mb", 6144), facts["memory_mb"] // 512 * 512)
if memory_mb < 3072:
    fail(f"Too little free memory for the Gamer environment: {max(memory_mb, 0)} MB can be given to it and it needs 3072 MB. Close other programs.")
cpus = min(8, facts["cpus"])  # the guest gains nothing beyond 8 today
address = stream_address()
if address is None:
    fail("This machine has no network connection with a default route.")

free_gb = shutil.disk_usage(state).free / 2**30
if free_gb < 10:
    fail(f"Too little free disk space for the Gamer environment: {free_gb:.0f} GB free where the agent keeps its data, and it needs 10 GB.")

# --- the things that outlive one boot ---
if not key.exists():
    run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "gamer-arcade", "-f", key)
data_disk = state / "data.img"
if not data_disk.exists():
    # A sparse raw file: it takes disk space only as the guest writes. The guest formats it at first boot.
    data_disk.touch()
    if host_os == "Windows":
        run("fsutil", "sparse", "setflag", data_disk)
    # One byte at the end gives the file its size and leaves the rest a hole. Growing the file
    # with truncate() writes zeros on Windows, which fills the disk.
    with data_disk.open("r+b") as file:
        file.seek(values.get("data_disk_gb", 64) * 2**30 - 1)
        file.write(b"\0")

# --- start QEMU ---
mark("progress", stage="starting", memory_mb=memory_mb, cpus=cpus)
ssh_port = free_port()
public_key = base64.b64encode((key.with_suffix(".pub").read_text().strip() + "\n").encode()).decode()
# systemd installs these credentials as authorized keys. The kernel command line carries them on
# every host; a direct kernel boot on the Mac has no firmware for an SMBIOS string.
kernel_arguments = (
    "root=LABEL=gamer-root rw net.ifnames=0 loglevel=4 "
    f"systemd.set_credential_binary=ssh.authorized_keys.root:{public_key} systemd.set_credential_binary=ssh.authorized_keys.gamer:{public_key}"
)
common = [
    "-smp", str(cpus), "-m", f"{memory_mb}M",
    "-kernel", image / "vmlinuz", "-initrd", image / "initramfs.img",
    # snapshot=on discards changes to the system disk at shutdown, so every boot is the published image.
    "-drive", f"if=virtio,file={image / 'rootfs.qcow2'},format=qcow2,snapshot=on",
    "-drive", f"if=none,id=data,file={data_disk},format=raw", "-device", "virtio-blk-pci,drive=data,serial=gamer-data",
    "-netdev", f"user,id=net0,hostfwd=tcp:127.0.0.1:{ssh_port}-:22,hostfwd=udp:{address}:9777-:9777",
    "-no-reboot", "-monitor", "none", "-serial", f"file:{vm / 'serial.log'}",
]
environment = dict(os.environ)
if host_os == "Darwin":
    program = runtime / "bin" / "OmacVM"
    environment.update(OMACVM_VULKAN_DRIVER="kosmickrisp", OMACVM_LOGS=str(vm))
    if not values.get("show_window"):
        environment["OMACVM_COCOA_HIDDEN"] = "1"  # the window still provides the GL context
    command = [
        program, "-name", "Gamer", "-machine", "virt,gic-version=3", "-accel", "hvf", "-cpu", "host,pmu=off", "-nodefaults",
        "-append", kernel_arguments + " console=ttyAMA0",
        "-device", "virtio-gpu-gl-pci,xres=1920,yres=1080,romfile=,blob=true,venus=true,hostmem=4096M", "-display", "cocoa,gl=on",
        "-device", "virtio-keyboard-pci,romfile=", "-device", "virtio-tablet-pci,romfile=", "-device", "virtio-net-pci,netdev=net0,romfile=",
        *common,
    ]
else:
    program = runtime / "bin" / "qemu-system-x86_64.exe"
    # Advertise video encode to the guest, and hide Vulkan memory types the host cannot import.
    environment.update(WINQ_VAAPI="1", GAMER_VKR_HIDE_UNIMPORTABLE="1", VIRGL_LOG_LEVEL="info", VIRGL_LOG_FILE=str(vm / "virgl.log"), GAMER_VKR_LOG_FILE=str(vm / "vkr.log"))
    environment["PATH"] = f"{runtime / 'bin'};{environment['PATH']}"
    command = [
        program, "-machine", "q35,accel=whpx", "-cpu", "host",
        "-append", kernel_arguments + " console=ttyS0",
        "-device", "virtio-vga-gl,blob=on,hostmem=4G,venus=on", "-display", "sdl,gl=on",
        "-usb", "-device", "usb-tablet", "-device", "virtio-net-pci,netdev=net0",
        *common,
    ]

# QEMU must outlive this script and the agent, so it gets a session (or process group) of its own.
detached = {"creationflags": 0x00000008 | 0x00000200 | 0x01000000} if host_os == "Windows" else {"start_new_session": True}
with (vm / "qemu.log").open("wb") as log:
    qemu = subprocess.Popen([str(part) for part in command], cwd=runtime / "bin", env=environment, stdin=subprocess.DEVNULL, stdout=log, stderr=log, **detached)

descriptor = {"pid": qemu.pid, "transport": "ssh", "systemd": "user", "host": "127.0.0.1", "port": ssh_port, "user": "gamer", "identity_file": str(key), "state_dir": "/var/lib/gamer", "stream_address": address}
window_hidden = host_os != "Windows" or bool(values.get("show_window"))
deadline = time.monotonic() + values.get("boot_timeout_seconds", 240)
boot_id = None
while time.monotonic() < deadline and qemu.poll() is None:
    if not window_hidden:
        # This runtime's QEMU has no working windowless display, so its window is hidden when it appears.
        window_hidden = hide_window(qemu.pid)
    answer = guest(descriptor, "systemctl --user is-active --quiet punktfunk-host.service && test -w /var/lib/gamer && cat /proc/sys/kernel/random/boot_id /etc/ssh/ssh_host_ed25519_key.pub")
    if answer.returncode == 0:
        boot_id, key_type, key_data = answer.stdout.split()[:3]
        break
    time.sleep(0.5 if not window_hidden else 2)

if boot_id is None:
    tail = (vm / "qemu.log").read_text(errors="replace")[-600:]
    if qemu.poll() is None:
        qemu.kill()
        fail("the Gamer environment did not become ready in time", detail=tail)
    fail("QEMU exited while starting", exit_code=qemu.returncode, detail=tail)

# The first connection came through a port only this machine can reach, so the key the guest
# reported there is taken as its host key, and every later connection is checked against it.
(vm / "known_hosts").write_text(f"[127.0.0.1]:{ssh_port} {key_type} {key_data}\n")
descriptor.update(boot_id=boot_id, host_key=f"{key_type} {key_data}", image_version=guest(descriptor, "cat /etc/gamer-image-version").stdout.strip())
write_descriptor(descriptor)
mark("result", status="ready", memory_mb=memory_mb, cpus=cpus, stream_address=address)
