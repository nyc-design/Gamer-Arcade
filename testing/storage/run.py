"""Storage test: the mount, flush and unmount procedures on a real rclone mount inside a running
Gamer environment, against the mock WebDAV started on this machine.

    python3 testing/storage/run.py --guest ~/gamer-build/g1 --mock-url http://10.0.2.2:8791

`--guest` is a program that runs its arguments as root inside the environment (an ssh wrapper).
`--mock-url` is how the environment reaches this machine. Prints one line per case and exits 1
when a case fails.
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from host_storage import BUILD, begin_trial, watch

arguments = argparse.ArgumentParser()
arguments.add_argument('--state-dir', type=Path, help='Host state directory for the already running guest.')
arguments.add_argument("--guest", required=True)
arguments.add_argument("--mock-url", default="http://10.0.2.2:8791")
arguments.add_argument("--port", type=int, default=8791)
arguments.add_argument("--write-back", type=int, default=4)
options = arguments.parse_args()

repository = Path(__file__).resolve().parents[2]
session_id = f"storage-{int(time.time())}"
state = "/var/lib/gamer"
mount = f"{state}/sessions/{session_id}/mount"
scratch = f"{state}/sessions/{session_id}/scratch"
as_gamer = ["runuser", "-u", "gamer", "--", "env", "-C", "/home/gamer", "HOME=/home/gamer", "XDG_RUNTIME_DIR=/run/user/1000", "DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus"]
failures = []


def guest(*command: str, stdin: str | None = None, check: bool = True) -> subprocess.CompletedProcess:
    quoted = " ".join("'" + part.replace("'", "'\\''") + "'" for part in command)
    result = subprocess.run([os.path.expanduser(options.guest), quoted], input=stdin, capture_output=True, text=True)
    if check and result.returncode != 0:
        raise RuntimeError(f"guest command failed: {command}\n{result.stdout}\n{result.stderr}")
    return result


def guest_python(code: str, check: bool = True) -> str:
    """Runs `code` as the gamer user inside the environment, with MOUNT set, and returns what it printed."""
    return guest(*as_gamer, "python3", "-", stdin=f"MOUNT = {mount!r}\nimport os, time, hashlib\n{code}", check=check).stdout.strip()


def procedure(name: str, parameters: dict, secrets: dict | None = None) -> tuple[int, dict]:
    """Runs a built procedure in the environment as the agent would. Returns its exit code and its last result marker."""
    folder = f"/run/user/1000/gamer-test/{name}"
    guest(*as_gamer, "mkdir", "-p", folder)
    for file, content in (("script.py", (repository / "procedures/dist" / f"{name}.py").read_text()), ("parameters.json", json.dumps(parameters)), ("secrets.json", json.dumps(secrets or {}))):
        guest(*as_gamer, "sh", "-c", f"cat > {folder}/{file}", stdin=content)
    result = guest(
        *as_gamer, f"GAMER_SESSION_ID={session_id}", f"GAMER_COMMAND_ID=test-{name}", f"GAMER_STATE_DIR={state}",
        f"GAMER_PARAMETERS={folder}/parameters.json", f"GAMER_SECRETS={folder}/secrets.json",
        "uv", "run", "--script", f"{folder}/script.py", check=False,
    )
    results = [json.loads(line.split(" ", 1)[1]) for line in result.stdout.splitlines() if line.startswith("::result:: ")]
    return result.returncode, (results[-1] if results else {"stdout": result.stdout, "stderr": result.stderr[-400:]})


def admin(path: str, body: dict | None = None, method: str | None = None):
    request = urllib.request.Request(f"http://127.0.0.1:{options.port}/admin/{path}", data=json.dumps(body).encode() if body is not None else None, method=method)
    return json.load(urllib.request.urlopen(request))


def case(name: str, passed: bool, detail: str = "") -> None:
    print(f"{'PASS' if passed else 'FAIL'}  {name}{'  ' + detail if detail else ''}", flush=True)
    if not passed:
        failures.append(name)


def server_has(path: str, content: bytes, within: float = 20) -> bool:
    deadline = time.time() + within
    while time.time() < deadline:
        file = tree / path
        if file.is_file() and file.read_bytes() == content:
            return True
        time.sleep(0.5)
    return False


def refused_writes() -> list:
    return [entry for entry in admin("log") if entry.get("status") == 403]


# --- the session's tree on the server ---
complete, _ = begin_trial(options.state_dir or BUILD, 'storage mock')
watch(BUILD, 'storage mock')
if options.state_dir:
    watch(options.state_dir, 'storage guest', options.state_dir / 'data.img')
tree = Path(tempfile.mkdtemp(prefix="gamer-webdav-", dir=BUILD))
for folder in ("emulators/dolphin/1", "games/pikmin", "configs/dolphin", "users/dolphin/GC", "users/dolphin/Config", "outputs/captures", "scripts"):
    (tree / folder).mkdir(parents=True)
game = os.urandom(3_000_000)
(tree / "games/pikmin/game.iso").write_bytes(game)
(tree / "emulators/dolphin/1/dolphin-emu").write_bytes(b"#!/bin/sh\necho emulator\n")
(tree / "configs/dolphin/Dolphin.ini").write_bytes(b"[Core]\n")
(tree / "users/dolphin/GC/save.gci").write_bytes(b"A" * 8192)
save = "users/dolphin/GC"

subprocess.run([sys.executable, str(repository / "procedures/build.py")], check=True, capture_output=True)
mock = subprocess.Popen(
    ["uv", "run", str(repository / "testing/mock_webdav/server.py"), "--root", str(tree), "--port", str(options.port), "--synced", "/users/dolphin/GC", "--synced", "/outputs"],
    stdout=subprocess.DEVNULL,
)
try:
    for _ in range(60):
        try:
            admin("log")
            break
        except OSError:
            time.sleep(0.5)
    guest("sh", "-c", f"mkdir -p {state} && chown gamer:gamer {state} && (command -v python3 >/dev/null || pacman -Sy --noconfirm python >/dev/null 2>&1)")

    mount_parameters = {"webdav_url": options.mock_url, "synced_folders": ["/users/dolphin/GC", "/outputs/captures"], "write_back_seconds": options.write_back}
    code, result = procedure("mount", mount_parameters, {"webdav_token": "test-token"})
    case("mount procedure", code == 0 and result.get("status") == "mounted", json.dumps(result))
    if code != 0:
        sys.exit(1)
    code, result = procedure("mount", mount_parameters, {"webdav_token": "test-token"})
    case("mount again changes nothing", code == 0 and result.get("already") is True)

    digest = guest_python("print(hashlib.sha256(open(MOUNT + '/games/pikmin/game.iso', 'rb').read()).hexdigest())")
    case("read a game through the mount", digest == hashlib.sha256(game).hexdigest())
    case("emulator file is executable", guest_python("print(os.access(MOUNT + '/emulators/dolphin/1/dolphin-emu', os.X_OK))") == "True")

    guest_python(f"f = open(MOUNT + '/{save}/save.gci', 'r+b'); f.seek(4096); f.write(b'B' * 100); f.close()")
    case("change an existing save in place", server_has(f"{save}/save.gci", b"A" * 4096 + b"B" * 100 + b"A" * 3996))

    guest_python(f"open(MOUNT + '/{save}/new.gci', 'wb').write(b'new save')")
    case("create a save", server_has(f"{save}/new.gci", b"new save"))

    guest_python(f"open(MOUNT + '/{save}/save.tmp', 'wb').write(b'C' * 5000); os.replace(MOUNT + '/{save}/save.tmp', MOUNT + '/{save}/save.gci')")
    case("write a temporary file and rename it over the save", server_has(f"{save}/save.gci", b"C" * 5000) and not (tree / save / "save.tmp").exists())

    guest_python(f"os.mkdir(MOUNT + '/{save}/USA'); open(MOUNT + '/{save}/USA/card.raw', 'wb').write(b'card')")
    case("create a folder in the save folder", server_has(f"{save}/USA/card.raw", b"card"))

    guest_python(f"os.remove(MOUNT + '/{save}/new.gci')")
    time.sleep(3)
    case("delete a save", not (tree / save / "new.gci").exists())

    guest_python(
        "open(MOUNT + '/users/dolphin/Config/GFX.ini', 'w').write('x')\n"
        "os.makedirs(MOUNT + '/users/dolphin/Cache/Shaders'); open(MOUNT + '/users/dolphin/Cache/Shaders/a.bin', 'w').write('x')\n"
        "open(MOUNT + '/games/pikmin/game.sav', 'w').write('x')\n"
        "os.makedirs(MOUNT + '/logs'); open(MOUNT + '/logs/run.log', 'w').write('x')\n"
        "open(MOUNT + '/emulators/dolphin/1/portable.txt', 'w').write('x')"
    )
    time.sleep(options.write_back + 4)
    local = guest("sh", "-c", f"cd {scratch} && find . -type f | sort").stdout.split()
    expected = ["./emulators/dolphin/1/portable.txt", "./games/pikmin/game.sav", "./logs/run.log", "./users/dolphin/Cache/Shaders/a.bin", "./users/dolphin/Config/GFX.ini"]
    on_server = [path for path in ("users/dolphin/Config/GFX.ini", "users/dolphin/Cache", "games/pikmin/game.sav", "logs", "emulators/dolphin/1/portable.txt") if (tree / path).exists()]
    case("files outside the synced folders stay local", local == expected and not on_server, f"local={local} server={on_server}")
    case("the server refused nothing", refused_writes() == [], json.dumps(refused_writes()[:3]))

    holder = subprocess.Popen(
        [os.path.expanduser(options.guest), " ".join(as_gamer) + " python3 -c \"import time; f = open('" + f"{mount}/{save}/open.gci" + f"', 'wb'); f.write(b'held'); f.flush(); time.sleep({options.write_back + 8})\""]
    )
    time.sleep(options.write_back + 5)
    held_back = not (tree / save / "open.gci").exists()
    holder.wait()
    case("a file that stays open is not uploaded until it is closed", held_back and server_has(f"{save}/open.gci", b"held"))

    admin("faults", {"offline": True})
    guest_python(f"open(MOUNT + '/{save}/offline.gci', 'wb').write(b'written offline')")
    time.sleep(options.write_back + 6)
    still_readable = guest_python(f"print(open(MOUNT + '/{save}/offline.gci', 'rb').read().decode())") == "written offline"
    admin("faults", {"offline": False})
    began = time.time()
    arrived = server_has(f"{save}/offline.gci", b"written offline", within=180)
    case("a save written while the server is away uploads when it returns", still_readable and arrived, f"{time.time() - began:.0f} s after the server returned")

    admin("faults", {"fail_puts": 2})
    guest_python(f"open(MOUNT + '/{save}/retry.gci', 'wb').write(b'retried')")
    case("a failed upload is tried again", server_has(f"{save}/retry.gci", b"retried", within=180))

    admin("faults", {"offline": True})
    guest_python(f"open(MOUNT + '/{save}/restart.gci', 'wb').write(b'kept across a restart')")
    guest(*as_gamer, "systemctl", "--user", "kill", "--signal=KILL", f"gamer-rclone-{session_id}.service")
    time.sleep(8)
    admin("faults", {"offline": False})
    back = guest(*as_gamer, "systemctl", "--user", "is-active", f"gamer-rclone-{session_id}.service", check=False).stdout.strip()
    case("rclone killed with an upload waiting: systemd starts it again and the save uploads", server_has(f"{save}/restart.gci", b"kept across a restart", within=180), f"unit is {back}")

    guest_python(f"open(MOUNT + '/{save}/flush.gci', 'wb').write(b'flushed'); open(MOUNT + '/outputs/captures/shot.png', 'wb').write(b'png')")
    began = time.time()
    code, result = procedure("flush", {"timeout_seconds": 60})
    case("flush uploads at once", code == 0 and (tree / save / "flush.gci").exists() and (tree / "outputs/captures/shot.png").exists() and time.time() - began < options.write_back + 20, f"{time.time() - began:.1f} s {json.dumps(result)}")
    code, result = procedure("flush", {"timeout_seconds": 60})
    case("a second flush has nothing to do", code == 0 and result.get("files") == 0, json.dumps(result))

    admin("faults", {"offline": True})
    guest_python(f"open(MOUNT + '/{save}/last.gci', 'wb').write(b'last save')")
    code, result = procedure("flush", {"timeout_seconds": 8})
    case("flush fails while the server is away", code != 0 and result.get("status") == "failed", json.dumps(result))
    code, result = procedure("unmount", {})
    kept = guest("test", "-d", f"{state}/sessions/{session_id}/cache", check=False).returncode == 0
    case("unmount refuses while a save is waiting", code != 0 and kept, json.dumps(result))
    admin("faults", {"offline": False})
    code, result = procedure("flush", {"timeout_seconds": 180})
    case("flush succeeds when the server is back", code == 0 and server_has(f"{save}/last.gci", b"last save", within=1), json.dumps(result))
    code, result = procedure("unmount", {})
    gone = guest("test", "-e", f"{state}/sessions/{session_id}", check=False).returncode != 0
    mounted = guest("sh", "-c", f"grep -c {session_id} /proc/mounts", check=False).stdout.strip()
    case("unmount removes the session", code == 0 and gone and mounted == "0", json.dumps(result))
finally:
    mock.terminate()

if not failures:
    shutil.rmtree(tree)
    complete()
print(f"{len(failures)} failed" if failures else "all passed")
sys.exit(1 if failures else 0)
