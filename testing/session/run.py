"""Session test: one whole session on this machine, driven only through the mock backend.

Starts the mock backend and the mock WebDAV here, enrolls a fresh Arcade Agent, and queues boot,
mount, cache, configure, stream, launch, flush, unmount and shutdown. The "emulator" is a shell
script from a package on the WebDAV that writes a save. The agent is killed and started again
while the emulator runs, and a second session must find the first session's save.

    python3 testing/session/run.py --agent agent/target/release/gamer-arcade-agent \
        --redis redis://127.0.0.1:6399 --runtime-dir <runtime> --image-dir <image>

Needs uv, ssh and a Redis server. Prints one line per step and exits 1 when a step fails.
"""

import argparse
import hashlib
import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
from pathlib import Path

arguments = argparse.ArgumentParser()
arguments.add_argument("--agent", required=True)
arguments.add_argument("--redis", default="redis://127.0.0.1:6379")
arguments.add_argument("--runtime-dir")
arguments.add_argument("--image-dir")
arguments.add_argument("--manifest", help="a release manifest file; boot downloads what it lists in place of --image-dir or --runtime-dir")
arguments.add_argument("--guest-host", default="10.0.2.2", help="how the environment reaches this machine")
arguments.add_argument("--backend-port", type=int, default=8780)
arguments.add_argument("--webdav-port", type=int, default=8791)
arguments.add_argument("--keep", action="store_true", help="leave the environment running at the end")
arguments.add_argument("--probe", help="path of punktfunk-probe; adds a session that streams vkcube to it and reports the frames received")
arguments.add_argument("--emulator", help="with --probe: an emulator AppImage to stream in place of vkcube; it is served from the WebDAV")
arguments.add_argument("--game", help="with --emulator: the game file to start")
arguments.add_argument("--probe-mode", default="2400x1504x165")
arguments.add_argument("--probe-seconds", type=int, default=30)
options = arguments.parse_args()

repository = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(repository / 'testing'))
from host_storage import MIN_FREE, watch
from storage.recover import finish_trial
backend = f"http://127.0.0.1:{options.backend_port}"
arcade = "arcade-test"
failures: list[str] = []
processes: list[subprocess.Popen] = []


windows = os.name == "nt"
# `uv run` starts each mock server as a child, so each gets a group that can be ended as a whole.
own_group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if windows else {"start_new_session": True}


def end_tree(pid: int) -> None:
    """Ends process `pid` and the processes it started. Does nothing when it is already gone."""
    if windows:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True)
        return
    try:
        os.killpg(pid, signal.SIGKILL) if os.getpgid(pid) == pid else os.kill(pid, signal.SIGKILL)
    except OSError:
        pass


def call(path: str, body: dict | None = None):
    request = urllib.request.Request(backend + path, data=json.dumps(body).encode() if body is not None else None, headers={"content-type": "application/json"})
    return json.load(urllib.request.urlopen(request))


def step(name: str, passed: bool, detail: str = "") -> bool:
    print(f"{'PASS' if passed else 'FAIL'}  {name}{'  ' + detail if detail else ''}", flush=True)
    if not passed:
        failures.append(name)
    return passed


def queue(kind: str, session: str | None = None, depends_on: list[str] | None = None, parameters: dict | None = None, **more) -> str:
    return call("/admin/commands", {"arcade_id": arcade, "kind": kind, "procedure": f"{kind}@1", "runs_on": "host" if kind in ("boot", "shutdown") else "environment", "session_id": session, "depends_on": depends_on or [], "parameters": parameters or {}, **more})["command_id"]


def wait_for(command_id: str, timeout: float, until=lambda record: record["finished"] is not None) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        record = call(f"/admin/commands/{command_id}")
        if until(record):
            return record
        time.sleep(1)
    return call(f"/admin/commands/{command_id}")


def result_of(record: dict) -> dict:
    results = [marker["data"] for marker in record["markers"] if marker["kind"] == "result"]
    return results[-1] if results else {}


def finished_as(name: str, command_id: str, status: str, timeout: float = 120) -> dict:
    record = wait_for(command_id, timeout)
    detail = json.dumps(result_of(record)) if record["status"] == status else json.dumps({"status": record["status"], "finished": record["finished"], "result": result_of(record)})[:900]
    if not step(name, record["status"] == status and record["finished_reports"] == 1, detail):
        raise SystemExit(1)  # the later steps depend on this one
    return record


