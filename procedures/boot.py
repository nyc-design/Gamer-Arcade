# /// script
# requires-python = ">=3.12"
# ///
"""boot: starts the Gamer environment on this machine, if it is not running, and writes
environment.json, which tells the Arcade Agent how to reach it.

On a Mac or a Windows PC the environment is a virtual machine that runs the Gamer image. On a
Linux host, boot starts the registered instance of the shared image and verifies its private endpoint.

Parameters: `manifest_url` and `manifest_sha256` name a release manifest (see
docs/release-manifest.md); boot downloads the image and the VM runtime it lists for this machine,
checks every SHA-256, and keeps them in the agent's state folder. `runtime_dir` (the VM runtime;
its `bin` holds QEMU) and `image_dir` (vmlinuz, initramfs.img, rootfs.qcow2) name folders that are
already on the machine and take the place of the manifest's entry. Optional: `maximum_memory_mb` (default: no limit beyond what the machine can give), `data_disk_gb`
(default 64), `show_window`. Set `local_stream_only` to true for a client on the host itself.
Windows defaults to loopback. Only a manifest launch with GAMER_WINDOWS_LAN_STREAM=1 in the
agent's environment can use a preauthorized private LAN forward. Local probes always use loopback.
On Windows only, the operator can set GAMER_WINDOWS_VULKAN_MANIFEST in the agent's launch
context to select the verified Vulkan package for QEMU. This is not a session parameter.
"""

import base64
import hashlib
import inspect
import ipaddress
import platform
import secrets as random_tokens
import urllib.request
import shutil
import socket
import tarfile
import tempfile
import zipfile

from gamer_lib import *
from linux_endpoint import *
from vm_slots import *

values = parameters()
root = state = Path(os.environ["GAMER_STATE_DIR"])
descriptor_file = root / "environment.json"
session_id = os.environ.get("GAMER_SESSION_ID")
host_os = platform.system()  # "Darwin", "Windows" or "Linux"


# IMPLEMENTED: boot_linux
def boot_linux() -> None:
    """Start or reconnect to the isolated Linux environment and publish its verified endpoint."""
    # Refuse root execution and a missing host service. Never check the desktop user's Punktfunk as evidence of an isolated session.
    with linux_lifecycle():
        if not (state / "linux-key").is_file() or linux_control("show", "--property=LoadState", "--value") != "loaded":
            fail("Register the Linux key and install the isolated session service before booting")

        # Serialize boot and shutdown in the agent state directory. Reuse a live instance only when its trusted endpoint and saved boot identity agree.
        sessions, slot, _, saved = select_vm(root, session_id, starting=True)
        if slot != 0:
            fail("The configured Linux endpoint already belongs to another session")
        endpoint = linux_endpoint()
        already = endpoint is not None
        if already and session_id and saved is None:
            fail("Cannot assign an unverified running Linux instance to a new session")
        if already and saved is not None and saved != (dict(endpoint, slot=slot) if session_id else endpoint):
            fail("The active Linux instance does not match the saved descriptor")

        # Ask the host manager to start only the administrator-configured service for this UID. Never pass a command, image path or device list to a privileged launcher.
        if not already:
            linux_control("start")

        # Read the per-start address, SSH host key and instance identity from the protected host runtime directory. Reject stale data or an address outside the private management link.
        endpoint = linux_endpoint()
        if endpoint is None:
            fail("Linux service stopped before it published an endpoint")
        try:
            # Pin the key before the first SSH connection. Verify the isolated boot ID, image version, writable state, user manager and Punktfunk as gamer.
            deadline = time.monotonic() + 35
            while True:
                check = linux_guest(endpoint, "test $(id -u) = 1000 && test ! -w /usr || exit 20; "
                                    "test -w /var/lib/gamer || exit 21; "
                                    "systemctl --user is-active --quiet punktfunk-host.service || exit 22; "
                                    "punktfunk-host ctl pair status >/dev/null 2>&1 || exit 23; "
                                    "cat /proc/sys/kernel/random/boot_id /etc/gamer-image-version")
                if not check.returncode:
                    break
                if time.monotonic() >= deadline:
                    reason = {20: "account or filesystem isolation", 21: "writable state", 22: "user service",
                              23: "Punktfunk control socket", 255: "SSH authentication or connection"}
                    fail("Linux readiness failed: " + reason.get(check.returncode, "guest identity probe"))
                time.sleep(1)
            if check.stdout.splitlines() != [endpoint["boot_id"], endpoint["image_version"]]:
                fail("Linux instance failed the boot ID or image version check")

            # Publish the SSH descriptor atomically with user scope and return the stream address. On failure stop only the newly started instance, retaining recovery state if cleanup fails.
            if linux_endpoint() != endpoint:
                fail("Linux instance changed during startup")
            publish_vm(descriptor_file, sessions, session_id, dict(endpoint, slot=slot) if session_id else endpoint)
        except BaseException:
            if not already:
                stop_linux_instance(endpoint)
            raise
        mark("result", status="ready", already=already, stream_address=endpoint["host"])


if host_os == "Linux":
    boot_linux()
    sys.exit(0)

null_device = "NUL" if host_os == "Windows" else "/dev/null"


