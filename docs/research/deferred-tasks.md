# Historical deferred tasks

Consult the [current gap tracker](../gaps.md) first. The older build numbers and task instructions below do not override the cross-host code freeze.

These tasks tidy up or confirm work that already functions. None of them changes what the product does, so they wait until the runtime works on every host, and a less costly model can do them. The user asked for this list on 2026-12-14.

## Instructions for whoever picks a task up

Read `docs/research/gpu-substrate-checkpoint.md` first, from "Clean baseline and what is parked" to "The Mac with the same two fixes". Those sections describe the current builds, the test workload and the measured figures. Read the project memories `gamer-stream-perf-state-2026-12-14` and `gamer-user-working-rules-2026-12-12` as well.

Follow these rules for every task.

- Work in a git worktree on the branch named in the task, and never in the main checkout.
- Take measurements only on an idle machine, with no browser or other GPU user, and run each build at least three times. The workload is vkcube at 2400×1504 and 165 Hz with HEVC, measured with Punktfunk's probe.
- Ask the user before opening an application on their Mac or PC, and before deleting a release.
- Do not open issues or pull requests in any upstream project (OmacVM, TryOmarchy, Mesa, QEMU, Punktfunk).
- When a task is done, delete its entry here and record the result in the checkpoint document.

## Tasks

### 1. Native streaming baselines

The guest's figures are compared with the display mode's limit of 165 frames a second, not with a native stream. Measure a native Punktfunk host with the same probe on the Mac (VideoToolbox) and on the Windows PC, so latency can be stated as a share of native. First check whether Punktfunk's host builds for macOS and for Windows at all; the source is at `~/gamer-build/punktfunk` on the Mac. If Punktfunk has no native host on one system, say so in the checkpoint document and use the encoder-only figure. A native capture shows a window on the user's desktop and needs the screen-recording permission on the Mac, so ask first.

### 2. Reproducible Mac runtime build

The two patches in `docs/research/patches/omacvm-runtime/` are applied by hand in a kept build tree on the Mac. Write a script under `scripts/research/mac-guest/` that runs OmacVM's pinned `build-qemu-gpu-runtime.sh`, applies both patches, rebuilds, fixes the library references and signs the result. The commands are in that folder's README and in the checkpoint document. Then rerun OmacVM's own virgl video regression tests (`app/runtime/Tests/virgl/`) on the patched build and record the result. Branch: `runtime/guest-image`.

### 3. One source for the Windows renderer patches

`docs/research/patches/winq-virglrenderer/` holds copies of patches 0010–0015, while the fork `nyc-design/try-omarchy-windows` (branch `gamer/venus-map-fix`) holds 0010–0017 and is what gets built. Remove the copies and leave a README that points to the fork, so the two cannot drift apart. Branch: `docs/mac-vm-runtime`.

### 4. Old releases

Only these prereleases are in use: `gamer-renderer-r31-g12` and `gamer-runtime-r31-g13` on the fork, and the newest `gamer-mesa-*` and `gamer-image-draft-*` on `nyc-design/Gamer`. List the older ones (`gamer-renderer-r31-g1` to `g6`, `gamer-probe-*`, `gamer-pf-probe-1`, earlier image drafts, `gamer-mesa-26.3.2-g1`), check that no script or document names them, and ask the user before deleting them.

### 5. Stale documents

- `docs/research/mac-linux-vm-2026-12.md` and `docs/research/patches/test-only/` still describe the encode feedback retry as the way the Mac stream works. Mesa patch 0005 replaced it. Rewrite those passages, and delete the test-only patch if nothing else needs it.
- The table under "Mac and Windows parity" in the checkpoint document is the state on 2026-12-13. Replace it with the current state.
- `docs/research/patches/wlroots/` is an untracked folder from the abandoned WSL route. Confirm that nothing uses it and delete it.
- `CLAUDE.md` still describes the Wolf design that `docs/runtime-architecture.md` superseded. Shorten it to a pointer once the runtime design is final.
- Pull requests #25 (documents) and #26 (image) both edit `docs/runtime-architecture.md` and the Mesa patch README. Reconcile them before either merges. PR #25 must not be merged without the user's word.

### 6. Two encoders at once

The renderer's encode sequence number is shared by all encoders, on Windows and on the Mac. With two encoders, a ring fence can wait for the other encoder's newest frame, which is slower but not wrong. Give each encoder its own sequence only if a feature needs two streams from one guest.

### 7. Upstreaming

When the user says Gamer has settled, prepare the Mesa series, the renderer patches and the QEMU fence patch for their upstream projects. Do not send anything before then.