def start_agent() -> subprocess.Popen:
    agent = subprocess.Popen([options.agent, "--state-dir", str(state), "run"], stdout=agent_log, stderr=agent_log)
    processes.append(agent)
    return agent


def start_session(session: str, after: list[str], emulator_arguments: list[str]) -> dict:
    """Queues the start commands of one session and returns their command IDs by kind."""
    ids = {}
    ids["mount"] = queue("mount", session, after, {"webdav_url": f"http://{options.guest_host}:{options.webdav_port}", "synced_folders": ["/users/dolphin/GC", "/outputs/captures"], "write_back_seconds": 300}, secrets={"webdav_token": "test-token"})
    ids["cache"] = queue("cache", session, [ids["mount"]], {"packages": [{"path": "/emulators/test/1/emulator.tar", "sha256": package_sha256, "extract": True}]})
    ids["configure"] = queue("configure", session, [ids["cache"]], {"files": [{"from": "/configs/dolphin/Dolphin.ini", "to": "/users/dolphin/Config/Dolphin.ini"}]})
    ids["stream"] = queue("stream", session, [ids["configure"]])
    ids["launch"] = queue("launch", session, [ids["stream"]], {"argv": ["sh", f"{{package:{package_sha256}}}/emulator.sh", "{mount}/users/dolphin", *emulator_arguments]})
    return ids


def end_session(session: str, after: list[str]) -> dict:
    ids = {"flush": queue("flush", session, after, {"timeout_seconds": 120})}
    ids["unmount"] = queue("unmount", session, [ids["flush"]])
    return ids


# --- the session's tree on the server, with a package that stands in for an emulator ---
state = Path(tempfile.mkdtemp(prefix="gamer-agent-"))
watch(state.parent, 'session', state / 'data.img')
if not sys.platform.startswith('linux') and shutil.disk_usage(state).free < MIN_FREE:
    sys.exit('Need at least 32 GiB free on the guest state volume.')
tree = Path(tempfile.mkdtemp(prefix="gamer-webdav-"))
for folder in ("emulators/test/1", "configs/dolphin", "users/dolphin/GC", "users/dolphin/Config", "outputs/captures"):
    (tree / folder).mkdir(parents=True)
(tree / "configs/dolphin/Dolphin.ini").write_text("[Core]\nfrom = server\n")
emulator = b"""#!/bin/sh
# Stands in for an emulator: reads its config, shows the save it found, writes a save, then runs until stopped.
grep -q 'from = server' "$1/Config/Dolphin.ini" || exit 3
echo "found save: $(cat "$1/GC/save.gci" 2>/dev/null)"
echo "$2" > "$1/GC/save.gci"
echo changed >> "$1/Config/Dolphin.ini"
echo shader > "$1/shader.cache"
echo "save written"
exec sleep 100000
"""
archive = io.BytesIO()
with tarfile.open(fileobj=archive, mode="w") as tar:
    entry = tarfile.TarInfo("emulator.sh")
    entry.size, entry.mode = len(emulator), 0o755
    tar.addfile(entry, io.BytesIO(emulator))
(tree / "emulators/test/1/emulator.tar").write_bytes(archive.getvalue())
package_sha256 = hashlib.sha256(archive.getvalue()).hexdigest()

