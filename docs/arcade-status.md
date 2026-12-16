# Arcade status

Updated 2026-12-14. This page says what exists, what has been run where, and how to run it again. The plan behind it is [production-testing-plan.md](production-testing-plan.md), and the wire contract is [../contract/README.md](../contract/README.md).

## What exists

| Part | Where | State |
|---|---|---|
| Contract, version 1 | `contract/` | Written. The backend in `nyc-design/Gamer` does not implement it yet; its stubs (Gamer pull request 23) still describe the older shape. |
| Arcade Agent | `agent/` | Enrols, subscribes, claims, verifies, runs host and environment commands, keeps a journal, recovers after a restart. |
| Procedures | `procedures/` | boot, network, mount, cache, configure, stream, launch, apply, action, stop, flush, unmount, shutdown. `launch` also turns on the shader pass and makes the emulator's first window fill the stream; `action` lists windows and places one on any device's screen; `stop` closes the emulator's windows; `apply` also sets the sound's volume. `apply` sets the pad mapping, the replay buffer and the appearance; `action` takes a screenshot, saves the replay or presses a key. Both were run by hand in the Mac guest and not through the agent. `stop` is not written; stopping a session is cancelling its launch command. |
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

Still open:

- **Eden on the Mac** gets a Vulkan device, starts Pokémon Legends Z-A and crashes about 3 s in. Not the guest's fault on the evidence of 2026-12-15: the crash also happens with Eden's Null renderer, the NCE crash is heap corruption found in `malloc` after Eden logged an invalidation of code at address 0, and the Dynarmic crash is the JIT's `UNREACHABLE()` in `RegAlloc::ValueInfo`. The guest has 4 KB pages, 48-bit addresses and the host thread pointer was intact. Ryujinx runs the game. Whether Eden fails only on this game is not shown: the Games folder has no other Switch title to try.
- **Cemu on the Mac**: Cemu 2.6 (the packaged aarch64 AppImage) predates Cemu's AArch64 recompiler, so it emits x86-64 code and dies with SIGILL. A nightly of upstream main with the AArch64 recompiler (pkgforge-dev `Cemu-AppImage-Enhanced`, commit fa7a265e0) runs Pokkén Tournament about 3 s on the multi-core recompiler, then stops because the host renderer refuses an image with 10 mip levels for 480 texels (at most 9 are valid; `src/venus/vkr_image.c` in OmacVM's renderer). Cemu does not stop for the missing fillModeNonSolid, wideLines or depthBounds. Tested on the M4 on 2026-12-16.
- **OpenGL on the Mac** is virgl, version 4.1. Zink (`MESA_LOADER_DRIVER_OVERRIDE=zink`) gives 4.6 and runs Azahar's OpenGL renderer with a correct picture, but it is slower than virgl in most loads: every Vulkan window is copied on the CPU on QEMU's main thread (vkr's no-copy path covers only Mesa's PRIME buffer, and KosmicKrisp now offers DRM modifiers), the guest's swap throttle waits out the whole guest-host round trip each frame, and KosmicKrisp's `vkCmdBlitImage` makes mipmap generation slow. On 2026-12-15 melonDS's OpenGL renderer ran at 40 fps on Zink against 365 on virgl. `boot.py` now sets OmacVM's `OMACVM_GPU_UNLOCKED=1` and `OMACVM_VK_WINDOWS=iosurface`, which raised Zink in an A/B on the M4 (melonDS 17 to 40 fps, glmark2 terrain 168 to 199, build 1,217 to 1,769) and left virgl unchanged within noise. Tested on the M4 Mac only.
- **One Vulkan path on the Mac** (compositor, XWayland and every OpenGL program on Zink) was tried on 2026-12-16. On the shipped renderer the compositor loses its Venus context at the first client window: the renderer's proxy does not pass a Metal heap from one context to another (`proxy_context_attach_resource`), and a virgl buffer cannot reach Venus at all. With the test patch in `docs/research/patches/omacvm-runtime/virgl-gamer-proxy-import-metal.patch`, and Punktfunk allocating its capture buffers through Zink while VA-API stays on virgl (a test shim; Mesa has no per-API driver override), windows, fullscreen and the stream work: 0 mismatched frames, 60 Hz latency 25 ms against 45 ms with the virgl compositor, 165 Hz equal. Vulkan programs are faster, but OpenGL programs that virgl can run are 1.5 to 12 times slower than on virgl (glxgears 419 against 5,055), and melonDS on Zink varies between 29 and 268 fps from run to run. Not adopted; tested on the M4 only.
- **mGBA on the Mac**: its AppImage needs `libfuse.so.2`, which the image lacks (only FUSE 3); with `fuse2` installed it runs but its picture is black (X11) or grey (Wayland). Cause found on 2026-12-16: the AppImage bundles an old libglvnd `libGLESv2.so.2` (Debian 11) without the matching `libGLdispatch`; removing that file from the extracted AppImage, or `LD_PRELOAD=/usr/lib/libGLESv2.so.2`, gives the picture under Zink. Arch's `mgba-qt` 0.10.5 shows the picture as well. The image should carry `fuse2`, and mGBA needs a repacked or newer build.
- **Stream latency on Windows** was 81.5 ms at the median at 60 Hz, against 28.2 ms at 165 Hz the day before. Both are about 4.5 frames, which points to a queue of fixed depth. No controlled comparison has been run yet.
- **Shutdown on the Mac** took 61 s because `shutdown.py` passed the known-hosts path unquoted: SSH split `Application Support` at the space, refused the host key, the poweroff never ran, and the procedure killed QEMU after 60 s. Fixed in `shutdown.py` and `boot.py`. With the quoted call the guest powered off in 3 s on the M4 (run by hand; not yet through the agent).
- On Windows, none of the fixes above has been tested, and no shader case has been run.

## Known gaps

- **A real game and its save.** Dolphin ran the homebrew program Swiss, which writes no save, so no Dolphin save has gone through the mount to the server yet. Dolphin was started with `--user {mount}/users/dolphin` and `APPIMAGE_EXTRACT_AND_RUN=1`; whether the folders it created there stayed local was not checked. The shader layer was not turned on in this run.
- **The session's display.** `stream` arms Punktfunk pairing and returns the PIN. Placing an emulator's window on a session's own Punktfunk output, and two sessions at once, are not done.
- **Runtime in the manifest.** The manifest download is tested for the image only. No runtime is published in a manifest yet: the Windows runtime is a release on the fork, and the Mac runtime is a hand-built folder. See [release-manifest.md](release-manifest.md).
- **Service and installer.** The agent runs from a terminal. On Mac and Windows it must run in the signed-in desktop session, because the virtual machine needs the GPU.
- **Fault cases not yet tested:** the guest restarting during play, the WebDAV going away during `cache`, and an expired command.

The remaining work is listed with instructions in [research/deferred-tasks.md](research/deferred-tasks.md), tasks A1 to A15.

- **Reaching an arcade.** Tailscale in the image joins the user's tailnet; see [networking.md](networking.md). Tested only up to the approval link.

- **Image with the session tooling.** The image that holds the pad broker, the replay buffer and Mesa build `26.3.2-g3` is built by CI after this change merges. No test has run on that image yet.