def guest(descriptor: dict, command: str, timeout: float = 15) -> subprocess.CompletedProcess:
    """Runs `command` in the virtual machine that `descriptor` names. The host key is pinned once the descriptor has one."""
    host_key = ["-o", f"UserKnownHostsFile=\"{vm / 'known_hosts'}\"", "-o", "StrictHostKeyChecking=yes"] if descriptor.get("host_key") else ["-o", f"UserKnownHostsFile={null_device}", "-o", "StrictHostKeyChecking=no"]
    return run(
        "ssh", "-F", "none", "-S", "none", "-p", descriptor["port"], "-i", key, *host_key,
        "-o", "GlobalKnownHostsFile=none", "-o", "ConnectTimeout=5", "-o", "BatchMode=yes", "-o", "LogLevel=ERROR",
        f"{descriptor['user']}@{descriptor['host']}", command, check=False, timeout=timeout,
    )


def powershell(command: str) -> str:
    return run("powershell", "-NoProfile", "-NonInteractive", "-Command", command).stdout.strip()


def host_facts() -> dict:
    """Returns what the launcher derives from this machine: {"problems": [...], "memory_mb": the largest guest that fits now, "memory_advice": what to do when that is too small (optional), "cpus": physical cores}.

    "memory_mb" is measured now and not reserved, so a second environment gets what the first one is not using.
    """
    problems = []
    if host_os == "Windows":
        facts = json.loads(powershell(
            "$d = Get-CimInstance Win32_LogicalDisk -Filter \"DeviceID='$env:SystemDrive'\"; "
            "$s = Get-CimInstance Win32_ComputerSystem; @{hypervisor = [bool]$s.HypervisorPresent; "
            "cores = [int](Get-CimInstance Win32_Processor | Measure-Object NumberOfCores -Sum).Sum; "
            "available = [int](Get-Counter '\\Memory\\Available MBytes').CounterSamples[0].CookedValue; "
            "commit = [int]((Get-CimInstance Win32_OperatingSystem).FreeVirtualMemory / 1024); "
            "total = [int]($s.TotalPhysicalMemory / 1MB); "
            "page_file_automatic = [bool]$s.AutomaticManagedPagefile; "
            "page_file = [int](Get-CimInstance Win32_PageFileUsage | Measure-Object AllocatedBaseSize -Sum).Sum; "
            "system_disk = [int]($d.Size / 1MB); system_disk_free = [int]($d.FreeSpace / 1MB); "
            "session = (Get-Process -Id $PID).SessionId} | ConvertTo-Json"
        ))
        if not facts["hypervisor"]:
            problems.append('The Windows hypervisor is not running. Enable the Windows feature "Windows Hypervisor Platform" and CPU virtualization (AMD SVM or Intel VT-x) in the BIOS, then restart.')
        if facts["session"] == 0:
            problems.append("The agent is not running in a signed-in desktop session, so the virtual machine cannot reach the GPU.")
        # Windows charges a guest's whole size to its commit limit at start, and supplies physical
        # memory as the guest uses it, so both must fit.
        commit_mb = facts["commit"]
        if facts["page_file_automatic"]:
            # Windows enlarges a page file it manages when a program commits more: up to three
            # times the memory (at least 4 GB), an eighth of the system disk, and the free space.
            page_file_limit = min(max(3 * facts["total"], 4096), facts["system_disk"] // 8)
            commit_mb += max(0, min(page_file_limit - facts["page_file"], facts["system_disk_free"] - 1024))
        memory_advice = ""
        if commit_mb < facts["available"]:
            # Free physical memory does not help then, so a refusal must name the page file.
            memory_advice = f'Windows can commit only {commit_mb} MB more, although {facts["available"]} MB of memory are free. Let Windows manage the page file size, or enlarge the page file.'
        return {"problems": problems, "memory_mb": min(guest_ceiling_mb(facts["total"]), min(facts["available"], commit_mb) - RESERVE_MB), "memory_advice": memory_advice, "cpus": facts["cores"]}
    total_mb = int(run("sysctl", "-n", "hw.memsize").stdout) // 2**20
    performance_cores = run("sysctl", "-n", "hw.perflevel0.physicalcpu", check=False).stdout.strip() or run("sysctl", "-n", "hw.physicalcpu").stdout.strip()
    if platform.machine() != "arm64":
        problems.append("Only Apple silicon Macs can run the Gamer environment.")
    # macOS gives guest memory on demand, so the guest may take up to guest_ceiling_mb, but no
    # more than is available now. kern.memorystatus_level is the percentage that macOS's own
    # memory_pressure tool reports as free.
    available_mb = total_mb * int(run("sysctl", "-n", "kern.memorystatus_level").stdout) // 100
    return {"problems": problems, "memory_mb": min(guest_ceiling_mb(total_mb), available_mb - RESERVE_MB), "cpus": int(performance_cores)}


def guest_ceiling_mb(total_mb: int) -> int:
    """Returns the most memory a guest may have on a machine with total_mb of memory.

    A quarter of the machine, and at least 4 GB, stays with the host: the guest's files in memory
    grow to fill the guest, and its graphics memory is the host's, outside the guest.
    """
    return total_mb - max(total_mb // 4, 4096)


RESERVE_MB = 1536  # left to the host and to QEMU's own use when a guest is sized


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


# IMPLEMENTED: windows_stream_endpoint
def windows_stream_endpoint(slot: int, program: Path | None = None, *, pid: int | None = None) -> tuple[str, int]:
    """Return the Windows forward for slot. Verify program on launch, or the running QEMU identified by pid when program is None."""
    # Keep local probes and default sessions on loopback. Only the host operator can opt a release into direct LAN access.
    if (os.environ.get('GAMER_WINDOWS_LAN_STREAM') != '1' or values.get('local_stream_only')
            or not values.get('manifest_url') or 'runtime_dir' in values or 'image_dir' in values):
        return '127.0.0.1', 9777

    # Check the active private network and the existing firewall permission for this QEMU and slot before opening a socket. Never install a rule or accept an unrestricted exception.
    port = 9777 + slot
    policy = r'''
$ErrorActionPreference = 'Stop'
$program = $env:GAMER_CHECK_PROGRAM
if (!$program) { $program = (Get-Process -Id ([int]$env:GAMER_CHECK_PID)).Path }
if (!$program -or (Split-Path -Leaf $program) -ne 'qemu-system-x86_64.exe') { exit 1 }
$route = @(Find-NetRoute -RemoteIPAddress 192.0.2.1 | Where-Object IPAddress)
if ($route.Count -ne 1) { exit 1 }
$network = @(Get-NetConnectionProfile -InterfaceIndex $route[0].InterfaceIndex)
$profile = Get-NetFirewallProfile -PolicyStore ActiveStore -Name Private
if ($network.Count -ne 1 -or $network[0].NetworkCategory -ne 'Private' -or
    $profile.Enabled -ne 'True' -or $profile.AllowInboundRules -ne 'True') { exit 1 }
$rule = Get-NetFirewallRule -PolicyStore ActiveStore -Name "GamerArcade-UDP-$env:GAMER_CHECK_PORT"
if ($rule.Enabled -ne 'True' -or $rule.Direction -ne 'Inbound' -or $rule.Action -ne 'Allow' -or
    $rule.Profile -ne 'Private' -or $rule.PrimaryStatus -ne 'OK' -or
    $rule.EnforcementStatus -notcontains 'Enforced') { exit 1 }
$ports = $rule | Get-NetFirewallPortFilter
$addresses = $rule | Get-NetFirewallAddressFilter
if (($rule | Get-NetFirewallApplicationFilter).Program -ne $program -or
    $ports.Protocol -ne 'UDP' -or ($ports.LocalPort -join ',') -ne $env:GAMER_CHECK_PORT -or
    ($ports.RemotePort -join ',') -ne 'Any' -or ($addresses.LocalAddress -join ',') -ne $route[0].IPAddress -or
    ($addresses.RemoteAddress -join ',') -notin 'LocalSubnet','LocalSubnet4' -or
    ($rule | Get-NetFirewallServiceFilter).Service -ne 'Any' -or
    (($rule | Get-NetFirewallInterfaceFilter).InterfaceAlias -join ',') -ne 'Any' -or
    ($rule | Get-NetFirewallInterfaceTypeFilter).InterfaceType -ne 'Any') { exit 1 }
$route[0].IPAddress
'''
    # Refuse the LAN request if Windows cannot verify the address and port. Do not silently switch the client to a different endpoint.
    try:
        result = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', policy],
                                env=dict(os.environ, GAMER_CHECK_PROGRAM=str(program.resolve()) if program else '',
                                         GAMER_CHECK_PID=str(pid), GAMER_CHECK_PORT=str(port)),
                                check=True, capture_output=True, text=True, timeout=20)
        address = ipaddress.IPv4Address(result.stdout.strip())
        if not (address.is_unspecified or address.is_loopback or address.is_multicast or address.is_link_local):
            return str(address), port
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    fail(f'Windows could not verify private LAN rule GamerArcade-UDP-{port} for the selected QEMU and adapter. '
         'Unset GAMER_WINDOWS_LAN_STREAM to use this PC or the guest tailnet.')


def reported_address(address: str | None) -> str | None:
    """Return address for the client, withholding Windows loopback unless the caller requested a local stream."""
    if host_os == 'Windows' and address == '127.0.0.1' and values.get('local_stream_only') is not True:
        return None
    return address


def free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def process_runs(pid: int) -> bool:
    if host_os == "Windows":
        return str(pid) in run("tasklist", "/FI", f"PID eq {pid}", "/NH").stdout.split()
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


# These are the manifest and signed x64 library from the same tested AMD 25.8.1 package.
VULKAN_MANIFEST_SHA256 = "696c0f0d6437bb45bc757ad17e0a64fef184b942f228e4d3dd5f8e3312c04f84"
VULKAN_LIBRARY_SHA256 = "bcc242dae8ccc0f0f05dbae57058b2d2a2b887d82cbc8c5ae81ccf068b8e41c1"


# IMPLEMENTED: windows_vulkan_driver
def windows_vulkan_driver(environment: dict) -> Path | None:
    """Return the verified Vulkan DLL for QEMU or None for default discovery. Set loader options only in the child environment."""
    # Leave normal discovery alone unless the host operator explicitly configured a local driver manifest.
    configured = environment.pop("GAMER_WINDOWS_VULKAN_MANIFEST", None)
    if configured is None:
        return None
    manifest = Path(configured)
    if (not manifest.is_absolute() or manifest.drive.startswith("\\\\") or ";" in configured
            or manifest.name.lower() != "amd-vulkan64.json"):
        fail("GAMER_WINDOWS_VULKAN_MANIFEST must name one absolute local amd-vulkan64.json file.")

    # Verify the exact manifest and adjacent library before QEMU can load either one. Version numbers do not distinguish the broken driver.
    library = manifest.with_name("amdvlk64.dll")
    for path, expected in ((manifest, VULKAN_MANIFEST_SHA256), (library, VULKAN_LIBRARY_SHA256)):
        try:
            if not path.is_file() or path.resolve(strict=True) != path:
                fail(f"The local Vulkan file {path.name} is missing or redirected.")
            with path.open("rb") as source:
                if hashlib.file_digest(source, "sha256").hexdigest() != expected:
                    fail(f"The local Vulkan file {path.name} does not match the verified package.")
        except (OSError, RuntimeError):
            fail(f"Cannot verify the local Vulkan file {path.name}.")

    # Restrict the loader to this manifest and disable the implicit layer that would also load the installed driver.
    environment.update(VK_DRIVER_FILES=str(manifest), DISABLE_LAYER_AMD_SWITCHABLE_GRAPHICS_1="1")
    return library


# Run inside the VM, not in QEMU's host context. A clear alone passes even on the affected driver.
WINDOWS_FIRST_DRAW = """
import ctypes as c
import sys
import time

# Punktfunk can be active before driver selection finishes. Wait for Xwayland, never retry a draw.
deadline = time.monotonic() + 20
while not any(path.is_socket() and path.name[1:].isdigit() for path in Path('/tmp/.X11-unix').glob('X[0-9]*')):
    if time.monotonic() >= deadline:
        sys.exit('Xwayland did not become ready')
    time.sleep(0.25)
os.environ.update(display_environment())
egl = c.CDLL('libEGL.so.1')
gl = c.CDLL('libGL.so.1')
egl.eglGetDisplay.restype = egl.eglCreateContext.restype = egl.eglCreatePbufferSurface.restype = c.c_void_p
display = c.c_void_p(egl.eglGetDisplay(None))
if not display or not egl.eglInitialize(display, None, None) or not egl.eglBindAPI(0x30A2):
    sys.exit('EGL initialization failed')

# Match the RGBA pbuffer and OpenGL 4.3 compatibility context used by the query and texel checks.
config, count = c.c_void_p(), c.c_int()
attributes = (c.c_int * 13)(0x3033, 1, 0x3040, 8, 0x3024, 8, 0x3023, 8, 0x3022, 8, 0x3021, 8, 0x3038)
if not egl.eglChooseConfig(display, attributes, c.byref(config), 1, c.byref(count)) or not count.value:
    sys.exit('No RGBA pbuffer')
size = (c.c_int * 5)(0x3057, 5, 0x3056, 5, 0x3038)
profile = (c.c_int * 7)(0x3098, 4, 0x30FB, 3, 0x30FD, 2, 0x3038)
surface = c.c_void_p(egl.eglCreatePbufferSurface(display, config, size))
context = c.c_void_p(egl.eglCreateContext(display, config, None, profile))
if not surface or not context or not egl.eglMakeCurrent(display, surface, surface, context):
    sys.exit('No OpenGL compatibility context')
gl.glGetString.restype = c.c_char_p
renderer = (gl.glGetString(0x1F01) or b'').lower()
if b'zink' not in renderer or b'venus' not in renderer or any(name in renderer for name in (b'llvmpipe', b'softpipe', b'swrast', b'software', b'lavapipe')):
    sys.exit('Hardware Zink over Venus is unavailable')

# Seed the texture directly. A preliminary clear or unrelated copy masks the missing first point.
blue = bytes((0, 0, 255, 255))
white = bytes((255, 255, 255, 255))
texture, framebuffer, query, samples = (c.c_uint() for _ in range(4))
GL_TEXTURE_2D, GL_RGBA8, GL_RGBA, GL_UNSIGNED_BYTE = 0x0DE1, 0x8058, 0x1908, 0x1401
GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_FRAMEBUFFER_COMPLETE = 0x8D40, 0x8CE0, 0x8CD5
GL_POINTS, GL_SAMPLES_PASSED, GL_QUERY_RESULT = 0, 0x8914, 0x8866
gl.glGenTextures(1, c.byref(texture))
gl.glBindTexture(GL_TEXTURE_2D, texture)
gl.glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, 5, 5, 0, GL_RGBA, GL_UNSIGNED_BYTE, blue * 25)
gl.glFinish()
gl.glGenFramebuffers(1, c.byref(framebuffer))
gl.glBindFramebuffer(GL_FRAMEBUFFER, framebuffer)
gl.glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, texture, 0)
if gl.glCheckFramebufferStatus(GL_FRAMEBUFFER) != GL_FRAMEBUFFER_COMPLETE:
    sys.exit('Incomplete first-draw framebuffer')
gl.glViewport(0, 0, 5, 5)
gl.glGenQueries(1, c.byref(query))
gl.glBeginQuery(GL_SAMPLES_PASSED, query)
gl.glBegin(GL_POINTS)
gl.glVertex2i(0, 0)
gl.glEnd()
gl.glEndQuery(GL_SAMPLES_PASSED)
gl.glGetQueryObjectuiv(query, GL_QUERY_RESULT, c.byref(samples))
pixels = (c.c_ubyte * 100)()
gl.glReadPixels(0, 0, 5, 5, GL_RGBA, GL_UNSIGNED_BYTE, pixels)
if gl.glGetError() or samples.value != 1 or bytes(pixels) != blue * 12 + white + blue * 12:
    sys.exit('First point or sample count failed')
print('first-draw-ok')
"""


# IMPLEMENTED: check_windows_graphics
def check_windows_graphics(descriptor: dict, driver: Path | None) -> None:
    """Check the first hardware draw in the new VM named by descriptor. Verify the loaded driver when a local DLL was selected instead of None."""
    # Run the signed point check in a fresh guest process with the desktop environment before publishing readiness.
    display_setup = "import os\nfrom pathlib import Path\n" + inspect.getsource(display_environment)
    payload = base64.b64encode((display_setup + WINDOWS_FIRST_DRAW).encode()).decode()
    result = guest(descriptor, f"echo {payload} | base64 -d | systemd-run --user --quiet --pipe --wait --collect python3 -I -", timeout=30)
    if result.returncode or result.stdout.strip() != "first-draw-ok":
        if "First point or sample count failed" in result.stderr:
            raise RuntimeError("The Windows VM lost the first point or returned an incorrect sample count. Check the driver or configure a verified GAMER_WINDOWS_VULKAN_MANIFEST.")
        raise RuntimeError("The Windows VM could not complete its hardware graphics check. Verify that the guest has Zink over Venus and a working desktop.")

    # When an override was requested, require exactly one matching module in this QEMU process.
    if driver is not None:
        modules = run("powershell", "-NoProfile", "-NonInteractive", "-Command",
                      f"(Get-Process -Id {int(descriptor['pid'])} -ErrorAction Stop).Modules | "
                      "Where-Object ModuleName -eq 'amdvlk64.dll' | ForEach-Object FileName", timeout=10)
        if [Path(name) for name in modules.stdout.splitlines()] != [driver]:
            raise RuntimeError("QEMU did not load exactly the verified Vulkan driver. Check driver discovery before retrying.")


def verify_windows_guest(descriptor: dict, driver: Path | None) -> None:
    """Mark descriptor ready only after the hardware check with the selected driver or default discovery for None."""
    try:
        check_windows_graphics(descriptor, driver)
    except (RuntimeError, OSError, subprocess.SubprocessError) as problem:
        fail(str(problem) if isinstance(problem, RuntimeError) else "Could not verify Windows VM graphics before startup.")
    descriptor["first_draw_verified"] = True


def download(url: str, target, sha256: str) -> None:
    """Append one part from url to the staging stream target and reject a mismatch with sha256."""
    digest = hashlib.sha256()
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "gamer-arcade"}), timeout=60) as response:
        while chunk := response.read(4 * 2**20):
            digest.update(chunk)
            target.write(chunk)
    if digest.hexdigest() != sha256:
        fail("A release download did not match its signed SHA-256", expected=sha256, got=digest.hexdigest())


