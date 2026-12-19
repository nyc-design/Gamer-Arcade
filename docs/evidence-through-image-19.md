# Archived measurements through image 19

These notes describe older builds, not current instructions. See [baseline 21](arcade-status.md) and the [shared board](../AGENTS.md) for corrections and open questions.

Updated 2026-12-14. This page says what exists, what has been run where, and how to run it again. The plan behind it is [production-testing-plan.md](production-testing-plan.md), and the wire contract is [../contract/README.md](../contract/README.md).

## What exists

| Part | Where | State |
|---|---|---|
| Contract, version 1 | `contract/` | Written. The backend in `nyc-design/Gamer` does not implement it yet; its stubs (Gamer pull request 23) still describe the older shape. |
| Arcade Agent | `agent/` | Enrols, subscribes, claims, verifies, runs host and environment commands, keeps a journal, recovers after a restart. |
| Procedures | `procedures/` | boot, network, mount, cache, configure, stream, launch, apply, action, stop, flush, unmount, shutdown. `launch` also turns on the shader pass and makes the emulator's first window fill the stream; `action` lists windows and places one on any device's screen; `stop` closes the emulator's windows; `apply` also sets the sound's volume. `apply` sets the pad mapping, the replay buffer and the appearance; `action` takes a screenshot, saves the replay or presses a key. Both were run by hand in the Mac guest and not through the agent. The later `stop` procedure and command cancellation are distinct. |
| Mocks | `testing/mock_backend/`, `testing/mock_webdav/` | Follow the contract and the write rules of the session WebDAV, with fault switches. |
| Image | `image/` | Adds Python, the `gamer` user's SSH key from a boot credential, and the data disk at `/var/lib/gamer`. |

## Evidence

| What | Mac (M4, arm64) | Windows PC (Ryzen 5800H, AMD GPU) | Linux |
|---|---|---|---|
| Agent builds, unit tests | CI | CI | CI, plus the full agent tests with Redis |
| Storage test, 21 cases on a real rclone mount | Passed 2026-12-14 | Not run | Not run |
| Whole session through the mock backend, 26 steps | Passed 2026-12-14 | Passed 2026-12-14 | Not run |
| A program launched by the agent, streamed to a Punktfunk client at 2400x1504 and 165 Hz | 4,038 frames in 30 s, none mismatched, latency 18.5 ms median | 3,324 frames in 30 s, none mismatched, latency 28.2 ms median | Not run |
| Shader preset on an OpenGL emulator, through the OpenGL shader hook ([opengl-shader.md](opengl-shader.md)), over the game's picture only | mGBA (packaged) and melonDS (software and OpenGL renderer, each DS screen its own pass) on 2026-12-15, library built in the guest, read from screenshot pixels by position; nobody has looked at the picture | Not run | Not run |
| Shaders in a Vulkan emulator through the [Vulkan shader layer](vulkan-shader.md), which replaced vkSlang and the C picture layer on 2026-12-15 | Dolphin (240p Test Suite) and Azahar on 2026-12-15, layer built from `32fa7cb`: the top-half tint lies on the top half of the picture, and of each of Azahar's two screens. Dolphin uncapped: 397 frames per second without the layer, 390 to 394 with a preset. DuckStation was shaded in every other frame only; the layer now measures the part of a picture that is shown, tested on 2026-12-15 with software Vulkan in the dev container only. On a GPU, DuckStation is untested and Dolphin and Azahar are not yet run again with that change. | Not run | Not run |
| The agent's connections into the guest cut during play; the program keeps running and is still cancelled afterwards | Passed 2026-12-14 | Not run (added after the Windows run) | Not run |
| Dolphin's own arm64 AppImage (development build 2609-380), served from the WebDAV, cached by SHA-256, launched by the agent with its user folder on the session's mount, streamed | Ran for the whole 30 s stream, 1,279 frames, none mismatched | Not run | Not run |
| Boot downloads the image through a release manifest (`gamer-image-2`, arm64, two parts) and the whole session then passes | Passed 2026-12-14 | Not run | Not run |
| Agent as a service, install on a clean machine | Not done | Not done | Not done |
| Session tooling: pad broker test (17 checks), screenshot, replay buffer at the stream's own size with no cost at the median. Details in [session-tooling.md](session-tooling.md) | Passed 2026-12-14, with the tools installed into a running guest | Not run | Not run |

