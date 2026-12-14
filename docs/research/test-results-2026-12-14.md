# Test results, 2026-12-14

This page records the deferred tasks from [deferred-tasks.md](deferred-tasks.md) that were run on 2026-12-14. For each task it says what ran, the numbers, and what is still untested. No code was changed for these runs. The helper scripts used live on the test machines, outside the repository, and are described here so a run can be repeated.

## The image under test

Every run used the release `gamer-image-8`. The "Gamer guest image" workflow built it from commit ce217d8 (the merge of pull request 10), which is the last commit that touched `image/`. Later commits up to c685cee changed only procedures, scripts and documents, so `gamer-image-8` is the image for current main. The arm64 files were downloaded to the Mac and matched the SHA-256 list in the release. The procedures came from c685cee.

## A16. Screens, stop and sound with real devices (Mac)

Mac: M4, 16 GB, runtime `~/gamer-build/rt-ringq`, guest booted with `scripts/research/mac-guest/image-boot.sh` from `~/gamer-build/img8`. Steps 1 to 4 ran the procedures by hand in the guest as the user `gamer`. Step 5 ran through the agent.

A "device" here is one `punktfunk-probe` on the Mac with its own identity: each probe gets its own `PUNKTFUNK_CONFIG_DIR`, so Punktfunk treats them as two clients and gives each its own screen. Device 0 asked for 2400x1504 at 165 Hz, and device 1 for 1280x800 at 60 Hz.

Emulators and programs: melonDS 1.1 (`melonDS-1.1-appimage-aarch64.zip` from its release), devkitPro's `hbmenu` 0.11.0 (`BOOT.NDS`) as the DS program because it draws on both screens, and Dolphin 2609-380 with the 240p Test Suite (`240p.dol`).

### Step 1: two devices on one session

With two vkcube windows open and device 0 connected, device 1 connected. The `gamer-screens` service moved one vkcube window to device 1's screen and made it fullscreen at 1280x800 (its log: `moved '' 'vkcube' to screen 1`). This passed.

When device 1 disconnected, its window moved to device 0's screen and stayed fullscreen there at 2400x1504. But it moved together with its workspace (workspace 3), while device 0's screen kept showing workspace 2. So `gamer-screens list` reports the window on screen 0, but the window is not visible on that screen. `place_window` can bring it into view; nothing does that by itself.

Punktfunk named the second device's output `PF-394-1` (later `PF-394-2`), not `PF-1` as [../session-tooling.md](../session-tooling.md) says. `gamer-screens` still ordered it as screen 1, because it sorts a name that is not a plain number by Hyprland's monitor ID.

Stream figures from this run, which had four vkcube windows and two streams at once: device 0 received 6,769 frames in 90 s with a median latency of 30.1 ms (95th percentile 44.7 ms); device 1 received 1,601 frames in 30 s at 35.6 ms (53.0 ms). These are not comparable with the single-stream figures elsewhere, because two encodes and four drawing programs shared the GPU.

### Step 2: melonDS in its two-window mode, placed by `action` and by a hotkey

melonDS's configuration `~/.config/melonDS/melonDS.toml` had `[Instance0.Window0] ScreenSizing = 4` (top screen only) and `[Instance0.Window1] Enabled = true, ScreenSizing = 5` (bottom screen only). melonDS refused a file without an explicit `[Instance0]` table ("an implicit table cannot have non-table value").

melonDS's AppImage contains only Qt's X11 plugin, so `QT_QPA_PLATFORM=wayland` fails. It ran through Xwayland with `QT_QPA_PLATFORM=xcb` and `DISPLAY=:0` in the launch parameters. `launch` does not set `DISPLAY` itself, because `display_environment()` in `gamer_lib.py` names only the Wayland and Hyprland sockets. So any emulator that only speaks X11 needs `DISPLAY` in its launch parameters today.

With both devices connected before the launch, melonDS opened two windows. `launch` made `[w1]` fullscreen on screen 0. `[w2]` opened on screen 1 tiled at 1238x758, not fullscreen, because `gamer-screens` makes a window fullscreen only when it moves a spare window to an empty screen, and screen 1 was not empty in that sense when `[w2]` opened there.

`action` with `place_window` then produced the expected geometry every time: `[w2]` fullscreen on screen 1 (1280x800), the two windows swapped between the screens, and both on screen 0 as left and right halves (1200x1504 each). Screenshots of `[w1]` on screen 0 and `[w2]` on screen 1 were given to the user to judge.

