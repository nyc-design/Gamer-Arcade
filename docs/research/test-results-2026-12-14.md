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
| (Invalid, see below) "Dolphin" 240p Test Suite, before connect, three runs | 1372 to 1406 | 35.3 to 36.9 / 38.5 to 41.0 / 40.3 to 41.5 ms | 0 / 32.5 to 33.8 / 0.12 to 0.14 / 1.1 to 1.4 ms |
| (Invalid, see below) "Dolphin" 240p Test Suite, after connect | 1375 | 36.1 / 40.6 / 41.6 ms | 0 / 33.3 / 0.13 / 1.20 ms |
| mGBA 240p Test Suite, 165 Hz, before connect, three runs | 1508 to 1527 | 32.8 to 33.1 / 34.0 to 35.6 / 35.3 to 36.9 ms | 0 / 30.2 to 30.4 / 0.11 / 1.1 to 1.2 ms |
| mGBA 240p Test Suite, 165 Hz, after connect | 2230 | 16.0 / 37.0 / 42.1 ms | 2.0 / 12.0 / 0.05 / 0.05 ms |

What this shows:

- **The image has not regressed.** vkcube started after the device connects gives 18.6 to 18.9 ms, the same as the earlier 18.5 ms, at about 157 frames a second once it draws.
- **Content at 60 frames a second is not slow in itself.** mGBA started after the device connects streamed about 60 frames a second at a median of 16.0 ms. Its 95th percentile (37.0 ms) is high and was seen in one run only.
- **A program whose window exists before the device connects streams slowly.** vkcube at 165 Hz started that way delivered about 47 frames a second at 32.6 ms, and mGBA about 38 at 33 ms. Neither fullscreen nor the probe identity causes it (rows 4 and 5). This is the normal case for a second device, and for a device that reconnects.
- **Correction: the two "Dolphin" rows are not Dolphin.** Dolphin's AppImage contains only Qt's X11 plugin, and those runs gave it `QT_QPA_PLATFORM=wayland;xcb` without `DISPLAY`, so it exited at once ("could not connect to display") and the stream carried an empty screen. An empty screen streams at about 33 to 35 frames a second with a median near 35 ms and almost no data (12 MB in 40 s). The real Dolphin figures are in the next section. The A16 step 5 run did start Dolphin (its windows were listed), but most of its 150 s stream was an empty screen too.
- In every slow run the whole extra time is in the encode stage, and the queue stage is 0. The encode time is roughly one to one and a half intervals of the frame rate the probe received (for example 72.9 ms at about 19 frames a second). That fits an encoder that hands a frame back only when a later frame arrives, so a low delivered frame rate becomes latency. This was not checked further.

The cause of the before-connect slowdown was found afterwards and is tested in the next section: such a window stays on a workspace that the device's screen does not show. Nothing here has run on the Windows PC.

## Pull request 17 and Dolphin, measured properly (Mac)

Same Mac, a fresh guest from `gamer-image-8`. Pull request 17 (branch `arcade/screens-fixes`, commit c6fe8e2) was installed by hand: its `gamer-screens` copied over `/usr/lib/gamer/gamer-screens` with the service restarted, and its procedures used in place of main's.

### Pull request 17

- `testing/screens/run.sh` from the pull request: 13 of 14 checks pass. The failing check is "after a device disconnects, its window is shown beside the other on screen 0": both windows are on screen 0, but the window that came back is still fullscreen, so it covers the other.
- The before-connect case is fixed. vkcube started before the device connected, three runs of 40 s at 2400x1504 and 165 Hz: 6,232, 6,232 and 6,234 frames (about 156 a second), median 18.9 ms, 95th percentile 21.6 to 21.8 ms, 99th 22.2 to 22.4 ms, encode median 13.5 ms. Before the pull request the same case gave about 47 frames a second at 32.6 ms.
- Two real devices with melonDS's two windows, launched without `DISPLAY` in the parameters: melonDS started, so `launch` now sets `DISPLAY` itself. With one device, both windows were tiled side by side on screen 0 and neither was fullscreen. When device 1 connected, the top-screen window `[w1]` moved to its screen, fullscreen, and `[w2]` filled screen 0 as its only tiled window. When device 1 disconnected, the service brought `[w1]` back to the workspace screen 0 shows ("which no screen showed, to screen 0"), but `[w1]` stayed fullscreen and covered `[w2]`. This is the same failure as the `run.sh` check. A screenshot of screen 0 after the disconnect was given to the user.

