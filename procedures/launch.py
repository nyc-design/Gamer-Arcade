# /// script
# requires-python = ">=3.12"
# ///
"""launch: starts the session's emulator and waits for it to exit.

Parameters: `argv`, the command as a list; `environment`, extra variables; `directory`, where it
starts (default: the session's work folder). Each of these may hold the placeholders {mount},
{work} and {package:<sha256>}, which names a package that the cache procedure stored: the
extracted folder, or the file itself.

The script keeps running while the emulator runs. Stopping the session cancels this command, and
systemd then ends the emulator with the script, because both are in the command's unit.
"""

import re

from gamer_lib import *

values, current = parameters(), session()
store = Path(os.environ.get("GAMER_STATE_DIR", "/var/lib/gamer")) / "packages"


def package_path(match: re.Match) -> str:
    folder = store / match.group(1)
    if not (folder / ".complete").exists():
        fail(f"package {match.group(1)} is not in the package store")
    if (folder / "content").is_dir():
        return str(folder / "content")
    return str(next(file for file in folder.iterdir() if file.name != ".complete"))


def fill(text: str) -> str:
    text = text.replace("{mount}", str(current.mount)).replace("{work}", str(current.work))
    return re.sub(r"\{package:([0-9a-f]{64})\}", package_path, text)


environment = dict(os.environ)
runtime_folder = Path(environment.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
# The compositor's sockets are found here, because a systemd unit does not inherit them.
displays = sorted(file.name for file in runtime_folder.glob("wayland-[0-9]*") if not file.name.endswith(".lock"))
if displays:
    environment.setdefault("WAYLAND_DISPLAY", displays[0])
instances = sorted((runtime_folder / "hypr").glob("*"), key=lambda folder: folder.stat().st_mtime) if (runtime_folder / "hypr").is_dir() else []
if instances:
    environment.setdefault("HYPRLAND_INSTANCE_SIGNATURE", instances[-1].name)
environment.update({name: fill(value) for name, value in values.get("environment", {}).items()})

mark("progress", stage="launching")
try:
    emulator = subprocess.Popen([fill(part) for part in values["argv"]], cwd=fill(values.get("directory", "{work}")), env=environment)
except OSError as error:
    fail(f"the emulator could not be started: {error}")
mark("progress", stage="running", pid=emulator.pid)
exit_code = emulator.wait()
mark("result", status="exited", exit_code=exit_code)