The streamed program is `vkcube`, which starts about 6 seconds into each 30-second run, so the frame counts include 6 seconds of a still screen. The Mac used an image built on the Mac from this branch. The Windows PC used the CI build `gamer-image-2` and the agent binary from the CI release `agent-v0.1.0-rc1`.

Three faults that only Windows showed are fixed in `boot.py`: `ssh-keyscan` returned no host key, so the key now comes from the guest itself; growing the data disk file with `truncate()` wrote 64 GB of zeros; and the boot now refuses when under 10 GB of disk is free.

Not tested anywhere: a second Windows machine and a non-AMD Windows GPU through the agent, and the agent's `transport = local` path, which a Linux arcade uses.

## Running the tests

Both tests need a machine that can boot the image: a VM runtime folder and an image folder (`vmlinuz`, `initramfs.img`, `rootfs.qcow2` from `image/build-disk.sh` or a `gamer-image-<n>` release).

```sh
# Storage: against an environment that is already running. g1 is an ssh wrapper that runs its arguments as root in the guest.
python3 testing/storage/run.py --guest ~/gamer-build/g1

# Whole session: starts the mocks, enrols a fresh agent, boots the environment itself.
docker run -d --name gamer-test-redis -p 127.0.0.1:6399:6379 redis:7-alpine
(cd agent && cargo build --release)
python3 testing/session/run.py --agent agent/target/release/gamer-arcade-agent \
  --redis redis://127.0.0.1:6399 --runtime-dir <runtime> --image-dir <image>
```

On the test Mac the runtime is `~/gamer-build/rt-ringq` and the image built from this repository is `~/gamer-build/arc2`.

## Decided on 2026-12-14

- A machine becomes an arcade with a one-time code from the web app, exchanged for its own credential.
- When the backend or the WebDAV is unreachable, the game keeps running and saves wait on the arcade's data disk until they can upload.
- A command is a fixed, tested procedure plus its values as signed JSON.

## Emulators in the guest, 2026-12-15

The emulator list was run on both hosts, and the failures were traced. The branch `guest-compatibility` holds the fixes.

| Fault | Cause | State |
|---|---|---|
| Eden and Cemu fail with `VK_ERROR_OUT_OF_HOST_MEMORY` on the Mac | Their AppImages carry a Mesa older than 26.3, which does not round GPU memory sizes to the Mac's 16 KB pages, and the guest kernel refused such sizes | Fixed in the image's `virtio-gpu` module ([patch](research/patches/linux/README.md)). Tested on the M4 Mac. |
| Ryujinx aborts when a game starts on the Mac | The Mac runtime's shader check refused Ryujinx's shaders for a missing capability declaration | Fixed by a [runtime patch](research/patches/omacvm-runtime/README.md) that adds the declaration and keeps the check. Tested on the M4 Mac: a game ran for 70 s. The patched runtime is a hand-built folder on the test Mac. |
| Eden and Ryujinx are killed for lack of memory, on both hosts | A Switch emulator maps 4 GiB for the console's memory, and the guest had no swap | The image now has compressed swap in memory. Tested on the Mac with Ryujinx in a 3.9 GB guest. Not tested on Windows. |
| Swap, time synchronisation and the random seed were skipped at every boot | `build-disk.sh` left Docker's marker file `/.dockerenv` on the disk, so systemd treated the VM as a container | Fixed in `build-disk.sh`. Tested on the Mac. |
| Punktfunk does not start in an image built on Windows | A symbolic link in `image/rootfs` was checked out as a text file | The Dockerfile now creates the link. Not yet rebuilt on Windows. |
| DuckStation shows "Process Startup Failed" | The test set `APPIMAGE_EXTRACT_AND_RUN=1`, which DuckStation's AppImage does not support | Not a fault of the guest. It runs on both hosts without the variable. |

Still open from that run:

- **Eden on the Mac** gets a Vulkan device and starts the game, and then crashes about 2 seconds in, inside its own CPU emulation. The cause is not known.
- **Cemu on the Mac.** Upstream publishes no arm64 Linux build. A community arm64 build runs for 3 seconds and then asks for an image with 10 mip levels for 480 texels. The Vulkan rules allow 9, desktop drivers accept 10, and the Mac's renderer refuses it because Metal cannot create such a texture. The layer responsible is not established. A Windows run reached 60 fps, but a later attempt showed a dialog.
- **mGBA** shows a black picture on the Mac because its arm64 AppImage bundles an old `libGLESv2`; that is not a fault of the guest. mGBA's AppImage also needs FUSE 2, which the image now installs.
- **Shutdown** took 61 s because the launcher's `ssh` could not read a known-hosts path with a space in it. With the path quoted, shutdown took 3.8 s on Windows.
- **Time synchronisation** was off, because the image never enabled `systemd-timesyncd`. The Dockerfile now enables it. Not tested: no image has been built from this change yet.

## Vulkan through Venus, OpenGL through Zink or virgl, 2026-12-16

Every program in the guest renders Vulkan through Venus, and the stream's VA-API encoder stays on virgl. OpenGL has two drivers, and the guest picks one at each boot. Zink (Mesa's OpenGL on Vulkan) offers OpenGL 4.6 on Venus, where virgl stops at 4.1 on the Mac and 4.3 on Windows. But Zink only starts when the host's Vulkan driver offers everything Zink requires. Zink in Mesa 26.3.2 requires the extension `VK_KHR_maintenance5`, and the AMD driver of the Windows test PC does not have it. So Zink is used where it works, and virgl everywhere else. Nothing in the choice names a host OS or a GPU.

| Piece | What it does | State |
|---|---|---|
| `gamer-opengl-driver` (`image/rootfs/usr/lib/gamer/`) | Runs before the compositor. In a separate process it draws into a buffer with Zink and reads the buffer through a second graphics context, which is what a compositor does with a program's window. If that worked on the host's GPU, it writes `/run/gamer/drirc` with `dri_driver=zink` for `virtio_gpu`; `/etc/drirc` links to that file, so GLX and EGL in every program use Zink, also in an AppImage's own Mesa. Otherwise OpenGL stays on virgl. It writes the word `zink` or `virgl` to `/run/gamer/opengl-driver` and one line to the journal. The kernel argument `gamer.opengl=virgl` skips the test. | Tested on 2026-12-16 with the files put into a running `gamer-image-18` guest by hand, not in a built image. M4 Mac: Zink chosen, Hyprland and Xwayland on Venus, OpenGL 4.6, `vainfo` on virgl with HEVC encode, stream median 29 ms at 60 Hz and 19 ms at 165 Hz, Azahar's bundled Mesa drew the game through Zink at 60 fps. Windows AMD PC: virgl chosen in 0.5 s, because Zink gave a software renderer (that run used the first version of the test, which drew and read back in one context). M4 Mac on the runtime of 2026-12-13: the test fails, because Zink there offers no OpenGL 3.3 core context. On the Windows AMD PC the final test also says no for Zink (the software renderer cannot make the buffer), and passes on virgl, where the second context reads the drawn colour. No host has failed at the step that reads through the second context, so that step is only shown to pass. |
| Kernel argument `gamer.opengl=virgl` | Skips the test and keeps OpenGL on virgl. No launcher passes it; it is there for fault finding. | Tested on the Windows AMD PC on 2026-12-16, when the Windows launcher passed it for one day: the argument reaches the guest, `gamer-opengl-driver` logs it as the reason, and the session runs on virgl. A Zink session on a Windows GPU that can run Zink is still untested (planned on the Legion Go). |
| Guest Mesa patch `0008` ([patches](research/patches/mesa/README.md)) | Keeps VA-API on the device's own driver when the setting names Zink. | Tested on the M4 Mac with the packages that CI built as `26.3.2-g7`: Hyprland and Xwayland render through Venus, GLX and EGL (GBM, Wayland, X11) report Zink with OpenGL 4.6, `vainfo` reports the virgl driver with HEVC encode, and the stream works. An earlier version, built as `g6`, moved the compositor back to virgl and was withdrawn. |
| Mac runtime patch `virgl-gamer-proxy-import-metal.patch` ([patches](research/patches/omacvm-runtime/README.md)) | Lets the compositor's Venus context read a client's window buffer. | Tested on the M4 Mac: 20 rounds of opening and closing `vkcube` (Wayland and X11) and `glxgears` left Hyprland and Xwayland running, with no core dump, and the VM's host memory did not grow (2,907 MB before, 2,786 MB after). That is one short run, not proof that nothing leaks. |
| Windows renderer patch `0018` ([patches](research/patches/winq-virglrenderer/README.md)) | Stops AMD's Windows driver from crashing QEMU when Eden starts a game. | Tested on the AMD PC: Eden ran for 252 s, Ryujinx still ran. In runtime `gamer-runtime-r31-g14` on the fork. |