### Dolphin four ways

Every Dolphin run started after the device connected, with `--batch` so only the game's window opens (Hyprland listed exactly one Dolphin window each time), `QT_QPA_PLATFORM=xcb`, `DISPLAY=:0`, the Vulkan backend, and `LogRenderTimeToFile = True`, so Dolphin's own frame rate comes from its `render_times.txt`. Stream: 40 s at 2400x1504 and 165 Hz; Dolphin starts about 8 s in and needs a few seconds to boot, so the first part of each stream is an empty screen.

| Case | Dolphin's own frame rate (last 20 s) | Frames received | p50 / p95 / p99 latency | Queue / encode p50 |
|---|---|---|---|---|
| 240p Test Suite, game window only, three runs | 59.8 fps, every frame 16.72 ms | 2325 to 2328 | 13.1 to 13.2 / 36.6 to 37.6 / 43.2 to 43.3 ms | 3.9 / 7.9 ms |
| Pokémon Colosseum, emulation speed uncapped, three runs | 264 to 268 fps, median frame 3.67 ms | 5295 to 5412 | 19.0 / 22.8 to 24.7 / 40.6 to 41.3 ms | 4.2 / 13.3 ms |
| 240p Test Suite, pad broker stopped, two runs | 59.8 fps | 2326, 2330 | 13.2 to 13.4 / 36.7 to 37.5 / 43.4 ms | 3.9 / 7.9 to 8.2 ms |
| Pokémon Colosseum at normal speed with Dolphin's frame counter on screen, one run | 59.9 fps, p99 frame 18.2 ms | 2358 | 13.7 / 36.2 / 41.8 ms | 3.9 / 8.4 ms |

What this shows:

- **Dolphin renders at full speed and the stream keeps up.** At 60 frames a second the median is 13.1 to 13.7 ms; uncapped, Colosseum renders about 265 frames a second and the stream runs at its 165 Hz ceiling at 19.0 ms, the same as vkcube.
- **The pad broker and the frame counter change nothing measurable.** The game list was not compared, because no run with it open had Dolphin started properly.
- The 95th percentile of about 37 ms in the 60-frame runs probably comes from the empty screen streamed before Dolphin was up, which encodes slowly (see the correction above). This was not separated out.
- A screenshot with Dolphin's frame counter was given to the user.

Not tested: the game list open during a measured run (the A16 step 5 setup) with Dolphin started properly, and any of this on the Windows PC.

### Pull request 17 retested at commit 6129506

Pull request 17 was updated after the run above, so it was tested again at commit 6129506, installed by hand the same way on a fresh `gamer-image-8` guest.

- `testing/screens/run.sh`: 14 of 14 checks pass.
- Two real devices with melonDS's two windows, launched without `DISPLAY`: when device 1 disconnected, `[w1]` came back to screen 0 and the two windows were tiled side by side, each 1173x1462, with neither fullscreen. A screenshot of screen 0 after the disconnect (`pr17-6129506-screen0-after-disconnect.jpg`) was given to the user.

## A17. Shaders on mGBA and melonDS through Zink (Mac, in progress)

A fresh guest from `gamer-image-8` with main's procedures (not pull request 17). Each emulator was started after a device connected, through main's `launch.py`, with `QT_QPA_PLATFORM=xcb` and `DISPLAY=:0` in the parameters because both AppImages only carry Qt's X11 plugin and main's `launch` does not set `DISPLAY`. The shader case used the appearance preset `scanlines/scanline.slangp` with `appearance.opengl: true`. melonDS was configured to draw with OpenGL (`[Screen] UseGL = true`, `[3D] Renderer = 1`). The window was confirmed in Hyprland's client list before each screenshot.