## Arcade build: what is left (added 2026-12-14)

These tasks finish the arcade side. Read [../arcade-status.md](../arcade-status.md) first, and update its evidence table after each one. Each task is independent.

### A1. Run the three service install scripts

The tray packages built by `agent/packaging/package.sh`, which replaced `hosts/*/install.*`, have never been installed. On each OS: enrol an agent against the mock backend (`testing/mock_backend/server.py`, see how `testing/session/run.py` does it), install the package, sign out and in again (or reboot), and check that the arcade is online (`GET /admin/online/<arcade>`) and that a queued boot command succeeds. On Windows also check that the virtual machine reaches the GPU when the agent was started by the task, and what happens after the display sleeps: Modern Standby froze desktop-session processes on the Legion Go. Record the result in `hosts/README.md`.

### A2. A portable Dolphin package, and a real game through the agent

The cache procedure stores any archive by SHA-256 and the launch procedure runs any command from it, but the tests use `vkcube`. Build an archive per architecture that holds Dolphin and every library the image lacks (start from the distribution's `dolphin-emu` package and the output of `ldd`), put it on the mock WebDAV, and launch it with a freely distributable homebrew `.dol` through `testing/session/run.py --probe`. Then add the shader variables to the launch parameters (`ENABLE_VKSLANG=1`, `VKSLANG_PRESET`; the layer is already in the image) and check that Dolphin's save reaches the server after `flush`. Check that Dolphin closes its save file, because rclone uploads on close.

### A3. The Linux arcade path

`boot.py` on Linux only checks that Punktfunk runs and writes a descriptor with `transport = local`. The agent's local transport has run only against a fake. First run `testing/session/run.py` inside the image started as a privileged systemd container (no GPU is needed for everything except `stream`). Then, when the GCP GPU quota exists, write one script that creates a GPU VM, runs the image, runs the session test with `--probe`, and deletes the VM. Show the user the script and its cost before running it.

### A4. Second Windows machine and another GPU vendor

Run `testing/session/run.py --probe` on the Legion Go (access notes are in project memory `gamer-legion-go-and-windows-portability-2026-12-14`), and on any Intel or NVIDIA Windows machine that becomes available. The Legion Go has about 4.5 GB of free memory, so this also tests the boot procedure's memory refusal.

### A5. Fetch the runtime and the image from a release

`boot.py` takes `runtime_dir` and `image_dir` as given. Add parameters for a release manifest (file names, sizes, SHA-256) and download what is missing into the agent's state folder, checking every hash before use. The Windows runtime is published on the fork `nyc-design/try-omarchy-windows` (`gamer-runtime-r31-g13`); the Mac runtime is still a hand-built folder, so its reproducible build (task 2 above) comes first.

### A6. More fault cases

Add to `testing/session/run.py`, one at a time: the guest restarting during play (the launch command must end as `lost`, and the next boot must work); the WebDAV going away during `cache` (the command must fail cleanly and a retry must succeed); a command whose `expires_at` has passed (the agent must report `refused`); and two sessions at the same time.

### A7. `apply` and `action` through the agent; `stop`

`procedures/apply.py` and `procedures/action.py` exist and were run by hand in the Mac guest on 2026-12-14. Add them to `testing/session/run.py`: after `stream`, queue `apply` with a pad mapping and `replay_seconds: 30`, then `action` with `screenshot` and with `save_replay`, and check that both files reach the mock WebDAV under `/outputs/captures/`. The `shortcut` action returns without an error, but nobody has seen a key arrive; test it against a window that shows key presses (`wev`), and correct the field names in `action.py` if Hyprland's `send_shortcut` wants others. `action.py` makes a capture's upload due at once with `vfs/queue-set-expiry`; that line has never run against a real mount, so check that the file reaches the mock WebDAV within a few seconds. Also queue `launch` with an `appearance` and `apply` with another preset, and look at the stream to confirm the picture changes. Stopping a session is still cancelling its launch command.

### A8. Tidy the Windows test PC

Docker Desktop's engine did not start on 2026-12-14 (`docker info` fails while the app runs), so the x86-64 image came from CI. Old test folders under `C:\Users\neil\gamer-shader-test\winq` can go; keep `r31g13`, `arc2` and `pfprobe`.

### A9. The session tooling on a built image, and on Windows

Everything in [../session-tooling.md](../session-tooling.md) was tested with the tools installed into a running Mac guest. Once CI has published the image that contains them, boot it on the Mac and on the Windows PC and run, during a stream whose probe uses `--pad-soak 40 --pad-kind xbox360`: `sudo python3 testing/pad-broker/run.py /usr/lib/gamer/gamer-pad-broker --client-pad` (17 checks, and the probe log must show a `rumble (0xCA)` line), then the replay test in that document's table (stream latency with and without `gamer-replay`). On the built image also check that a recorder's descriptor count stays flat for a minute (`ls /proc/<pid>/fd | wc -l`), and that Punktfunk's does over a 10-minute stream. Record the Windows numbers next to the Mac numbers.

### A10. MangoHud

Build MangoHud from the AUR source in an arm64 guest, run it over `vkcube` and one emulator on Venus, and check that the overlay shows in the stream and what it costs in stream latency. Add it to the image for both architectures only if it works; otherwise note what failed in `docs/session-tooling.md`.

### A11. The pad broker with a real emulator and more pads

Start Dolphin through the agent with the broker running and check that Dolphin lists one pad, that a mapping change during play does not make Dolphin lose the pad, and that Dolphin's rumble test reaches the client. Repeat with two clients connected, and with the client asking for a DualSense pad (`--gamepad dualsense`). The broker does not pass gyro or touchpad data; list what a DualSense loses.


### A12. What the replay buffer costs the stream, measured properly

The runs behind [../session-tooling.md](../session-tooling.md) are 36 to 40 seconds each, with the recorder on for about 20 of them. They show that wf-recorder at the stream's own size does not move the median latency, but its 95th percentile was at or above the top of the no-recorder range in every run (29.3 to 34.8 ms against 22.7 to 28.9 ms). That is too short and too few to size the cost.

On the built image, on the Mac and on the Windows PC, stream moving content for 10 minutes at the display's own mode, three times with `gamer-replay` running for the whole stream and three times without, alternating. Report median, 95th and 99th percentile latency and the frame count for each run, and save a replay once a minute in the recorder runs to see whether a save shows in the latency.

If the recorder runs are worse at the 95th or 99th percentile by more than the spread between the runs without it, try GPU Screen Recorder next. It is packaged for both architectures and has its own replay buffer (`-r 30`), but it cannot name Punktfunk's headless output; it offers only `-w portal`. That path needs xdg-desktop-portal-hyprland to pick the output without asking: set `screencopy { custom_picker_binary = ... }` in `~/.config/hypr/xdph.conf` to a script that prints the selection for the `PF-` output. Measure it the same way, at the stream's own size, and keep whichever recorder costs less. Do not shrink the recording to hide a cost.

### A13. A stream over the tailnet

Needs the user, who has to approve the arcade in their tailnet. On the built image, run the `network` procedure (through the agent, with `hostname` set), give the user the link, and after approval check that the result names the arcade's tailnet name and address. Then stream from a second tailnet device with the Punktfunk probe to the tailnet address, once on the same network and once from another network (a phone hotspot). For each, record `tailscale status` on the arcade (it says "direct" or "relay" for the peer), and the probe's median and 95th percentile latency next to a stream to the local address. Restart the environment and check that it is still in the tailnet without a new approval. Report the numbers in [../networking.md](../networking.md).

### A14. Moonlight, the browser and emulator ports over the tailnet

After A13. (1) GameStream is on in the image. Pair stock Moonlight to the tailnet address and stream. On a Linux arcade the GameStream ports are then also open on the local network, where pairing is plain HTTP; say so in the document. (2) Follow Punktfunk's browser-client guide for Tailscale (`tailscale serve`, a `ts.net` name) inside the environment and check that a browser in the tailnet streams; note what the Gamer web player would need. (3) Start RetroArch with `network_cmd_enable = "true"` and send `VERSION` to UDP 55355 at the tailnet address from another tailnet device; do the same for Azahar's RPC server on port 45987 and note which address each binds to.

### A15. Design items with no code yet (listed 2026-12-14)

These are in the design and not built. Each needs a short design note agreed with the user before code.

- **Several separate sessions on one arcade** (two games at once). See [separate-sessions.md](separate-sessions.md): the recommendation is one environment per session, the first experiment on the Mac is recorded there, and the checks still to do are listed at its end.
- **Linux arcades.** The agent has `transport = local`, but the image has no init of its own when it runs as a container, and Docker-in-Docker is ruled out.
- **Runtime delivery.** Publish the Mac and Windows runtimes in the release manifest from a reproducible build, and write the check for a new version at sign-in.
- **Browser play.** Decided by the user on 2026-12-14: browser play works only for a client on the user's tailnet or on the arcade's network. Tailscale Funnel and any relay are ruled out. Punktfunk's browser client uses WebTransport on UDP 9778 and needs a certificate the browser trusts; `tailscale serve` gives one on the tailnet. Punktfunk's client-web is deployed with Docker Compose, so check how it runs in the image without Docker.
- **Pad broker.** It does not pass gyro or touchpad data.

### A16. Screens, stop and sound with real devices (added 2026-12-14)

`testing/screens/run.sh` passed in the Mac guest with headless screens it made itself. These need a run on an image that contains `gamer-screens`:

1. Connect two devices to one session. Check that `gamer-screens list` shows two screens, that the second device gets a spare window, and that disconnecting a device leaves its window reachable on the other screen.
2. Run melonDS or Azahar in its two-window mode with two devices, and place the windows with `action` `place_window` and with a pad hotkey.
3. During a stream, run `apply` with `audio` and listen on the client. If Punktfunk's sound does not follow the default sink's volume, find the node it records from and set that instead.
4. Run `stop` on an emulator that shows a "really quit?" dialog. The result should be `running`, and the backend then cancels `launch`.
5. Run `action` and `stop` through the agent rather than by hand.

### A17. Shaders on OpenGL emulators (added 2026-12-14, rewritten 2026-12-15)

`launch` with `appearance.opengl: true` preloads the OpenGL shader hook (`docs/opengl-shader.md`). Since 2026-12-15 the hook runs the presets over the game's picture before the emulator draws it into its window. It was tested in the Mac guest with the packaged mGBA and with melonDS.

1. On the first image that contains this hook, run `testing/opengl-shader/guest-test.sh` for every OpenGL emulator Gamer supports, with `GAMER_SHADER_SOURCE_RES` set to the size of one screen and `GAMER_OPENGL_SHADER_DEBUG=1`. For each, record the line `picture texture … is shown as …` from the hook's log, and check in the `top-half` screenshot that exactly the top half of each screen of the game is tinted. Have the user look at the pictures.
2. For an emulator that gets no presets, run it with `scripts/research/gl-draw-trace/gltrace.c` preloaded and record frame 121 of the log; that shows how the emulator draws its picture.
3. Try the other screen layouts of melonDS and of each two-screen emulator, and record which get the presets.
4. Measure the frame rate and the stream latency of each with and without the presets.
5. Repeat on the Windows PC with the x86-64 image.
6. The arm64 mGBA AppImage shows a black window in the guest. Find an mGBA build for arm64 that presents with OpenGL (Arch's `mgba-qt` package does) and report the choice to the user; do not switch to a RetroArch core without asking.

### A18. Memory for a second environment (added 2026-12-14)

`procedures/boot.py` has the balloon device and sizes a guest from the memory that is free at that moment; `docs/research/separate-sessions.md` holds the measurements. Left to do:

1. Run `boot` and `shutdown` on the Windows PC through `testing/session/run.py`, and measure stream latency there with and without the balloon device (alternate the runs, at least three pairs).
2. Three more pairs on the Mac of 60 seconds each, to settle whether the device costs about 1 ms at the 99th percentile.
3. Fill the host's memory with another program and check that `boot` refuses with its message, on both hosts.
4. Run a guest for 30 minutes with an emulator and record how much of its memory is file cache. If that is large, report it; do not add a cache-dropping step without asking.

### A19. Check the Vulkan shader layer across emulators (added 2026-12-15)

A lower-cost testing model can run these checks on each Vulkan emulator Gamer supports, including PCSX2, Azahar, DuckStation, PPSSPP and Dolphin, in a guest whose image holds the [Vulkan shader layer](../vulkan-shader.md). Launch each with `ENABLE_GAMER_VULKAN_SHADER=1 GAMER_VULKAN_SHADER_DEBUG=1 GAMER_SHADER_PRESET=<top-half.slangp>` and `GAMER_SHADER_SOURCE_RES` set to the size of one screen. Record the emulator version, game and layout, and the `picture` and `measured as` lines from the log. In a screenshot, check that the tint covers exactly the top half of each screen, before and after resizing the window, and with a scanline preset that brightness changes from row to row. Check both screens on dual-screen systems. Measure uncapped frame rate with and without the layer on the same gameplay scene and flag results below 95% of the baseline. For an emulator that is not shaded, attach the file that `GAMER_VULKAN_TRACE=<file> GAMER_VULKAN_TRACE_START=300` writes. Record misses rather than adding emulator-specific rules. An emulator that supports both Vulkan and OpenGL must be checked on both, the OpenGL side with task A17; the community Azahar AppImage cannot create an OpenGL context in the Mac guest, so use another Azahar build for that.