The pad hotkey was not tested. `apply` set the mapping (`modifier: BTN_MODE`, `BTN_TL` runs `gamer-screens place --window active --screen next`) and the broker loaded it ("mapping loaded: 0 buttons, 0 axes, 1 hotkeys"). But nothing could press the two buttons together on a real device's pad. The probe's `--pad-soak` presses only A and B, one at a time. Writing the presses into Punktfunk's pad node (`/dev/input/event5`) as root does not work either: the broker holds an exclusive grab on that device, and the kernel drops events injected from another handle while it is grabbed. The broker's own test (`testing/pad-broker/run.py`) covers modifier plus button on a pad it creates.

### Step 3: sound volume during a stream

With a device connected, the session had the sink "Punktfunk Stream Speaker", and Punktfunk's recorder (`punktfunk-audio-*`) read that sink's monitor ports. A 440 Hz tone played with `pw-play` while `apply` changed `audio`. The probe wrote the decoded sound with `--audio-out`, and the level of each second was measured as RMS:

| `apply` parameters | Level received |
|---|---|
| `volume: 1.0, muted: false` | 0.3457 |
| `volume: 0.5` | 0.0432 |
| `muted: true` | 0.0 |
| `volume: 1.0, muted: false` | 0.3457 |

The tone's own level is 0.345, so the sound the client receives follows the sink's volume and mute. Volume 0.5 gave one eighth of the level (0.5 cubed, about 18 dB quieter), because `wpctl` treats the number on a cubic scale. Whether that is the scale the web app's slider should use is a design question. Nobody has listened to the result.

### Step 4: `stop` on an emulator that asks before it quits

melonDS has no such dialog: `stop` returned `exited`, and melonDS's `launch` ended with `exited` and exit code 0.

Dolphin, started without `--batch` and running the 240p Test Suite, opened a "Confirm" dialog when `stop` closed its windows and kept running. `stop` returned `running` after its 15-second wait, as intended.

`launch` made Dolphin's first window fullscreen. That is the game list ("Dolphin 2609-380"), while the game's picture is in a second window ("Dolphin 2609-380 | JITARM64 SC | Vulkan | HLE"), which stayed tiled. A fresh Dolphin user folder also opens an "Allow Usage Statistics Reporting" dialog on start.

### Step 5: `action` and `stop` through the agent

A temporary driver on the Mac (based on `testing/session/run.py`, using the same mock backend, mock WebDAV and agent binary) queued every command through the mock backend:

| Command | Result |
|---|---|
| `boot` | succeeded in 10.1 s, 4 CPUs, 6144 MB |
| `mount`, `cache` (Dolphin AppImage, 92 MB), `stream` | succeeded |
| `launch` Dolphin with `240p.dol` | running; placed "Dolphin 2609-380" (the game list) fullscreen |
| `action` `list_windows` | three windows: the game list, the game picture and the statistics dialog |
| `action` `place_window` for the game picture, screen 0 | done; the next `list_windows` shows it fullscreen |
| `action` `screenshot` | `outputs/captures/screenshot-20261214-213511.png`, present on the mock WebDAV 5 s later |
| `stop` | `running` after 16.1 s; `launch` still claimed |
| cancel `launch` | `cancelled`; Dolphin's log ends "A signal was received. A second signal will force Dolphin to stop."; the next `list_windows` lists no window |
| `flush`, `unmount`, `shutdown` | succeeded (flush reported 40 files) |

The probe received 6,048 frames in 150 s with a median latency of 33.8 ms (95th percentile 40.6 ms, 99th 42.8 ms). Dolphin draws 60 frames a second here, so these figures are not comparable with the vkcube figures at 165 frames a second. The screenshot was given to the user to judge.

Cancelling `launch` ended Dolphin even though its quit dialog was open, so the backend's path after a `running` result works. Whether Dolphin wrote its saves before it ended was not checked; the 240p Test Suite writes none.

### Still untested in A16

- A pad hotkey pressed on a real device's pad (no tool can press two buttons at once on it; see step 2).
- Azahar's two-window mode: Azahar publishes no arm64 Linux build, so it needs the x86-64 image on the Windows PC.
- Anyone listening to the sound on a client.
- All of A16 on the Windows PC.