| Case | What loaded | Result |
|---|---|---|
| mGBA 0.10.5, plain | `libEGL_mesa` (virgl) | Window 2400x1504, fullscreen. Screenshot `a17-mgba-plain.jpg` given to the user. |
| mGBA 0.10.5, shader with `opengl: true` | Zink and the vkSlang layer (its control socket was created) | **Failed.** Qt printed "Cannot find EGLConfig, returning null config" and "Unable to find an X11 visual which matches EGL config 0", and mGBA exited with code 127 before a window opened. Retrying with `QT_XCB_GL_INTEGRATION=xcb_glx` gave the same failure. Stopped here as the rules require; no workaround tried. |
| melonDS, plain | `libGLX_mesa` (gallium, virgl) | Window fullscreen. Screenshot `a17-melonds-plain.jpg` given to the user. |
| melonDS, shader with `opengl: true` | `libvkslang` and `libvulkan_virtio` | Window opened. The log shows "vkSlang info: compiled scanline.slangp in 371.63ms" and "running scanline.slangp", a Zink warning that `have_EXT_custom_border_color` is missing, and "MESA: error: zink: could not create swapchain" twice. Screenshot `a17-melonds-shader.jpg` given to the user, who judges whether the scanlines show. |

Still untested in A17: frame rate and latency with and without `opengl: true` (step 3), the Windows PC (step 4), and a Vulkan emulator with an appearance (step 5). Whether the melonDS shader screenshot shows scanlines is the user's call.

### A17 again on a local build with Mesa `26.3.2-g4` (Mac, through the installed agent)

The CI image build for commit 8fa5cf1 failed on both architectures. Each job got a 404 while downloading `gamer-mesa-26.3.2-g4`, about a minute after the Mesa release was published, even though the workflow's wait step had passed. The same file downloads now. The arm64 image was therefore built on the Mac from main 8fa5cf1 (`docker buildx build`, then `image/build-disk.sh`), in about 10 minutes. Its `vulkan-virtio` package has the build date of the g4 Mesa workflow (2026-12-14 23:55).

Every step went through the installed `Gamer Arcade.app` agent (arcade `mac-arcade`) against the mock backend and mock WebDAV: `boot` with `image_dir` set to the local build, `mount`, `cache`, `stream`, `launch`, `action` (`list_windows`, `screenshot`), `stop`, `unmount` and `shutdown`. Two ad hoc scripts were sent through the same agent: one wrote melonDS's configuration (`UseGL = true`, `Renderer = 1`), and one listed the emulator's loaded libraries, its variables and the guest journal's vkSlang, Zink and EGL lines. A probe device was connected before each emulator started. Main now sets `DISPLAY` itself, so the launch environment only added `QT_QPA_PLATFORM=xcb` and `APPIMAGE_EXTRACT_AND_RUN=1`.

| Case | Result on g4 |
|---|---|
| mGBA, plain | Window fullscreen, title "mGBA - (BIOS) (59.9 fps)". The screenshot is byte-identical to the one from `gamer-image-8`. |
| mGBA, shader with `opengl: true` | **Still fails.** Zink and the vkSlang layer load, then Qt prints "Cannot find EGLConfig, returning null config" and "Unable to find an X11 visual which matches EGL config 0", and no window opens. The g4 patch does not change this failure. |
| melonDS, plain | Window fullscreen, title "[60/60] melonDS 1.1". |
| melonDS, shader with `opengl: true` | The window opens at 60/60. The process has `libgallium`, `libvkslang` and `libvulkan_virtio` loaded. **The swapchain error is gone:** the journal shows "compiled scanline.slangp in 162.56ms" and "running scanline.slangp", and no "could not create swapchain". But vkSlang reports "processing swapchain 32x32 B8G8R8A8_UNORM" twice and no swapchain of the window's size (2400x1504). The screenshot is byte-identical (same MD5) to a plain melonDS screenshot. So the shader is not applied to the picture that is streamed. |

Runs: three boots of the g4 image, with melonDS's shader case run three times. The 32x32 swapchain size was seen in the one run whose journal was read. Both melonDS screenshots were given to the user.

The x86-64 container image also built on the Windows PC from main 8fa5cf1. Turning it into VM files failed, because Docker Desktop's engine then answered every request with "500 Internal Server Error". So nothing ran on the Windows PC.

## A1. The tray package installed on the Mac (partly)

The Mac checkout was at main 8fa5cf1. The agent was built on the Mac with `cargo build --release --features tray`, with `GAMER_BACKEND_URL=http://127.0.0.1:8780` so the enrol dialog would start with the mock backend's address. `packaging/package.sh macos-arm64` then made `Gamer-Arcade-0.1.0-macos-arm64.dmg`. The app was copied from the mounted dmg to `/Applications` and is signed ad hoc. It was built locally, so it carries no quarantine mark.