subprocess.run([sys.executable, str(repository / "procedures/build.py")], check=True, capture_output=True)
agent_log = (state / "agent.log").open("wb")
try:
    processes.append(subprocess.Popen(["uv", "run", str(repository / "testing/mock_backend/server.py"), "--redis", options.redis, "--port", str(options.backend_port)], stdout=subprocess.DEVNULL, **own_group))
    processes.append(subprocess.Popen(["uv", "run", str(repository / "testing/mock_webdav/server.py"), "--root", str(tree), "--port", str(options.webdav_port), "--synced", "/users/dolphin/GC", "--synced", "/outputs"], stdout=subprocess.DEVNULL, **own_group))
    for _ in range(120):
        try:
            code = call("/admin/codes", {"arcade_id": arcade})["code"]
            break
        except OSError:
            time.sleep(0.5)

    (state / "config.json").write_text(json.dumps({"test_keys": {"test-1": (repository / "testing/keys/test-1.pub").read_text().strip()}}))
    enrolled = subprocess.run([options.agent, "--state-dir", str(state), "enroll", "--backend", backend, "--code", code, "--name", "session test"], capture_output=True, text=True)
    step("enroll with a one-time code", enrolled.returncode == 0, enrolled.stderr[-300:])
    agent = start_agent()
    online = False
    for _ in range(20):
        online = call(f"/admin/online/{arcade}")["online"]
        if online:
            break
        time.sleep(0.5)
    step("the arcade is online once the agent subscribed", online)

    boot_parameters = {name: value for name, value in (("runtime_dir", options.runtime_dir), ("image_dir", options.image_dir)) if value}
    boot_parameters['local_stream_only'] = True
    if options.manifest:
        manifest = Path(options.manifest).resolve()
        boot_parameters.update(manifest_url=manifest.as_uri(), manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest())
    boot = queue("boot", parameters=boot_parameters)
    first = start_session("s1", [boot], ["first"])
    finished_as("boot", boot, "succeeded", timeout=1800 if options.manifest else 300)
    for kind in ("mount", "cache", "configure", "stream"):
        finished_as(kind, first[kind], "succeeded", timeout=180)
    running = wait_for(first["launch"], 60, until=lambda record: any(marker["data"].get("stage") == "running" for marker in record["markers"]))
    step("launch reports the emulator as running", running["status"] == "claimed" and any(marker["data"].get("stage") == "running" for marker in running["markers"]), json.dumps(running["markers"])[:300])

    # The agent dies while the emulator runs. The emulator must go on, and the new agent must follow it.
    agent.kill()
    agent.wait()
    time.sleep(3)
    agent = start_agent()
    time.sleep(5)
    after_restart = call(f"/admin/commands/{first['launch']}")
    step("the emulator outlives an agent restart", after_restart["status"] == "claimed", after_restart["status"])
    # The agent's connections into the environment are cut. The emulator must go on, and the
    # cancellation further down only works if the agent connected again.
    subprocess.run(["taskkill", "/F", "/IM", "ssh.exe"] if windows else ["pkill", "-f", "ssh .*gamer@127.0.0.1"], capture_output=True)
    time.sleep(8)
    after_drop = call(f"/admin/commands/{first['launch']}")
    step("the emulator outlives a dropped connection", after_drop["status"] == "claimed", json.dumps(after_drop["finished"])[:300])
    step("a save waits on the arcade during play", not (tree / "users/dolphin/GC/save.gci").exists())

    call(f"/admin/commands/{first['launch']}/cancel", {})
    finished_as("stopping the session cancels launch", first["launch"], "cancelled", timeout=60)
    ending = end_session("s1", [])
    finished_as("flush", ending["flush"], "succeeded", timeout=180)
    saved = (tree / "users/dolphin/GC/save.gci").read_text().strip() if (tree / "users/dolphin/GC/save.gci").exists() else None
    step("the save reached the server", saved == "first", str(saved))
    finished_as("unmount", ending["unmount"], "succeeded")
    leaked = sorted(str(path.relative_to(tree)) for path in tree.rglob("*") if path.is_file() and path.name in ("shader.cache",)) + ([] if (tree / "configs/dolphin/Dolphin.ini").read_text().count("changed") == 0 else ["Dolphin.ini changed on the server"])
    step("nothing but the save reached the server", leaked == [], str(leaked))

    second = start_session("s2", [], ["second"])
    running = wait_for(second["launch"], 240, until=lambda record: any(marker["data"].get("stage") == "running" for marker in record["markers"]) or record["finished"] is not None)
    step("a second session starts on the running environment", running["status"] == "claimed", json.dumps(running["finished"])[:400])
    time.sleep(3)
    call(f"/admin/commands/{second['launch']}/cancel", {})
    stopped = finished_as("second session stops", second["launch"], "cancelled", timeout=60)
    step("the second session found the first session's save", "found save: first" in (stopped["finished"] or {}).get("log_tail", ""), (stopped["finished"] or {}).get("log_tail", "")[-200:])
    ending = end_session("s2", [])
    finished_as("second flush", ending["flush"], "succeeded", timeout=180)
    finished_as("second unmount", ending["unmount"], "succeeded")
    if options.probe:
        # A real client: pair with the PIN that the stream procedure returned, connect, and only
        # then launch, as a player would. vkcube draws a new frame for every refresh.
        third = {"mount": queue("mount", "s3", [], {"webdav_url": f"http://{options.guest_host}:{options.webdav_port}", "synced_folders": ["/users/dolphin/GC"]}, secrets={"webdav_token": "test-token"})}
        third["stream"] = queue("stream", "s3", [third["mount"]])
        stream = finished_as("stream for a real client", third["stream"], "succeeded", timeout=120)
        address = f"{result_of(wait_for(boot, 1))['stream_address']}:{result_of(stream)['port']}"
        paired = subprocess.run([options.probe, "--connect", address, "--pair", "-"], input=result_of(stream)["pin"], capture_output=True, text=True, timeout=60)
        fingerprint = next((word for word in (paired.stdout + paired.stderr).split() if len(word) == 64 and all(character in "0123456789abcdef" for character in word)), None)
        if step("the client pairs with the PIN from the stream procedure", fingerprint is not None, (paired.stdout + paired.stderr)[-300:]):
            probe_log = (state / "probe.log").open("w")
            probe = subprocess.Popen([options.probe, "--connect", address, "--pin", fingerprint, "--mode", options.probe_mode, "--codec", "hevc", "--seconds", str(options.probe_seconds), "--out", str(state / "probe.hevc")], stdout=probe_log, stderr=subprocess.STDOUT, env={**os.environ, "NO_COLOR": "1"})
            time.sleep(6)
            launch_parameters = {"argv": ["vkcube", "--wsi", "wayland"]}
            if options.emulator:
                # The emulator's user folder is the session's own tree, so it creates its folders
                # there itself and its save folder is already the synced one. Nothing is moved.
                emulator_sha256 = hashlib.sha256(Path(options.emulator).read_bytes()).hexdigest()
                (tree / "emulators/dolphin/dev").mkdir(parents=True)
                (tree / "games/test").mkdir(parents=True)
                shutil.copy(options.emulator, tree / "emulators/dolphin/dev/Dolphin.AppImage")
                shutil.copy(options.game, tree / "games/test" / Path(options.game).name)
                finished_as("cache the emulator AppImage", queue("cache", "s3", [], {"packages": [{"path": "/emulators/dolphin/dev/Dolphin.AppImage", "sha256": emulator_sha256, "executable": True}]}), "succeeded", timeout=300)
                launch_parameters = {
                    "argv": [f"{{package:{emulator_sha256}}}", "--batch", "--exec", "{mount}/games/test/" + Path(options.game).name, "--user", "{mount}/users/dolphin", "--video_backend", "Vulkan"],
                    "environment": {"APPIMAGE_EXTRACT_AND_RUN": "1", "QT_QPA_PLATFORM": "wayland;xcb"},
                }
            third["launch"] = queue("launch", "s3", [], launch_parameters)
            probe.wait(timeout=options.probe_seconds + 60)
            summary = [line.split(") ", 1)[-1].strip() for line in (state / "probe.log").read_text(errors="replace").splitlines() if "stream complete" in line or "latency split" in line]
            frames = next((int(word.split("=")[1]) for line in summary for word in line.split() if word.startswith("frames=")), 0)
            if options.emulator:
                still_running = call(f"/admin/commands/{third['launch']}")
                step("the emulator is still running when the stream ends", still_running["status"] == "claimed", json.dumps(still_running["finished"])[:900])
            step("the program launched by the agent streams to the client", frames > options.probe_seconds * 30, f"{frames / options.probe_seconds:.0f} frames a second over the whole run; " + " | ".join(summary)[:500])
            call(f"/admin/commands/{third['launch']}/cancel", {})
            finished_as("the streamed program stops", third["launch"], "cancelled", timeout=60)
        finished_as("third flush", queue("flush", "s3", [], {"timeout_seconds": 120}), "succeeded", timeout=180)
        if options.emulator:
            print("on the server under /users/dolphin: " + ", ".join(sorted(str(path.relative_to(tree / "users/dolphin")) for path in (tree / "users/dolphin").rglob("*") if path.is_file())), flush=True)
        finished_as("third unmount", queue("unmount", "s3"), "succeeded")
    if not options.keep:
        finished_as("shutdown", queue("shutdown"), "succeeded", timeout=120)
finally:
    for process in processes:
        end_tree(process.pid)
    descriptor = state / "environment.json"
    if descriptor.exists() and not options.keep:
        # A failed run leaves the virtual machine behind; end it so the next run starts clean.
        end_tree(json.loads(descriptor.read_text())["pid"])
    agent_log.close()
    print(f"agent log: {state / 'agent.log'}")
    print(f"mock files: {tree}")

# Reaching this point proves the expected flush, unmount and shutdown replies were received.
if not options.keep and not failures:
    finish_trial(state, arcade)
    shutil.rmtree(tree)

print(f"{len(failures)} failed" if failures else "all passed")
sys.exit(1 if failures else 0)
