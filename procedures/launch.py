# /// script
# requires-python = ">=3.12"
# ///
"""launch: starts the session's emulator and waits for it to exit.

Parameters: `argv`, the command as a list; `environment`, extra variables; `directory`, where it
starts (default: the session's work folder). Each of these may hold the placeholders {mount},
{work} and {package:<sha256>}, which names a package that the cache procedure stored: the
extracted folder, or the file itself.

`appearance` turns on the session's shader pass in the emulator: `preset`, the path of a .slangp
file, and optionally `source_resolution`, such as "320x240", the size of one screen of the system.
For an emulator that presents with Vulkan, the image's Vulkan shader layer draws the preset over
each screen of the game's picture before the emulator composes its window. For an emulator that
presents with OpenGL, such as mGBA or melonDS, add `opengl: true`: the image's OpenGL shader hook
is then preloaded into the emulator and does the same. The `apply` procedure can
change the appearance during play only when the emulator was launched with one, because the
control socket is opened only then.

Nothing here places a window. The image's `gamer-screens` service makes a window that opens alone
on a screen fullscreen, and the user places any other window with the `place_window` action.

The emulator's process ID is written to `{work}/emulator.json`, where the `stop` procedure reads it.

The script keeps running while the emulator runs. Stopping the session cancels this command, and
systemd then ends the emulator with the script, because both are in the command's unit.
"""

from gamer_lib import *

# IMPLEMENTED: check_launch_exit
def check_launch_exit(exit_code: int, started: float) -> None:
    """Report a failed game even if its wrapper succeeded. `exit_code` comes from the wrapper and `started` limits the journal search to this launch."""
    # Report a direct crash without depending on the system journal.
    if exit_code < 0:
        fail("the game was terminated by a signal", exit_code=exit_code, signal=-exit_code)

    # Match only crash reports from this command's service in this boot. Never forward journal text.
    command = os.environ.get("GAMER_COMMAND_ID")
    if not command:
        return
    unit_field = "COREDUMP_USER_UNIT" if os.geteuid() else "COREDUMP_UNIT"
    query = ["journalctl", "--boot", "--no-pager", "--quiet", "--output=json", "--output-fields=COREDUMP_SIGNAL",
             "--lines=1", f"--since=@{started:.6f}", "MESSAGE_ID=fc2e22bc6ee647b6b90729ab34a250b1",
             f"{unit_field}=gamer-{command}.service"]

    # Allow bounded time for the crash report to arrive after the wrapper exits. Keep an unavailable check distinct from a clean exit.
    deadline = time.monotonic() + 1
    try:
        while True:
            report = run(*query, timeout=2)
            if report.stdout.strip():
                signal = int(json.loads(report.stdout)["COREDUMP_SIGNAL"])
                fail("a process in the game launch crashed", signal=signal, exit_code=exit_code)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return
            time.sleep(min(remaining, 0.25))
    except (OSError, subprocess.SubprocessError, KeyError, TypeError, ValueError):
        fail("could not verify the game exit in the journal", exit_code=exit_code)


values, current = parameters(), desktop_session()

# The preloaded library that draws the appearance in an emulator that presents with OpenGL (opengl-shader/).
OPENGL_SHADER_HOOK = "/usr/lib/gamer/libgamer_opengl_shader.so"


environment = display_environment()
environment.update({name: fill(current, value) for name, value in values.get("environment", {}).items()})

# Only the VM's successful Zink probe authorizes replacing bundled Mesa with the image's drivers.
mesa_provider = Path("/usr/lib/gamer/mesa")
if mesa_provider.is_dir() and "SHARUN_MESA_PATH" not in environment:
    try:
        driver = Path("/run/gamer/opengl-driver").read_bytes().strip()
    except OSError:
        driver = None
    if driver == b"zink":
        environment["SHARUN_MESA_PATH"] = str(mesa_provider)

appearance = values.get("appearance")
if appearance:
    environment["GAMER_SHADER_PRESET"] = fill(current, appearance["preset"])
    if appearance.get("source_resolution"):
        environment["GAMER_SHADER_SOURCE_RES"] = appearance["source_resolution"]
    if appearance.get("opengl"):
        # The hook goes last, so a library that the launch already preloads stays first.
        environment["LD_PRELOAD"] = " ".join(filter(None, [environment.get("LD_PRELOAD"), OPENGL_SHADER_HOOK]))
        # An AppImage packaged with sharun drops LD_PRELOAD unless this is set. Other programs ignore it.
        environment["SHARUN_ALLOW_LD_PRELOAD"] = "1"
    else:
        environment["ENABLE_GAMER_VULKAN_SHADER"] = "1"

mark("progress", stage="launching")
started = time.time()
try:
    emulator = subprocess.Popen([fill(current, part) for part in values["argv"]], cwd=fill(current, values.get("directory", "{work}")), env=environment)
except OSError as error:
    fail(f"the emulator could not be started: {error}")
(current.work / "emulator.json").write_text(json.dumps({"pid": emulator.pid}))
mark("progress", stage="running", pid=emulator.pid)

try:
    exit_code = emulator.wait()
finally:
    (current.work / "emulator.json").unlink(missing_ok=True)
check_launch_exit(exit_code, started)
mark("result", status="exited", exit_code=exit_code)