- The mock backend (`testing/mock_backend/server.py`, Redis in Docker on port 6399) gave the code. `config.json` in `~/Library/Application Support/gamer-arcade-agent` holds the test key `test-1`. Enrolment ran with the app's binary on the command line (`enrol --name mac-m4`), so the tray's "Enrol with a code…" dialog was not used.
- `open "/Applications/Gamer Arcade.app"` started the tray. It wrote `~/Library/LaunchAgents/com.gamer.arcade-agent.plist` (Aqua only, `AbandonProcessGroup`, `RunAtLoad`) and `autostart-registered`. Its log shows `subscribed channel="arcade:mac-arcade"`, and `GET /admin/online/mac-arcade` returned `{"online":true}`.
- A host command with its own script text (`"script"` in `/admin/commands`) ran through the installed agent. It succeeded in 15 s, with both its markers reported. This means ad hoc scripts can be sent through the installed agent.
- The user saw the icon in the menu bar.
- Afterwards the user enrolled again through the tray's "Enrol with a code…" dialog with a fresh code. The tray logged `enrolled arcade_id="mac-arcade"` and subscribed again, the backend reported it online, and a test command sent after that succeeded with the new credential.

Not tested yet: the menu's status line while a guest runs, `boot` through the installed agent, starting at login after signing out and in, and the Windows installer.

## A19 and A17 on main 5ad5e89 (Mac, 2026-12-15, in progress)

The arm64 image was built on the Mac from main 5ad5e89, which holds the Vulkan shader layer and the OpenGL hook, and booted through the installed agent. Emulators and content were copied into the guest and run over SSH with a test aid that takes a screenshot after a set time. The x86-64 image is being built on the Windows PC from the same commit; nothing has run there yet.

**DuckStation, stable arm64 AppImage (release `latest`, 2026-12-12).**
- First attempt, with the user working on the Mac and the guest sized at 4 CPUs and 3.5 GB: the guest stopped answering SSH within a minute (QEMU at about 730% CPU), and `shutdown` through the agent was needed.
- Second attempt, with the user's windows closed and the guest at 6 GB: no hang, but DuckStation shows a 174x101 dialog titled "Process Startup Failed" with no text and no game window. With `-earlyconsole` its log ends after "Memory allocation took 2.3 ms", and `strace` shows no failing system call. The cause was not found.
- The preview AppImage (release `preview`, 0.1-13236) starts. Its first-run "create a launcher shortcut" prompt blocks the game until `NoDesktopFile = true` is set under `[Main]`. Using the preview build is a substitution.

