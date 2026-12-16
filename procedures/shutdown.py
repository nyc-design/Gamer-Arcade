# /// script
# requires-python = ">=3.12"
# ///
"""shutdown: stops the Gamer environment's virtual machine and removes environment.json.

Refuses while a session's rclone still runs, because that session has not been unmounted.
Parameter `force` (default false) shuts down anyway. On a Linux machine that is itself the
environment, shutdown only removes environment.json.
"""

import platform

from gamer_lib import *

values = parameters()
state = Path(os.environ["GAMER_STATE_DIR"])
descriptor_file = state / "environment.json"
if not descriptor_file.exists():
    mark("result", status="stopped", already=True)
    sys.exit(0)
descriptor = json.loads(descriptor_file.read_text())
if descriptor["transport"] == "local":
    descriptor_file.unlink()
    mark("result", status="stopped")
    sys.exit(0)

windows = platform.system() == "Windows"


def guest(command: str) -> subprocess.CompletedProcess:
    return run(
        "ssh", "-p", descriptor["port"], "-i", descriptor["identity_file"], "-o", f"UserKnownHostsFile=\"{state / 'vm' / 'known_hosts'}\"",
        "-o", "ConnectTimeout=5", "-o", "BatchMode=yes", "-o", "LogLevel=ERROR", f"{descriptor['user']}@{descriptor['host']}", command, check=False, timeout=20,
    )


def process_runs(pid: int) -> bool:
    if windows:
        return str(pid) in run("tasklist", "/FI", f"PID eq {pid}", "/NH", check=False).stdout
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


mounted = guest("systemctl --user list-units --plain --no-legend --state=active 'gamer-rclone-*.service' | wc -l")
if mounted.returncode == 0 and mounted.stdout.strip() not in ("", "0") and not values.get("force"):
    fail("a session is still mounted in the environment")

mark("progress", stage="stopping")
guest("sudo systemctl poweroff")
pid = descriptor["pid"]
if not wait_until(lambda: not process_runs(pid), timeout_seconds=60, interval_seconds=1):
    run("taskkill", "/F", "/PID", pid, check=False) if windows else os.kill(pid, 9)
    wait_until(lambda: not process_runs(pid), timeout_seconds=10)
descriptor_file.unlink()
mark("result", status="stopped")