INSTALLATION_NAME = re.compile(r'[0-9a-f]{64}-[0-9a-f]{12}')


def installed_files(folder: Path) -> dict:
    """Return link targets and content hashes for the installation under folder."""
    files = {}
    for path in folder.rglob('*'):
        name = path.relative_to(folder).as_posix()
        if name == '.complete':
            continue
        if path.is_symlink():
            link = path.readlink()
            if link.is_absolute() or not path.resolve(strict=True).is_relative_to(folder.resolve()):
                raise ValueError('Runtime link leaves its installation')
            files[name] = {'link': str(link)}
        elif path.is_junction():
            raise ValueError('Redirected release directory')
        elif path.is_file():
            with path.open('rb') as source:
                files[name] = hashlib.file_digest(source, 'sha256').hexdigest()
        elif not path.is_dir():
            raise ValueError('Unexpected release file type')
    return files


# IMPLEMENTED: prepare_release
def prepare_release(target: dict) -> dict:
    """Return the installation directories selected by the verified manifest target or local overrides."""
    # Validate both entries before changing the cache. Local directory overrides remain outside release management.
    selected = {}
    for kind in ('runtime', 'image'):
        if f'{kind}_dir' in values:
            selected[kind] = Path(values[f'{kind}_dir'])
            continue
        if kind not in target:
            fail(f'the boot command names no {kind} for this machine ({host_os} {platform.machine()})')
        entry = target[kind]
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', entry['version']):
            fail(f'Invalid {kind} version')
        files = entry['files']
        names = [file['name'] for file in files]
        if kind == 'image':
            if sorted(names) != ['initramfs.img', 'rootfs.qcow2', 'vmlinuz'] or any(file.get('extract') for file in files):
                fail('Expected a kernel, initramfs and root disk in the release image')
        else:
            if names not in (['runtime.zip'], ['runtime.tar.gz']) or files[0].get('extract') is not True:
                fail('Expected a single runtime archive')
            if 'folder' in entry and not re.fullmatch(r'[A-Za-z0-9_-][A-Za-z0-9._-]*(/[A-Za-z0-9_-][A-Za-z0-9._-]*)*', entry['folder']):
                fail('Invalid runtime folder')
        for file in files:
            parts = file.get('parts', [file])
            if not parts or any(not part['url'] or not re.fullmatch('[a-f0-9]{64}', part['sha256']) for part in parts):
                fail(f'Invalid {kind} download')

    # Reuse verified files or stage the requested versions without replacing any files needed by a running or recovering guest.
    for kind in ('runtime', 'image'):
        if kind not in selected:
            selected[kind] = fetch_artifact(kind, target[kind])

    # Check both layouts before starting QEMU. A failed update must not select a different release without a new signed command.
    if 'runtime_dir' not in values:
        selected['runtime'] /= target['runtime'].get('folder', '')
    for name in ('vmlinuz', 'initramfs.img', 'rootfs.qcow2'):
        if not (selected['image'] / name).is_file():
            fail(f'The selected image is missing {name}')
    if not (selected['runtime'] / 'bin').is_dir():
        fail('The selected runtime is missing its bin directory')
    return selected


