"""Linux host operations shared only by the signed boot and shutdown procedures."""

import ipaddress
from contextlib import contextmanager


@contextmanager
def linux_lifecycle():
    """Lock the agent's lifecycle until the descriptor and the host service agree."""
    import fcntl

    if os.getuid() == 0:
        fail("Run the Linux agent as the registered non-root account")
    with (state / "linux.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def linux_control(*arguments: str) -> str:
    """Run systemctl with arguments for the caller's fixed service, never a unit named by a command."""
    unit = f"gamer-linux@{os.getuid()}.service"
    result = run("/usr/bin/systemctl", "--system", "--no-ask-password", *arguments, unit, check=False, timeout=150)
    if result.returncode:
        fail(f"Could not {arguments[0]} {unit}. Check the Linux service installation, permissions and journal.")
    return result.stdout.strip()


def linux_endpoint() -> dict | None:
    """Return the current administrator-published endpoint or None when the service is stopped."""
    directory = Path(f"/run/gamer-linux-{os.getuid()}")
    record = directory / "endpoint.json"
    status = linux_control("show", "--property=ActiveState", "--value")
    if status in ("inactive", "failed") and not directory.exists():
        return None
    if status != "active" or not record.is_file():
        fail("Linux endpoint is starting, stopping or incomplete. Check its service before retrying.")
    for path in (directory, record):
        info = path.lstat()
        if info.st_uid != 0 or info.st_mode & 0o022 or path.is_symlink():
            fail("Untrusted Linux endpoint record")
    endpoint = json.loads(record.read_text())
    instance = endpoint["linux_instance"]
    if (not re.fullmatch("[a-f0-9]{32}", instance) or instance != linux_control("show", "--property=InvocationID", "--value")
            or endpoint["transport"] != "ssh" or endpoint["user"] != "gamer" or endpoint["systemd"] != "user"
            or endpoint["port"] != 22 or not ipaddress.IPv4Address(endpoint["host"]).is_link_local
            or endpoint["boot_id"] == Path("/proc/sys/kernel/random/boot_id").read_text().strip()):
        fail("The Linux endpoint does not identify the isolated instance")
    endpoint["identity_file"] = str(state / "linux-key")
    return endpoint


def linux_guest(endpoint: dict, command: str) -> subprocess.CompletedProcess:
    """Run command on the verified endpoint without using host SSH settings or cached connections."""
    pin = f"/run/gamer-linux-{os.getuid()}/hosts-{endpoint['linux_instance']}"
    return run("/usr/bin/ssh", "-F", "/dev/null", "-S", "none", "-i", endpoint["identity_file"],
               "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes", "-o", "ConnectTimeout=4",
               "-o", "StrictHostKeyChecking=yes", "-o", f"UserKnownHostsFile={pin}", "-o", "GlobalKnownHostsFile=/dev/null",
               f"gamer@{endpoint['host']}", command, check=False, timeout=12)


def stop_linux_instance(endpoint: dict) -> None:
    """Stop only the service invocation recorded by endpoint and confirm that its runtime is gone."""
    if linux_endpoint() != endpoint:
        fail("Linux instance changed before shutdown")
    linux_control("stop")
    if linux_endpoint() is not None:
        fail("Linux instance did not stop. Keeping its descriptor.")
