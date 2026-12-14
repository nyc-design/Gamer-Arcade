# /// script
# requires-python = ">=3.12"
# ///
"""action: does one thing in the running session that the user asked for from the app.

Parameters: `action`, and for some actions more:

- `screenshot`: saves a PNG of the stream's picture.
- `save_replay`: saves what the replay buffer holds as a video. `apply` must have started it.
- `shortcut`: presses a key in the emulator's window. `keys` is Hyprland's form, such as
  `"SHIFT, F1"`, and `window` selects the window, such as `"class:dolphin-emu"`.

A file an action makes goes into `/outputs/captures/` on the session mount, which uploads it. The
result names it as `file`, relative to the mount.
"""

import shutil

from gamer_lib import *

values, current = parameters(), session()
environment = display_environment()
captures = current.mount / "outputs" / "captures"
replays = current.work / "replays"
stamp = time.strftime("%Y%m%d-%H%M%S")


def desktop(*command: str) -> subprocess.CompletedProcess:
    return subprocess.run(command, env=environment, capture_output=True, text=True)


def hand_over(local_file: Path) -> str:
    """Moves `local_file` into the captures folder of the mount and returns its path relative to the mount."""
    captures.mkdir(parents=True, exist_ok=True)
    shutil.move(local_file, captures / local_file.name)
    return str((captures / local_file.name).relative_to(current.mount))


action = values["action"]
if action == "screenshot":
    monitors = json.loads(desktop("hyprctl", "-j", "monitors").stdout or "[]")
    output = next((monitor["name"] for monitor in monitors if monitor["name"].startswith("PF-")), None)
    if output is None:
        fail("no client is connected, so there is no picture to capture")
    shot = current.work / f"screenshot-{stamp}.png"
    taken = desktop("grim", "-o", output, str(shot))
    if taken.returncode != 0:
        fail("the screenshot failed", detail=taken.stderr[-500:])
    mark("result", status="done", file=hand_over(shot))
elif action == "save_replay":
    before = set(replays.glob("replay-*.mp4"))
    signalled = systemctl("kill", "--kill-whom=main", "--signal=USR1", f"gamer-replay-{current.session_id}.service", check=False)
    if signalled.returncode != 0:
        fail("the replay buffer is not running", detail=signalled.stderr[-500:])
    if not wait_until(lambda: set(replays.glob("replay-*.mp4")) - before, 20):
        fail("the replay buffer did not write a file")
    mark("result", status="done", file=hand_over((set(replays.glob("replay-*.mp4")) - before).pop()))
elif action == "shortcut":
    pressed = desktop("hyprctl", "dispatch", "sendshortcut", f"{values['keys']}, {values['window']}")
    if pressed.returncode != 0 or "ok" not in pressed.stdout:
        fail("the key was not pressed", detail=(pressed.stdout + pressed.stderr)[-500:])
    mark("result", status="done")
else:
    fail(f"unknown action {action!r}")
