# /// script
# requires-python = ">=3.12"
# ///
"""launch: starts the session's emulator and waits for it to exit.

Parameters: `argv`, the command as a list; `environment`, extra variables; `directory`, where it
starts (default: the session's work folder). Each of these may hold the placeholders {mount},
{work} and {package:<sha256>}, which names a package that the cache procedure stored: the
extracted folder, or the file itself.

`appearance` turns on the session's shader pass (vkSlang) in the emulator: `preset`, the path of a
.slangp file, and optionally `source_resolution`, such as "320x240", the size of the game's own
picture. The `apply` procedure can change the appearance during play only when the emulator was
launched with one, because vkSlang opens its control socket only then.

The script keeps running while the emulator runs. Stopping the session cancels this command, and
systemd then ends the emulator with the script, because both are in the command's unit.
"""

from gamer_lib import *

values, current = parameters(), session()


environment = display_environment()
environment.update({name: fill(current, value) for name, value in values.get("environment", {}).items()})

appearance = values.get("appearance")
if appearance:
    environment.update({"ENABLE_VKSLANG": "1", "VKSLANG_PRESET": fill(current, appearance["preset"])})
    if appearance.get("source_resolution"):
        environment["VKSLANG_SOURCE_RES"] = appearance["source_resolution"]

mark("progress", stage="launching")
try:
    emulator = subprocess.Popen([fill(current, part) for part in values["argv"]], cwd=fill(current, values.get("directory", "{work}")), env=environment)
except OSError as error:
    fail(f"the emulator could not be started: {error}")
mark("progress", stage="running", pid=emulator.pid)
exit_code = emulator.wait()
mark("result", status="exited", exit_code=exit_code)