Measured on the M4 Mac in a session that runs entirely on Zink (2400x1504 HEVC stream):

| Measure | Zink session | virgl session |
|---|---|---|
| Stream latency, median, 60 Hz | 25 to 31 ms (95th percentile 44 to 48 ms) | 42 to 45 ms |
| Stream latency, median, 165 Hz | 19 ms | 19 ms |
| `vkmark` on X11 | 3,572 fps | 2,083 fps |
| melonDS, OpenGL renderer | 228 fps | 238 fps |
| `glxgears` without vsync | about 430 fps | 3,000 to 5,000 fps |

On the Windows PC (Ryzen 5800H, AMD Radeon) on 2026-12-16, with runtime `gamer-runtime-r31-g14`, this branch's procedures and Mesa `26.3.2-g7` installed into a running guest:

- The guest booted first time with 5,120 MB, which the launcher chose from 6,911 MB of free host memory.
- With the session as shipped (virgl compositor), `vainfo` reports the virgl driver with HEVC encode, and the stream ran at a median of 26.8 ms at 60 Hz and 29.8 ms at 165 Hz, where it delivered 136 frames a second.
- **Zink cannot start on this PC, and the cause is the host's Vulkan driver.** With a hand-written `/etc/drirc` that names Zink, Hyprland aborts at start (`eglInitialize`: "DRI2: failed to create screen"). A trace of the Vulkan calls showed that Zink stops after it reads the device's extensions and before it creates a device. Zink in Mesa 26.3.2 marks `VK_KHR_maintenance5` as required (`zink_device_info.py`), and a release build fails without a message. The AMD driver for this GPU (Ryzen 5800H graphics, driver 31.0.21927.6001, Vulkan 1.3.260) offers `VK_KHR_maintenance4` but not `VK_KHR_maintenance5`. That is why the guest now tests Zink before it uses it.
- In the virgl session with Mesa `26.3.2-g7`, Azahar (OpenGL, its own Mesa 26.3.1) ran at 60 fps and Dolphin (OpenGL) ran with the stream at a median of 26.7 ms at 60 Hz. Dolphin warns that the driver lacks `ARB_buffer_storage`, which virgl on this host does not offer. After the stream client disconnected and the screen went back to 1280x800, Azahar drew its picture small in the bottom-left corner, while Dolphin followed the change; the cause is not looked into.
- **A slow stream with only `glxgears` on screen.** In a fresh virgl session on this PC, with `glxgears` in a small X11 window as the only moving picture, the stream delivered 16 frames a second at 60 Hz (median latency 77 ms) and 39 at 165 Hz. With Dolphin fullscreen in the same boot it delivered 54 frames a second at 25 ms. The guest was unchanged `gamer-image-18`, so this is not from this branch. The cause is not looked into.

The built image of this branch, prerelease `gamer-image-19`, tested on both hosts on 2026-12-16 with this branch's procedures and no file put in by hand:

| Check | M4 Mac (runtime folder `rt-fix`) | Windows AMD PC (runtime `gamer-runtime-r31-g14`) |
|---|---|---|
| Boot | 10,752 MB, 4 CPUs | 5,120 MB, 8 CPUs |
| `gamer-opengl-driver` | `zink`, OpenGL 4.6 on Venus (Vulkan 1.4) | `virgl`, because Zink falls back to software there; OpenGL 4.3 |
| `Virtual-1` | off, no scanout error | on |
| `vainfo` | virgl driver, HEVC encode | virgl driver, HEVC encode |
| `fuse2`, clock sync, failed units, Hyprland config errors | present, synchronised, none, none | present, synchronised, none, none |
| Stream, `vkcube` opened after the client connected, 2400x1504 | median 12.7 ms at 60 Hz, 18.6 ms at 165 Hz | not run with `vkcube` |
| Screenshot (`grim`) while a 60 Hz client is connected | works | works |

