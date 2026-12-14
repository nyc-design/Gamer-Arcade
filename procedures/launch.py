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
launched with one, because vkSlang opens its control socket only then. vkSlang sees only a program
that draws with Vulkan. For an emulator that draws with OpenGL, such as mGBA or melonDS, add
`opengl: true`: the emulator's OpenGL then runs on Mesa's Zink driver, which draws with Vulkan.

The emulator's first window is made fullscreen on the screen it opens on. `fullscreen: false`
leaves it alone, for an emulator that goes fullscreen by itself. Nothing here knows which window
is which: a further window is placed by the image's `gamer-screens` service, or by the user with
the `place_window` action.

The emulator's process ID is written to `{work}/emulator.json`, where the `stop` procedure reads it.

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
    if appearance.get("opengl"):
        # The first two select Zink for EGL and GLX; the third keeps GLX on Mesa's library.
        environment.update({"MESA_LOADER_DRIVER_OVERRIDE": "zink", "GALLIUM_DRIVER": "zink", "__GLX_VENDOR_LIBRARY_NAME": "mesa"})

mark("progress", stage="launching")
try:
    emulator = subprocess.Popen([fill(current, part) for part in values["argv"]], cwd=fill(current, values.get("directory", "{work}")), env=environment)
except OSError as error:
    fail(f"the emulator could not be started: {error}")
(current.work / "emulator.json").write_text(json.dumps({"pid": emulator.pid}))
mark("progress", stage="running", pid=emulator.pid)

# Make the emulator's first window fill the client's output. Without this it is tiled with gaps.
if values.get("fullscreen", True):
    deadline = time.monotonic() + 30
    while emulator.poll() is None and time.monotonic() < deadline:
        match = next((window for window in windows() if descends_from(window["pid"], emulator.pid)), None)
        if match:
            try:
                hyprland(f"return hl.dispatch(hl.dsp.window.fullscreen({{window='address:{match['address']}', mode='fullscreen', action='set'}}))")
                mark("progress", stage="placed", window=match["title"])
            except RuntimeError as error:
                mark("progress", stage="not_placed", detail=str(error))
            break
        time.sleep(0.5)
exit_code = emulator.wait()
mark("result", status="exited", exit_code=exit_code)
