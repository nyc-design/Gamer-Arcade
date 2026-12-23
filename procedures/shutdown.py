# /// script
# requires-python = ">=3.12"
# ///
"""shutdown: stops the selected Gamer environment and removes its descriptor.

Refuses while a session's rclone still runs, because that session has not been unmounted.
Parameter `force` (default false) permits stopping only a legacy environment with pending mounts.
"""

import platform

from gamer_lib import *
from linux_endpoint import *
from vm_slots import *


# IMPLEMENTED: shutdown_linux
def shutdown_linux(force: bool) -> None:
    """Stop the isolated Linux instance. The force flag allows stopping with pending mounts but never overrides identity checks."""
    # Take the same lifecycle lock as boot and reread the saved endpoint. A missing instance is already stopped, not permission to power off the host.
    with linux_lifecycle():
        sessions, slot, _, saved = select_vm(root, session_id, starting=False)
        endpoint = linux_endpoint()
        if endpoint is None:
            publish_vm(descriptor_file, sessions, session_id, None)
            mark("result", status="stopped", already=True)
            return

        # Match the protected instance identity and pinned SSH destination before inspecting the guest. Never target another user's service or a replacement instance.
        if slot != 0 or saved != (dict(endpoint, slot=slot) if session_id else endpoint):
            fail("The saved descriptor does not identify the active Linux instance")

        # Check the guest user's active rclone units. Refuse pending mounts or an inconclusive mount check unless force was explicitly requested.
        if session_id or not force:
            mounted = linux_guest(endpoint, "systemctl --user list-units --plain --no-legend --state=active 'gamer-rclone-*.service'")
            if mounted.returncode or mounted.stdout.strip():
                fail("Linux mounts are active or could not be checked. Keeping the environment running.")

        # Stop the fixed host service and verify that its processes, mount and endpoint disappeared. Keep the descriptor on failure so a retry can finish cleanup.
        stop_linux_instance(endpoint)

        # Remove only the matching descriptor and report stopped. Never run the VM poweroff or PID kill path for a Linux endpoint.
        publish_vm(descriptor_file, sessions, session_id, None)
        mark("result", status="stopped")


values = parameters()
root = state = Path(os.environ["GAMER_STATE_DIR"])
session_id = os.environ.get("GAMER_SESSION_ID")
descriptor_file = root / "environment.json"
if platform.system() == "Linux":
    shutdown_linux(values.get("force") is True)
    sys.exit(0)

windows = platform.system() == "Windows"


def guest(command: str) -> subprocess.CompletedProcess:
    return run(
        "ssh", "-F", "none", "-S", "none", "-p", descriptor["port"], "-i", descriptor["identity_file"],
        "-o", "GlobalKnownHostsFile=none", "-o", "StrictHostKeyChecking=yes",
        "-o", f"UserKnownHostsFile=\"{state / 'vm' / 'known_hosts'}\"",
        "-o", "ConnectTimeout=5", "-o", "BatchMode=yes", "-o", "LogLevel=ERROR", f"{descriptor['user']}@{descriptor['host']}", command, check=False, timeout=20,
    )


def process_runs(pid: int) -> bool:
    if windows:
        return str(pid) in run("tasklist", "/FI", f"PID eq {pid}", "/NH").stdout.split()
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


with lock_arcade(root):
    sessions, slot, state, descriptor = select_vm(root, session_id, starting=False)
    if descriptor is None:
        mark("result", status="stopped", already=True)
        sys.exit(0)
    pending = session_id and set(descriptor) - {"pinned"} == {"slot", "pid", "recovery"}
    if not pending and (descriptor.get("transport") != "ssh" or "linux_instance" in descriptor):
        fail("Expected a virtual machine descriptor")

    if not process_runs(descriptor["pid"]):
        if session_id and (not pending or descriptor["recovery"]):
            fail("The guest stopped unexpectedly. Restart the same session to recover its disk before releasing it.")
        if windows:
            remove_windows_snapshots(state)
        publish_vm(descriptor_file, sessions, session_id, None)
        mark("result", status="stopped", already=True)
        sys.exit(0)
    if pending:
        if "pinned" not in descriptor:
            fail("The previous launch has not exited. Keep its disk reserved until it stops.")
        descriptor = descriptor["pinned"]

    if session_id:
        identity = guest("cat /proc/sys/kernel/random/boot_id")
        if identity.returncode or identity.stdout.strip() != descriptor["boot_id"]:
            fail("The running VM does not match this session. Keeping its disk reserved.")
        # A stopped mount can still contain the only copy of a pending save.
        remaining = guest("test -w /var/lib/gamer && { test ! -e /var/lib/gamer/sessions || find /var/lib/gamer/sessions -mindepth 1 -maxdepth 1 -print -quit; }")
        if remaining.returncode or remaining.stdout.strip():
            fail("Flush and unmount the session before stopping its VM")

    mounted = guest("systemctl --user list-units --plain --no-legend --state=active 'gamer-rclone-*.service'")
    if mounted.returncode and (session_id or not values.get("force")):
        fail("could not check pending mounts; keeping the environment running")
    if mounted.stdout.strip() and (session_id or not values.get("force")):
        fail("a session is still mounted in the environment")

    mark("progress", stage="stopping")
    # Only trim the persistent mount, after uploads and outside gameplay. Not every runtime can reclaim blocks.
    if mounted.returncode == 0 and not mounted.stdout.strip():
        try:
            trimmed = guest("mountpoint -q /var/lib/gamer && sudo -n fstrim /var/lib/gamer")
            mark("progress", stage="trim", status="completed" if trimmed.returncode == 0 else "unavailable")
        except subprocess.TimeoutExpired:
            mark("progress", stage="trim", status="timeout")
    guest("sudo systemctl poweroff")
    pid = descriptor["pid"]
    if not wait_until(lambda: not process_runs(pid), timeout_seconds=60, interval_seconds=1):
        if session_id:
            fail("The session VM did not exit. Keeping its descriptor and disk for recovery.")
        run("taskkill", "/F", "/PID", pid, check=False) if windows else os.kill(pid, 9)
        if not wait_until(lambda: not process_runs(pid), timeout_seconds=10):
            fail("QEMU did not exit; keeping its descriptor and snapshot")
    if windows:
        remove_windows_snapshots(state)
    publish_vm(descriptor_file, sessions, session_id, None)
    mark("result", status="stopped")