On the Mac, `glxgears` through Zink at 165 Hz delivered about 107 frames a second at a median of 21 ms, which is the cap on very light OpenGL frames described below.

Dolphin's own frame rate on the Windows PC in the `gamer-image-19` guest, Pokemon Colosseum in a battle, read from Dolphin's render-time log (`Graphics.Settings.LogRenderTimeToFile`). These are frames Dolphin drew, not frames the stream delivered:

| Dolphin backend | Speed limit off | Speed limit on | Stream at 165 Hz, limit off | Stream median latency, limit on |
|---|---|---|---|---|
| OpenGL (virgl) | 121 fps | 59 fps | 84.5 frames delivered a second | 26.3 ms |
| Vulkan (Venus) | 123 fps | 60 fps | 81.4 frames delivered a second | 16.8 ms |

Dolphin used about one CPU core in both runs. No figure for Dolphin running directly on Windows on this PC exists yet, so the distance to native is not known. The stream delivers fewer frames than Dolphin draws when the limit is off; the cause is not found.

A second stream client gets its own screen. A window that was opened on the first client's screen is not on the second client's screen, and the second client then receives about 17 frames a second at 60 Hz and 39 at 165 Hz of an empty desktop. Those are the same two numbers as in the `glxgears` finding above, so that finding is probably a window on another screen and not a slow path; this is not yet checked on the Windows PC.

Known faults of the Zink session:

