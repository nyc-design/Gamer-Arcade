# /// script
# requires-python = ">=3.12"
# ///
"""apply: makes the running session use its controller mapping, hotkeys and replay buffer.

Runs once after `stream`, and again whenever the user changes one of them during play. A parameter
that is absent leaves that part as it is. Parameters:

- `pad`: the mapping for the pad broker (`image/rootfs/usr/lib/gamer/gamer-pad-broker` describes
  the format). `{}` passes every pad through unchanged. The game's pad stays plugged in.
- `replay_seconds`: how many seconds the replay buffer holds. 0 stops it.
"""

from gamer_lib import *

values, current = parameters(), session()
replay_unit = f"gamer-replay-{current.session_id}.service"

if "pad" in values:
    mapping_file = Path("/run/gamer/pad.json")
    mapping_file.write_text(json.dumps(values["pad"]))
    # The broker is a system service, because it hides Punktfunk's pads from the game's user.
    reloaded = run("sudo", "systemctl", "reload", "gamer-pad-broker.service", check=False)
    if reloaded.returncode != 0:
        fail("the pad broker did not take the mapping", detail=reloaded.stderr[-500:])

if "replay_seconds" in values:
    systemctl("stop", replay_unit, check=False)
    if values["replay_seconds"] > 0:
        environment = display_environment()
        started = run(
            "systemd-run", "--user", "--unit", replay_unit, "--slice", current.slice, "--collect",
            "-p", "Restart=always", "-p", "RestartSec=2",
            *[f"--setenv={name}={environment[name]}" for name in ("WAYLAND_DISPLAY", "HYPRLAND_INSTANCE_SIGNATURE") if name in environment],
            "/usr/lib/gamer/gamer-replay", "--saved", current.work / "replays", "--seconds", values["replay_seconds"],
            check=False,
        )
        if started.returncode != 0:
            fail("the replay buffer did not start", detail=started.stderr[-500:])

mark("result", status="applied")
