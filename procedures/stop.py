# /// script
# requires-python = ">=3.12"
# ///
"""stop: asks the session's emulator to close, so that it can write its saves, and waits for it.

It closes the emulator's windows the way a user would, which is the only request to quit that
every emulator understands. Parameter: `timeout_seconds`, how long to wait (default 20).

The result is `exited` when the emulator ended, or when none was running, and `running` when it
is still there after the wait. In both cases the backend then cancels the `launch` command, which
ends whatever is left.
"""

from gamer_lib import *

values, current = parameters(), session()

try:
    emulator_pid = json.loads((current.work / "emulator.json").read_text())["pid"]
except (OSError, ValueError, KeyError):
    emulator_pid = None


def emulator_runs() -> bool:
    return emulator_pid is not None and Path(f"/proc/{emulator_pid}").exists()


if emulator_runs():
    # A hung compositor must not delay cancellation beyond the game's stop deadline.
    deadline = time.monotonic() + values.get("timeout_seconds", 20)
    try:
        for window in windows(timeout=max(0, deadline - time.monotonic())):
            if descends_from(window["pid"], emulator_pid):
                try:
                    hyprland(f"return hl.dispatch(hl.dsp.window.close({{window='address:{window['address']}'}}))",
                             timeout=max(0, deadline - time.monotonic()))
                except RuntimeError as error:
                    mark("progress", stage="not_closed", window=window["title"], detail=str(error))
    except (subprocess.TimeoutExpired, OSError, ValueError):
        mark("progress", stage="not_closed", detail="the compositor did not respond")
    wait_until(lambda: not emulator_runs(), max(0, deadline - time.monotonic()))

mark("result", status="running" if emulator_runs() else "exited")