- **Very light OpenGL frames are capped near 430 fps.** The program is idle 88% of the time. Venus's window-system thread waits about 1.4 ms per frame for the frame's fence before it gives the picture to the X server, and Mesa's swap throttle waits on the same fence. melonDS, a real workload, loses 4%. The cause of the 1.4 ms is not found. It is recorded here and not being worked on until a real workload shows a loss.
- **The unused display.** Hyprland drives the virtio-gpu display `Virtual-1`, which nobody looks at. In a Zink session every page flip on it fails on the Mac host (`SET_SCANOUT_BLOB`, about 110 errors a second in QEMU's log). `hyprland.lua` therefore turns `Virtual-1` off when `/run/gamer/opengl-driver` says `zink`. Windows then sit on Hyprland's fallback monitor until a device connects. Tested on the M4 Mac: no such error in QEMU's log, and the stream works with the same latency. A screenshot taken before any device connects is not tested in that state, because the test driver keeps a client connected.
- **Custom border colours.** Metal has none, so Zink warns on the Mac that a sampler with such a colour may draw wrongly. No game has shown a wrong picture yet.
- **Latency at 60 Hz** is about two frames on the Mac in either session, against three at 165 Hz. No native figure exists to compare it with.

## Shader presets by emulator

Tested on 2026-12-16 with image `gamer-image-19` on the Mac (M4, guest through Venus on KosmicKrisp) and on the Windows PC (AMD Radeon, guest through Venus), with shader libraries built in the dev container from the branch `shader-pushed-descriptors` and copied into the running guest. The preset `top-half.slangp` tints the top half of what it is given, so each screenshot was judged by where the tint lies, never by average colour. "Correct" means that the tint covers exactly the top half of the game's picture, or of each screen, and nothing else. The image's own build of the libraries has not been run yet.

| Emulator | Vulkan, Mac | Vulkan, Windows | OpenGL, Mac | OpenGL, Windows |
|---|---|---|---|---|
| Dolphin | Correct | Correct | Correct | Correct |
| Flycast | Correct | Correct | Correct | Correct |
| PPSSPP | Correct | Correct | Correct | Correct |
| Azahar (two screens) | Correct | Correct | Correct | Correct |
| RetroArch (Gambatte core) | Correct | Correct | Correct | Correct |
| DuckStation | Invalid test setup | Correct | Invalid test setup | Correct |
| PCSX2 (x86-64 only) | No build for arm64 | Correct | No build for arm64 | Correct |
| ARMSX2 (arm64 only) | Correct | No build for x86-64 | The tint is placed correctly, but the game's picture is black without the hook too | No build for x86-64 |
| Ryujinx | Correct | Correct | Vulkan only | Vulkan only |
| melonDS (two screens in one texture) | OpenGL only | OpenGL only | Correct | Correct |
| mGBA | OpenGL only | OpenGL only | The arm64 AppImage shows an empty window without the hook too, see below | Correct |
| SameBoy | OpenGL only | OpenGL only | Correct | Correct |
| ares | OpenGL only | OpenGL only | Correct | Correct |
| Eden, Cemu, RPCS3, Vita3K | Not judged: the emulator did not reach a game in the test | Not judged, same | Not judged | Not judged |

What stands behind the table:

- **Frame rate and stream latency with a preset on were not measured in this round.** The only figure is Dolphin on Vulkan on the Mac from 2026-12-15: 390 to 394 frames per second with a light preset against 397 without the layer.
- **mGBA on the Mac.** The arm64 AppImage of mGBA 0.10.5 carries its own `libGLESv2.so.2` without the `libGLdispatch.so.0` it was built with, prints "Unrecognized OpenGL version" and shows an empty window, with and without the hook. The `mgba-qt` package of Arch was shaded correctly in the Mac guest on 2026-12-15. The precise cause remains open. Keep the official AppImage as the acceptance case.
- **DuckStation on the Mac** reached gameplay after removing the test driver's `APPIMAGE_EXTRACT_AND_RUN` override. The shader cases still need a valid run.
- **Eden, Cemu, RPCS3 and Vita3K** did not yield shader results. Windows Eden lacked correctly staged keys. The Mac Cemu signal 4 came from the wrong recompiler. See [the separate remaining failures](gaps.md).
- **Judged by position by a program; looked at by eye only in part.** Seen by eye in this round: Azahar OpenGL (both hosts), Flycast OpenGL (Mac), DuckStation Vulkan and OpenGL, ares (Windows), RetroArch Vulkan (Mac). The scanline presets were not run in this round.

- **RetroArch on Vulkan was tested with one core only**, Gambatte, whose 16-bit picture RetroArch converts with a compute shader. A core with a 32-bit picture takes another path in RetroArch (an image written through mapped memory). The layer has a rule for that path, but no test has exercised it.

Found on the way: `apply` failed when an emulator that was killed had left its control socket behind, because nothing listens on such a file. `apply` now deletes a socket that refuses the connection and goes on (in the branch; **not yet run in a guest**).

Found on the way: a cancelled command could live for 90 seconds, because the command's unit had systemd's default stop timeout. Azahar ignores the request to end, so its window stayed on the screen during the next game. The agent now starts each unit with a stop timeout of 10 seconds (in the branch, unit test only; **not yet run in a guest**).

## Known gaps

- **A real game and its save.** Dolphin ran the homebrew program Swiss, which writes no save, so no Dolphin save has gone through the mount to the server yet. Dolphin was started with `--user {mount}/users/dolphin` and `APPIMAGE_EXTRACT_AND_RUN=1`; whether the folders it created there stayed local was not checked. The shader layer was not turned on in this run.
- **The session's display.** `stream` arms Punktfunk pairing and returns the PIN. Placing an emulator's window on a session's own Punktfunk output, and two sessions at once, are not done.
- **Runtime in the manifest.** The manifest download is tested for the image only. No runtime is published in a manifest yet: the Windows runtime is a release on the fork, and the Mac runtime is a hand-built folder. See [release-manifest.md](release-manifest.md).
- **Service and installer.** The agent runs from a terminal. On Mac and Windows it must run in the signed-in desktop session, because the virtual machine needs the GPU.
- **Fault cases not yet tested:** the guest restarting during play, the WebDAV going away during `cache`, and an expired command.

The remaining work is listed with instructions in [research/deferred-tasks.md](research/deferred-tasks.md), tasks A1 to A15.

- **Reaching an arcade.** Tailscale in the image joins the user's tailnet; see [networking.md](networking.md). Tested only up to the approval link.

- **Image with the session tooling.** The image that holds the pad broker, the replay buffer and Mesa build `26.3.2-g3` is built by CI after this change merges. No test has run on that image yet.