# IMPLEMENTED: fetch_artifact
def fetch_artifact(kind: str, entry: dict) -> Path:
    """Return a cached or newly installed image or runtime for kind and its signed manifest entry."""
    # Reject unsafe paths and redirected cache directories. Bind each installation to the expected files and hashes, not just its version label.
    store = root / 'artifacts' / kind
    if store.resolve() != root.resolve() / 'artifacts' / kind:
        fail('The release cache must not be redirected')
    store.mkdir(parents=True, exist_ok=True)
    identity = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()
    # The arcade lock excludes another installer. A hard stop can leave its staging directory behind.
    for abandoned in store.glob('.install-*'):
        if (not abandoned.is_symlink() and not abandoned.is_junction()
                and (abandoned / '.gamer-staging').is_file()):
            shutil.rmtree(abandoned)

    # Check the installed files against a record made from verified downloads. A missing or damaged record must never authorize a cache hit.
    for folder in store.glob(f'{identity}-*'):
        marker = folder / '.complete'
        if (not INSTALLATION_NAME.fullmatch(folder.name) or folder.is_symlink()
                or folder.is_junction() or marker.is_symlink() or not marker.is_file()):
            continue
        try:
            record = json.loads(marker.read_bytes())
            if record['entry'] == identity and record['files'] and record['files'] == installed_files(folder):
                return folder
        except (KeyError, TypeError, ValueError, OSError, RuntimeError):
            continue

    # Stream parts into a private staging folder on the same volume. Verify each part before extracting archives or publishing files.
    with tempfile.TemporaryDirectory(dir=store, prefix='.install-') as temporary:
        staging = Path(temporary)
        (staging / '.gamer-staging').touch()
        payload = staging / 'payload'
        payload.mkdir()
        for number, file in enumerate(entry['files'], start=1):
            mark('progress', stage='downloading', artifact=kind, version=entry['version'], file=file['name'], number=number, of=len(entry['files']))
            path = (staging if file.get('extract') else payload) / file['name']
            with path.open('xb') as output:
                for part in file.get('parts', [file]):
                    download(part['url'], output, part['sha256'])
            if file.get('extract'):
                if path.suffix == '.zip':
                    with zipfile.ZipFile(path) as archive:
                        archive.extractall(payload)
                else:
                    with tarfile.open(path) as archive:
                        archive.extractall(payload, filter='data')
        if kind == 'runtime':
            binary = 'OmacVM' if host_os == 'Darwin' else 'qemu-system-x86_64.exe'
            if not (payload / entry.get('folder', '') / 'bin' / binary).is_file():
                fail('The downloaded runtime is missing its VM executable')

        # Publish the complete installation by renaming the staging directory. Recover interrupted staging without deleting an earlier working installation.
        record = {'entry': identity, 'files': installed_files(payload)}
        with (payload / '.complete').open('x') as marker:
            json.dump(record, marker)
        folder = store / f'{identity}-{random_tokens.token_hex(6)}'
        payload.rename(folder)
        return folder


