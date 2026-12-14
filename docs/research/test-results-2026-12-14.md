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

## Stream latency on `gamer-image-8`: vkcube, Dolphin and mGBA (Mac)

The user asked for this after the Dolphin run in A16 step 5 gave a median latency of 33.8 ms, against 18.5 ms in earlier vkcube runs. No image built after the 2026-12-14 changes had a latency baseline.

Conditions: Mac M4 on battery (66%, Low Power Mode off), Safari open, GPU 0 to 10% busy before the runs. One guest from `gamer-image-8`, one probe at 2400x1504 and HEVC, 40-second runs. Each row gives the frames the probe received, its latency percentiles, and the median of each host stage (queue, encode, transfer, pacing) from the probe's stage split.

Two ways of starting the program were used. In the first, `scripts/research/mac-guest/image-stream.sh` connects the probe and starts the program 8 seconds later, so its window opens on the device's screen. In the second, a temporary script on the Mac (`~/gamer-build/a16/bench.sh`) starts the program first and connects the probe 12 seconds later, so the window opens on the guest's own display and the `gamer-screens` service moves it to the device's screen and makes it fullscreen.

| Program, mode, how it started | Frames | p50 / p95 / p99 latency | Queue / encode / transfer / pacing, p50 |
|---|---|---|---|
| vkcube, 165 Hz, after connect, run 1 | 5370 | 18.6 / 24.1 / 37.1 ms | 3.7 / 13.4 / 0.05 / 0.16 ms |
| vkcube, 165 Hz, after connect, run 2 | 5321 | 18.9 / 25.5 / 39.7 ms | 3.7 / 13.4 / 0.05 / 0.16 ms |
| vkcube, 165 Hz, after connect, run 3 | 5392 | 18.8 / 22.4 / 38.8 ms | 3.7 / 13.4 / 0.05 / 0.16 ms |
| vkcube, 165 Hz, after connect, made fullscreen | 5333 | 18.7 / 25.1 / 37.0 ms | 3.7 / 13.4 / 0.06 / 0.15 ms |
| vkcube, 165 Hz, after connect, the `bench` probe identity | 5332 | 18.7 / 24.4 / 37.6 ms | 3.7 / 13.4 / 0.06 / 0.15 ms |
| vkcube, 165 Hz, before connect | 1865 | 32.6 / 38.9 / 40.5 ms | 0 / 30.5 / 0.13 / 0.90 ms |
| vkcube, 120 Hz, before connect | 1434 | 44.2 / 50.2 / 51.9 ms | 0 / 40.0 / 0.14 / 1.23 ms |
| vkcube, 60 Hz, before connect | 777 | 75.5 / 81.1 / 82.2 ms | 0 / 72.9 / 0.14 / 1.01 ms |
| Dolphin 240p Test Suite, 165 Hz, before connect, three runs | 1372 to 1406 | 35.3 to 36.9 / 38.5 to 41.0 / 40.3 to 41.5 ms | 0 / 32.5 to 33.8 / 0.12 to 0.14 / 1.1 to 1.4 ms |
| Dolphin 240p Test Suite, 165 Hz, after connect | 1375 | 36.1 / 40.6 / 41.6 ms | 0 / 33.3 / 0.13 / 1.20 ms |
| mGBA 240p Test Suite, 165 Hz, before connect, three runs | 1508 to 1527 | 32.8 to 33.1 / 34.0 to 35.6 / 35.3 to 36.9 ms | 0 / 30.2 to 30.4 / 0.11 / 1.1 to 1.2 ms |
| mGBA 240p Test Suite, 165 Hz, after connect | 2230 | 16.0 / 37.0 / 42.1 ms | 2.0 / 12.0 / 0.05 / 0.05 ms |

What this shows:

- **The image has not regressed.** vkcube started after the device connects gives 18.6 to 18.9 ms, the same as the earlier 18.5 ms, at about 157 frames a second once it draws.
- **Content at 60 frames a second is not slow in itself.** mGBA started after the device connects streamed about 60 frames a second at a median of 16.0 ms. Its 95th percentile (37.0 ms) is high and was seen in one run only.
- **A program whose window exists before the device connects streams slowly.** vkcube at 165 Hz started that way delivered about 47 frames a second at 32.6 ms, and mGBA about 38 at 33 ms. Neither fullscreen nor the probe identity causes it (rows 4 and 5). This is the normal case for a second device, and for a device that reconnects.
- **Dolphin is slow either way**, about 35 frames a second at 35 to 37 ms, whether it starts before or after the device connects. The 33.8 ms of A16 step 5 is this.
- In every slow run the whole extra time is in the encode stage, and the queue stage is 0. The encode time is roughly one to one and a half intervals of the frame rate the probe received (for example 72.9 ms at about 19 frames a second). That fits an encoder that hands a frame back only when a later frame arrives, so a low delivered frame rate becomes latency. This was not checked further.

Why the delivered frame rate drops for a window that was moved onto the device's screen, and why Dolphin delivers about 35 frames a second, were not investigated. The user's alternative explanation, that the encoder drops to a slower power state at light load, does not fit mGBA's 16.0 ms at 60 frames a second, but it was not tested directly. Nothing here has run on the Windows PC.