**DuckStation preview, Vulkan renderer, PS1 240p Test Suite (the PSP-packaged `EBOOT.PBP`), OpenBIOS from pcsx-redux CI instead of a Sony BIOS (a substitution).** The game runs. With `top-half.slangp` the layer logs pictures of 1024x512 (the emulator's VRAM) and "no measurement, the pass is not a plain one", and the screenshot shows no tint. **Not shaded.** The trace (`GAMER_VULKAN_TRACE_START=300`) shows why: the window pass draws the 1024x512 VRAM texture with a 4-vertex draw and a scissor of 1638x1240+293+0, and the draws into VRAM sample a texture that the trace reports as "never written".

**PPSSPP v2.0 arm64 AppImage, Vulkan.** The only PSP content found so far, the "NES 240pee" `EBOOT.PBP`, is a PS1-format package, and PPSSPP refuses it ("PS1 games need the PS1 emulator in the PSP's firmware"). PPSSPP still needs native PSP homebrew to test.

**Dolphin 2609-380, Vulkan, Pokémon Colosseum (the user's disc image).** The layer measures three 640x480 pictures as 724x578 upright in a 1078x578 window (the window was not fullscreen). Some 320x240 pictures are also seen and give no measurement. Screenshots plain, with `top-half.slangp` and with `crt/crt-guest-advanced.slangp` from libretro's slang-shaders were given to the user to judge. Frame rate not measured yet.

## Emulator matrix on main 8ca0205 (Mac, 2026-12-15)

**What ran.** The arm64 image built on the Mac from main 8ca0205 (`local-8ca0205`, Gamer Mesa `26.3.2-g5`), the runtime `rt-ringq`, and the installed Gamer Arcade agent with the mock backend. Content came from the session WebDAV (the mock), exactly as in a session. A test aid outside the repository (`~/gamer-build/matrix/matrix.py`, later `matrix2.py`) ran each emulator plain, then with `appearance` set to the test aid `top-half.slangp` on each graphics API it supports. For each run it took a screenshot of the 2400x1504 stream, listed the windows and read the guest journal. The user judged every picture; this page reports their verdicts and what the logs show.

**A first run that is discarded.** The first full run sent the procedures of a December 14 build, not main's. The mock backend signs and serves the scripts from `procedures/dist` of the checkout that holds its `server.py`, and it had been started from an older checkout. That `launch.py` forced Zink for `opengl: true` and turned on vkSlang instead of the Vulkan shader layer. So none of its shader cases tested main. The backend was restarted from the main checkout, and the served `launch.py` hash was checked against main's build (`08fa7631…`). Lesson for the next run: check which `launch.py` the backend serves before trusting any shader result.

**Test-side fixes before the results below.** ares was given `--system "Nintendo 64"`; melonDS was given the DS BIOS and firmware; ARMSX2 was given its own full default settings file instead of a 12-line stub, which had shown "settings failed to load"; RetroArch was given the gambatte core from the libretro buildbot; and Eden and Ryujinx were given keys up to key generation 16 and firmware 23.5.0, after keys up to 12 had failed with "key area … crypto revision". The test aid was also changed to stop waiting when an emulator exits and to take extra screenshots at 15 s and halfway.

### Results

"Shader shows" means the user saw the top-half tint on the game picture.

| Emulator (arm64 AppImage) | Plain | Vulkan + shader | OpenGL + shader |
|---|---|---|---|
| SameBoy 1.0.5 | Runs | — | Shader shows |
| mGBA 0.10.5 | Game runs (title 59.8 fps) but the window shows no picture | — | No picture; the hook saw no texture |
| melonDS 1.1 | Runs (needs the DS BIOS files) | — | Tint shows, but **red and blue are swapped** (the red tint appears blue) |
| Dolphin 2609b | Runs | Shader shows | **No shader**: the hook never found the picture |
| DuckStation (stable) | "Process Startup Failed", empty dialog | same | same |
| PPSSPP 2.0 | Runs | Shader shows | Shader shows |
| Flycast 2.7 | Runs | Shader shows | Shader shows |
| Azahar 2127.1 | Exits: `Failed to create context: 3009` (EGL_BAD_MATCH) | Shader shows, on both screens | Exits, same error |
| ares v148 | Game loads (window title); not yet judged | — | Hook active, never found the picture; not yet judged |
| Cemu 2.6 | Vulkan fails to start (its bundled Mesa 25.3.4) | same | Crashes with signal 4 (SIGILL) |
| ARMSX2 nightly 2026-12-14 | Runs (Vulkan renderer) | Black, and **the layer logs nothing** | Tint over a black picture; ARMSX2 on OpenGL without the hook is also black at times, so not conclusive. Extra shots from the rerun are not yet judged |
| Eden 0.2.1 | "Error initializing the video core": `VK_ERROR_OUT_OF_HOST_MEMORY` | same | Needs OpenGL 4.6; the guest offers 4.1 |
| Ryujinx 1.4.0 | Game boots on Venus, GPU stalls (`WaitOnSyncpoint … took more than 1000ms`), exits after 12–18 s with no window | same | — |
| RetroArch 1.22.2 + gambatte | Runs; the plain shot is spoiled by another program's leftover windows | **The layer logs nothing**; not yet judged | Hook found the picture; not yet judged |
| Vita3K | Firmware installs; blocked on the missing PS Vita font package (not on hand) | — | — |
| RPCS3 0.0.44 | Starts to its welcome screen; no PS3 game on hand | — | — |

Not tested: Mupen64Plus and DeSmuME (no arm64 Linux build found: upstream and the AUR have only x86-64 or source builds), Citra (discontinued; Azahar replaces it).

Frame rate: only mGBA shows it in its window title (59.8 fps plain). No other emulator's frame rate was measured.

### What fails in the guest, independent of the shaders

1. **Vulkan on Venus fails for three emulators.** Eden cannot create its device (`VK_ERROR_OUT_OF_HOST_MEMORY`). Ryujinx gets `AppleVirtio-GPU Venus (Apple M4)`, Vulkan 1.4.334, boots the game, then its GPU work stalls and the process exits. Cemu cannot start Vulkan on its bundled Mesa 25.3.4. Vulkan works for Dolphin, PPSSPP, Flycast, Azahar and ARMSX2.
2. **OpenGL and EGL.** Azahar's OpenGL context fails with EGL_BAD_MATCH without any shader. The guest offers OpenGL 4.1, so Eden has no OpenGL fallback.
3. **mGBA's picture never reaches its window**, without any shader.
4. **DuckStation stable does not start** ("Process Startup Failed", empty). PR 26's DuckStation fix is therefore still untested on a GPU.
5. **AppImages bring their own Mesa.** SameBoy, PPSSPP, Flycast, RetroArch and ares run on Mesa 26.3.1, and Cemu on 25.3.4. The image's patched Mesa is not used by those programs.
6. **Shutdown takes 61 s every time** (5 of 5), which looks like a timeout rather than a clean power-off.

### What fails in the shader layer and hook

- **The OpenGL hook does not find the picture** in Dolphin and ares (active, frames counted, no "shown as" line), and sees no texture in mGBA.
- **The OpenGL hook's output is channel-swapped in melonDS:** the red tint appears blue. melonDS likely keeps its screens in BGRA order and swaps them back when it draws.
- **The Vulkan layer is silent in ARMSX2 and RetroArch**, even with `GAMER_VULKAN_SHADER_DEBUG=1`. Likely cause, not proven: these AppImages bundle a Vulkan loader that does not see the image's layer.
- **PPSSPP:** the layer and the hook both shade PPSSPP's upscaled 2400x1360 output, not the 480x272 PSP picture.

### Mouse cursor in the stream

Programs that run under Xwayland show a black arrow; native Wayland programs show Hyprland's own blue cursor, because they never set one. `hyprctl clients` confirmed this for Eden (`xwayland=True`, black) and ARMSX2 and Vita3K (`xwayland=False`, blue). The cursor is cosmetic, but nothing hides it from the stream.

### Still untested from this matrix

The Windows PC's shader cases (plain runs are in the next section), ARMSX2's and RetroArch's shader runs and ares's screenshots (shot, not yet judged), Vita3K's game (needs the font package), RPCS3 (needs a PS3 game), and every emulator's frame rate except mGBA's.

## Emulator matrix on main 8ca0205 (Windows PC, 2026-12-15, plain runs)

**What ran.** The CI image `gamer-image-16` (x86-64, built from 8ca0205487…), the WINQ runtime `gamer-runtime-r31-g13` (QEMU with virglrenderer on the host's OpenGL 4.6, video encode advertised), the command-line agent 0.1.0 (`agent-v0.1.0-rc1`), and the mock backend and mock WebDAV started from the 8ca0205 checkout. The PC: Ryzen 5800H, AMD Radeon, 12.9 GB RAM. `boot` gave the guest 8 CPUs and 4,608 to 5,632 MB (the Mac guest got up to 6,144 MB). The test aid is `matrix2.py` adapted for Windows: x86-64 file names, PCSX2 in place of ARMSX2, no `APPIMAGE_EXTRACT_AND_RUN` for DuckStation, plain cases only (no shader), and a list of the Mesa libraries loaded in the guest during each case. Five batches, one boot each; the guest was powered off after every batch. Picture verdicts are the user's; this section records only what the logs and the window list show.

**Content.** The x86-64 AppImages were fetched from the same publishers and versions as the Mac's arm64 ones: SameBoy 1.0.5-1, Dolphin 2609b, Cemu 2.6-4, Azahar 2127.1, Flycast 2.7, ares v148 and RetroArch 1.22.2 (pkgforge-dev "anylinux"); mGBA 0.10.5, melonDS 1.1, PPSSPP 2.0, Eden 0.2.1 (amd64, gcc), Ryujinx 1.4.0, DuckStation (latest), PCSX2 2.8.2, Vita3K (continuous) and RPCS3 0.0.44-20769 (upstream releases); the gambatte core from the libretro nightly buildbot. Mupen64Plus 2.6.0 and DeSmuME 0.9.13 were installed in the guest from Arch's repository before their case (the image's Mesa stayed at 26.3.2). Games and firmware: 394 files, 22.6 GB, copied in full and size-checked.

**The `launch.py` served.** `procedures/build.py` on Windows writes CRLF line endings, so `procedures/dist/launch.py` hashes to `fcb5536e…` there, and so does a fresh build from `git archive 8ca0205`. The mock backend reads it as text, which drops the CRs, and serves `08fa7631…`, the same hash as the Mac run. The agent refuses a script whose hash differs, and every launch ran.

### Results (plain)

| Emulator (x86-64) | Started | Window title (fullscreen) | xwayland | GPU and Mesa | Mac result |
|---|---|---|---|---|---|
| SameBoy 1.0.5 | Yes | `SameBoy v1.0.5` (yes) | False | Its own Mesa 26.3.1 | Runs |
| mGBA 0.10.5 | Yes | `mGBA - POKEMON RUBY (60.1 fps) - 0.10.5` (yes) | False | Image's Mesa | Game runs, no picture in the window |
| melonDS 1.1 | Yes | `[60/60] melonDS 1.1` (yes) | True | Image's Mesa. Logs `416 Requested Range Not Satisfiable` for the ROM, as on the Mac | Runs (with BIOS) |
| Dolphin 2609b | Yes | `Dolphin 2609b \| JIT64 SC \| OpenGL \| HLE \| Pokemon Colosseum (GC6E01)` (yes) | True | Its own Mesa 26.3.1 | Runs |
| DuckStation (latest) | Yes | `DuckStation 0.1-13173` and `Digimon World` (the game window fullscreen) | False | Image's Mesa | Did not start (the test aid's `APPIMAGE_EXTRACT_AND_RUN`) |
| PPSSPP 2.0 | Yes | `NPJH50686 : デジモンアドベンチャー` (yes) | False | Its own Mesa 26.3.1. Vulkan devices offered: `Virtio-GPU Venus (AMD Radeon(TM) Graphics)` and two `Venus (Microsoft Direct3D12 …)` | Runs |
| Flycast 2.7 | Yes | `Flycast - Sonic Adventure` (yes) | False | `virgl (AMD Radeon(TM) Graphics)`, OpenGL 4.3 core, its own Mesa 26.3.1 | Runs |
| Azahar 2127.1 | Yes | `Azahar b354888 \| Pokémon X` (yes) | False | Its own Mesa 26.3.1 (default renderer, OpenGL). No EGL error | **Exits: EGL_BAD_MATCH** |
| Mupen64Plus 2.6.0 (Arch) | Yes | `Mupen64Plus OpenGL Video Plugin by Rice v2.6.0` (yes) | False | `virgl (AMD Radeon(TM) Graphics) - 4.3 (Compatibility Profile) Mesa 26.3.2`, the image's | Not tested |
| DeSmuME 0.9.13 (Arch) | Yes | `DeSmuME - 60fps, 0 skipped, draw: 43–46fps` (yes) | False | Image's Mesa. Same `416` log line for the ROM | Not tested |
| ares v148 | Yes | `Pokemon Stadium (USA) (Rev 2)` (yes), plus an empty window | True | OpenGL 4.3 core, its own Mesa 26.3.1 | Opens, game loads (not judged) |
| Cemu 2.6-4 | Yes | `Cemu 2.6 - FPS: 60.13 [Vulkan] [AMD GPU] … POKKÉN TOURNAMENT [US v64]` (yes) | False | Vulkan through its own `libvulkan_virtio` (Venus) | **Vulkan fails to start** |
| PCSX2 2.8.2, Vulkan | Yes | `Digimon World 4` (yes) | False | Image's Mesa and `libvulkan_virtio` | ARMSX2 runs |
| PCSX2 2.8.2, OpenGL | Yes | `Digimon World 4` (yes) | False | Image's Mesa | ARMSX2 OpenGL black at times |
| Eden 0.2.1 | **Killed by the guest's out-of-memory killer after 23 s**, no window | — | — | Image's Mesa | `VK_ERROR_OUT_OF_HOST_MEMORY` |
| Ryujinx 1.4.0 | Game services start, then **killed by the OOM killer after 97 s**; no window in the list at the end | — | — | `AMDVirtio-GPU Venus (AMD Radeon(TM) Graphics) (Vulkan v1.3.260, Driver: Venus Mesa 26.3.2)`, 3,072 MiB. An X11 `BadMatch` is logged, as on the Mac | GPU stall, exits after 12–18 s |
| Vita3K (continuous) | Yes, but **the firmware install failed** (`installed: false`, no error lines) | `Vita3K v0.2.1 4648-a4adf0e8f` and `Missing Firmware` | False | Its own Mesa 26.3.1 and Vulkan loader | Firmware installs; blocked on the font package |
| RPCS3 0.0.44 | Yes | `Welcome to RPCS3` (not fullscreen; no PS3 game) | False | Image's Vulkan loader | Welcome screen |
| RetroArch 1.22.2 + gambatte | Yes | `RetroArch Gambatte v0.5.0-netlink c29be25` (yes) | False | Its own Mesa 26.3.1 | Runs |

Frame rate from the window title: mGBA 60.1 fps, Cemu 60.05–60.13 fps, DeSmuME 60 fps (draws 43–46). No other emulator shows one.

The library list covers every process in the guest, so the image's Mesa always appears (the compositor uses it). "Its own Mesa" means a copy from the AppImage was loaded; for Mupen64Plus and RPCS3 a leftover window from the previous case (Azahar, Vita3K) was still open, so only their own log lines count.

### What the Windows run says about the Mac failures

- **Cemu's Vulkan failure does not happen here.** Cemu runs on Venus at 60 fps. The brief traced the Mac failure to the Mac host's 16K-page alignment; that fits.
- **Azahar's EGL_BAD_MATCH does not happen here.** Azahar stays up on its default OpenGL renderer.
- **DuckStation starts here**, as expected once `APPIMAGE_EXTRACT_AND_RUN` is not set.
- **mGBA:** the game runs (60.1 fps); whether the picture reaches the window is for the screenshots.
- **Eden and Ryujinx fail differently here: the guest runs out of memory.** Eden is killed after 23 s and Ryujinx after 97 s, both by the guest's OOM killer, with a 5,120 MB guest. Ryujinx gets a Venus device on the AMD GPU and boots the game first. This is a new finding with a new cause, and it is tied to the guest's memory size on a 12.9 GB host, not to the GPU path.

### Problems in the test setup on Windows, and in the build on Windows

1. **An image built locally on Windows has no working Punktfunk.** The checkout turns a symbolic link into a plain file, so `stream` fails with `Punktfunk did not arm pairing` (`no host certificate in /home/gamer/.config/punktfunk`) and then `Punktfunk is not running`, and ad hoc `configure` scripts print nothing. CI's `gamer-image-16` of the same commit works. The build should create that link itself or fail when it arrives as a file.
2. **Docker Desktop and the image build.** The Rust build of the shader layer ran Docker's VM out of memory (about 6 GB) and the engine stalled; 16 GB of WSL swap let it finish. Docker would not start until two stale socket files in `%LOCALAPPDATA%\Docker\run` were deleted.
3. **Git Bash rewrites paths.** `image/build-disk.sh` failed (`cp: can't create '/out/vmlinuz'`) until run with `MSYS_NO_PATHCONV=1`; a mock WebDAV started from Git Bash got `--synced "C:/Program Files/Git/outputs"` and refused screenshot uploads with 403; and the agent started from Git Bash used Git's `ssh`, which fails on `UserKnownHostsFile="C:\…"` (`invalid quotes`). Started from PowerShell, all three work.
4. **`boot` refused on free commit, not on RAM.** With a 2.2 GB auto-sized pagefile and a WSL VM running (for Docker or Redis), `boot` reported "0 MB can be given" with 5.2 GB of RAM available. An auto-managed pagefile grows on demand, so this check can refuse a guest that Windows would run. The run used a native Windows Redis and a larger pagefile.
5. **Stream latency.** In the last batch the probe measured a median of 81 ms capture to client, 72 ms of it in host encode (6,749 frames, none mismatched). The 2026-12-14 Windows run measured 28.2 ms with `vkcube`.
6. **The probe client dropped once.** In batch D, after Eden and Ryujinx were OOM-killed, every screenshot failed with `no client is connected`; Vita3K, RPCS3 and RetroArch were run again in a new batch.
7. **Leftover windows.** `stop` did not close Azahar's windows or Vita3K's, so they were still open during the next case.

### Still untested on Windows

Every shader case; Vita3K's game (its firmware install failed, and the font package is still missing); RPCS3 with a game; Eden and Ryujinx with a larger guest; the frame rate of every emulator that does not print one; and a second Windows machine and GPU vendor.