# IMPLEMENTED: prune_artifacts
def prune_artifacts(booted: dict, sessions: dict) -> None:
    """Retain the booted installations and their predecessors. Other entries in sessions defer cleanup."""
    # Record success atomically only after the guest reports the selected image version and the existing readiness checks pass.
    if not booted:
        return
    record = root / 'artifacts' / 'booted.json'
    if record.is_symlink():
        raise ValueError('Redirected boot history')
    history = json.loads(record.read_bytes()) if record.exists() else {}
    for kind, name in booted.items():
        if kind not in ('runtime', 'image') or not INSTALLATION_NAME.fullmatch(name):
            raise ValueError('Invalid installation in the VM reservation')
        if (record.parent / kind).resolve() != root.resolve() / 'artifacts' / kind:
            raise ValueError('Redirected release cache')
        previous = history.get(kind, [])
        if not isinstance(previous, list) or any(not INSTALLATION_NAME.fullmatch(item) for item in previous):
            raise ValueError('Invalid boot history')
        # A fresh copy of the same release replaces the damaged copy, not the previous working version.
        identity = name.split('-')[0]
        history[kind] = ([name] + [item for item in previous if not item.startswith(identity)])[:2]
    with tempfile.NamedTemporaryFile(dir=record.parent, mode='w', delete_on_close=False) as temporary:
        json.dump(history, temporary)
        temporary.close()
        Path(temporary.name).replace(record)

    # Preserve the last working release and defer removal while another guest may need it. Never remove unrecognized folders or mutable session state.
    if len(sessions) > 1:
        return
    for kind in booted:
        for folder in (record.parent / kind).iterdir():
            if (folder.name in history[kind] or not INSTALLATION_NAME.fullmatch(folder.name)
                    or folder.is_symlink() or folder.is_junction()):
                continue
            marker = folder / '.complete'
            if marker.is_symlink() or not marker.is_file():
                continue
            try:
                owned = json.loads(marker.read_bytes())['entry'] == folder.name.split('-')[0]
            except (KeyError, TypeError, ValueError):
                continue
            if owned:
                shutil.rmtree(folder)


def check_running_release(descriptor: dict) -> None:
    """Reject a running guest whose descriptor does not match the requested manifest or Windows network policy."""
    if values.get('manifest_url') and (not values.get('manifest_sha256') or descriptor.get('manifest_sha256') != values['manifest_sha256']):
        fail('This guest is already running. Stop it before selecting a different release.')
    if host_os == 'Windows':
        address, port = windows_stream_endpoint(slot, pid=descriptor['pid'])
        if descriptor.get('stream_address') != address or (address != '127.0.0.1' and descriptor.get('stream_port') != port):
            fail('Stop the running Windows guest before changing its stream network.')


def publish_ready(descriptor: dict, sessions: dict) -> None:
    """Publish the verified descriptor in sessions and record the installations available for rollback."""
    booted = descriptor.pop('installations', {})
    publish_vm(descriptor_file, sessions, session_id, descriptor)
    # A cache maintenance error must not turn a published, running VM into a failed boot.
    try:
        prune_artifacts(booted, sessions)
    except (OSError, ValueError, TypeError, AttributeError):
        mark('progress', stage='Release cleanup deferred. Check cache permissions and boot history.')


with lock_arcade(root):
    sessions, slot, state, descriptor = select_vm(root, session_id, starting=True)
    vm = state / "vm"
    vm.mkdir(parents=True, exist_ok=True)
    key = vm / "key"

    # A retried boot may reconnect only to the instance still bound to this session.
    if descriptor and "boot_id" in descriptor:
        answer = guest(descriptor, "cat /proc/sys/kernel/random/boot_id")
        if answer.returncode == 0 and answer.stdout.strip() == descriptor["boot_id"]:
            if host_os == "Windows" and descriptor.get("first_draw_verified") is not True:
                fail("This Windows VM predates the hardware first-draw check. Shut it down before starting a new session.")
            check_running_release(descriptor)
            mark("result", status="ready", already=True, stream_address=reported_address(descriptor.get("stream_address")),
                 stream_port=descriptor.get("stream_port", 9777))
            sys.exit(0)
        if process_runs(descriptor.get("pid", -1)):
            fail("the virtual machine runs but does not answer; run the shutdown procedure first")
        if not session_id:
            descriptor_file.unlink()
    elif descriptor and descriptor.get("pid") and process_runs(descriptor["pid"]):
        # Cancellation can leave a detached guest between SSH pinning and the hardware check.
        pinned = descriptor.get("pinned")
        if not pinned:
            fail("The previous launch has not exited. Keep its disk reserved until it stops.")
        answer = guest(pinned, "cat /proc/sys/kernel/random/boot_id")
        if answer.returncode or answer.stdout.strip() != pinned["boot_id"]:
            fail("The running VM does not match this session. Keeping its disk reserved.")
        check_running_release(pinned)
        if host_os == "Windows":
            verify_windows_guest(pinned, windows_vulkan_driver(dict(os.environ)))
        publish_ready(pinned, sessions)
        mark("result", status="ready", already=True, stream_address=reported_address(pinned["stream_address"]), stream_port=pinned["stream_port"])
        sys.exit(0)

    if host_os == "Windows":
        # Reclaim interrupted snapshots before checking free space. A live QEMU holds a Windows sharing lock.
        try:
            remove_windows_snapshots(state)
        except PermissionError:
            fail("the previous QEMU snapshot is still in use; check the VM before retrying")

    # --- check the host and derive the guest's size from it ---
    mark("progress", stage="checking")
    target = {}
    try:
        if values.get('manifest_url'):
            request = urllib.request.Request(values['manifest_url'], headers={'User-Agent': 'gamer-arcade'})
            with urllib.request.urlopen(request, timeout=60) as response:
                manifest_bytes = response.read()
            if hashlib.sha256(manifest_bytes).hexdigest() != values['manifest_sha256']:
                fail('the release manifest does not match the SHA-256 the backend signed')
            machine = {'AMD64': 'x86_64', 'aarch64': 'arm64'}.get(platform.machine(), platform.machine())
            host = f'{host_os.lower()}-{machine}'
            target = json.loads(manifest_bytes)['targets'][host]
        selected = prepare_release(target)
    except (KeyError, TypeError, ValueError, OSError, EOFError, tarfile.TarError, zipfile.BadZipFile) as problem:
        fail(f'Could not prepare the selected release ({type(problem).__name__}). Check the manifest, connection and free disk space.')
    image, runtime = selected['image'], selected['runtime']
    facts = host_facts()
    if facts["problems"]:
        fail(" ".join(facts["problems"]))
    memory_mb = facts["memory_mb"] // 512 * 512
    if "maximum_memory_mb" in values:
        memory_mb = min(values["maximum_memory_mb"], memory_mb)
    if memory_mb < 3072:
        fail(f"Too little free memory for the Gamer environment: {max(memory_mb, 0)} MB can be given to it and it needs 3072 MB. {facts.get('memory_advice') or 'Close other programs, or end another session on this arcade.'}")
    cpus = min(8, facts["cpus"])  # the guest gains nothing beyond 8 today
    if host_os == 'Windows':
        program = runtime / 'bin' / 'qemu-system-x86_64.exe'
        address, stream_port = windows_stream_endpoint(slot, program)
    else:
        address = '127.0.0.1' if values.get('local_stream_only') else stream_address()
        if address is None:
            fail('This machine has no network connection with a default route.')
        stream_port = 9777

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
    if slot and (host_os != 'Windows' or address == '127.0.0.1'):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as listener:
            listener.bind((address, 0))
            stream_port = listener.getsockname()[1]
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
        "-drive", f"if=none,id=data,file={data_disk},format=raw,discard=unmap", "-device", "virtio-blk-pci,drive=data,serial=gamer-data",
        "-netdev", f"user,id=net0,hostfwd=tcp:127.0.0.1:{ssh_port}-:22,hostfwd=udp:{address}:{stream_port}-:9777",
        "-no-reboot", "-monitor", "none", "-serial", f"file:{vm / 'serial.log'}",
        # The guest hands memory back to the host when a program frees it, so the memory size above is
        # a ceiling and what one session does not use is free for another environment.
        "-device", "virtio-balloon-pci,free-page-reporting=on",
    ]
    environment = dict(os.environ)
    if host_os == "Darwin":
        program = runtime / "bin" / "OmacVM"
        environment.update(OMACVM_VULKAN_DRIVER="kosmickrisp", OMACVM_LOGS=str(vm))
        # The defaults of OmacVM's own app (Runner.swift): virgl's GPU commands run without QEMU's big
        # lock, so a frame copied for the compositor does not hold up the guest's Vulkan fences; and
        # Mesa's PRIME buffer for a Vulkan window is an IOSurface that virgl reads without a CPU copy.
        environment.update(OMACVM_GPU_UNLOCKED="1", OMACVM_VK_WINDOWS="iosurface")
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
        driver = windows_vulkan_driver(environment)
        snapshots = vm / "snapshots"
        snapshots.mkdir(exist_ok=True)
        environment.update(TMP=str(snapshots), TEMP=str(snapshots), TMPDIR=str(snapshots))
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

    previous = descriptor
    descriptor = {"pid": qemu.pid, "transport": "ssh", "systemd": "user", "host": "127.0.0.1", "port": ssh_port, "user": "gamer", "identity_file": str(key), "state_dir": "/var/lib/gamer", "stream_address": address, "stream_port": stream_port}
    try:
        if session_id:
            # A failed recovery must not release a disk that might still contain unflushed saves.
            recovery = previous is not None and ("boot_id" in previous or previous.get("recovery", False))
            publish_vm(descriptor_file, sessions, session_id, {"slot": slot, "pid": qemu.pid, "recovery": recovery})
            descriptor["slot"] = slot
        window_hidden = host_os != "Windows" or bool(values.get("show_window"))
        deadline = time.monotonic() + values.get("boot_timeout_seconds", 240)
        while time.monotonic() < deadline and qemu.poll() is None:
            if not window_hidden:
                window_hidden = hide_window(qemu.pid)
            answer = guest(descriptor, "systemctl --user is-active --quiet punktfunk-host.service && test -w /var/lib/gamer && cat /proc/sys/kernel/random/boot_id /etc/ssh/ssh_host_ed25519_key.pub")
            if answer.returncode == 0:
                boot_id, key_type, key_data = answer.stdout.split()[:3]
                break
            time.sleep(0.5 if not window_hidden else 2)
        else:
            tail = (vm / "qemu.log").read_text(errors="replace")[-600:]
            if qemu.poll() is None:
                fail("the Gamer environment did not become ready in time", detail=tail)
            fail("QEMU exited while starting", exit_code=qemu.returncode, detail=tail)

        # Pin the key from the loopback connection before any later SSH command.
        pin = f"[127.0.0.1]:{ssh_port} {key_type} {key_data}\n"
        if session_id:
            pin += f"gamer-{boot_id} {key_type} {key_data}\n"
        (vm / "known_hosts").write_text(pin)
        descriptor.update(boot_id=boot_id, host_key=f"{key_type} {key_data}")
        version = guest(descriptor, "cat /etc/gamer-image-version")
        descriptor['image_version'] = version.stdout.strip()
        if 'image_dir' not in values and (version.returncode or descriptor['image_version'] != target['image']['version']):
            fail('The guest did not report the image version selected by the signed manifest')
        if values.get('manifest_url'):
            descriptor['manifest_sha256'] = values['manifest_sha256']
        descriptor['installations'] = {kind: path.relative_to(root / 'artifacts' / kind).parts[0]
                                       for kind, path in selected.items() if f'{kind}_dir' not in values}
        if session_id:
            # Keep the pin private to the reservation. The agent only routes to a top-level boot_id.
            publish_vm(descriptor_file, sessions, session_id, {**sessions[session_id], "pinned": descriptor})
        if host_os == "Windows":
            verify_windows_guest(descriptor, driver)
        publish_ready(descriptor, sessions)
    except BaseException:
        # fail() exits via SystemExit. Stop only this unpublished child before undoing its reservation.
        if qemu.poll() is None:
            try:
                if "host_key" in descriptor:
                    guest(descriptor, "sudo -n systemctl poweroff", timeout=10)
                else:
                    qemu.kill()
                qemu.wait(timeout=30)
            except (OSError, subprocess.SubprocessError):
                if qemu.poll() is None:
                    qemu.kill()
                    qemu.wait(timeout=10)
        if session_id:
            publish_vm(descriptor_file, sessions, session_id, previous)
        if host_os == "Windows":
            remove_windows_snapshots(state)
        raise
    mark("result", status="ready", memory_mb=memory_mb, cpus=cpus, stream_address=reported_address(address), stream_port=stream_port)
