# Arcade status

Updated 2026-12-15. This page says what exists, what has been run where, and how to run it again. The plan behind it is [production-testing-plan.md](production-testing-plan.md), and the wire contract is [../contract/README.md](../contract/README.md).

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
| The agent's connections into the guest cut during play; the program keeps running and is still cancelled afterwards | Passed 2026-12-14 | Not run (added after the Windows run) | Not run |
| Dolphin's own arm64 AppImage (development build 2609-380), served from the WebDAV, cached by SHA-256, launched by the agent with its user folder on the session's mount, streamed | Ran for the whole 30 s stream, 1,279 frames, none mismatched | Not run | Not run |
| Boot downloads the image through a release manifest (`gamer-image-2`, arm64, two parts) and the whole session then passes | Passed 2026-12-14 | Not run | Not run |
| Agent as a service, install on a clean machine | Not done | Not done | Not done |
| Session tooling: pad broker test (17 checks), screenshot, replay buffer at the stream's own size with no cost at the median. Details in [session-tooling.md](session-tooling.md) | Passed 2026-12-14, with the tools installed into a running guest | Not run | Not run |
| Task A16 on `gamer-image-8`: two devices' screens, melonDS's two windows placed by `action`, sound volume followed by the client, `stop` on Dolphin's quit dialog, `action` and `stop` through the agent. Details and findings in [research/test-results-2026-12-14.md](research/test-results-2026-12-14.md) | Ran 2026-12-14; pad hotkey on a real device not tested | Not run | Not run |
| Task A17 on `gamer-image-8`: an appearance shader on mGBA and melonDS through Zink (`appearance.opengl: true`). Details in [research/test-results-2026-12-14.md](research/test-results-2026-12-14.md) | Partly run 2026-12-14, also on a local g4 build through the installed agent: mGBA fails to start with Zink (Qt finds no EGL config); melonDS starts and vkSlang runs, but only on a 32x32 swapchain, and the picture is unchanged; frame rate and latency not measured | Not run | Not run |
| Emulator matrix on main 8ca0205: 16 emulators (arm64 AppImages), each plain and with `top-half.slangp` on Vulkan and OpenGL, through the agent and the session WebDAV. Details in [research/test-results-2026-12-14.md](research/test-results-2026-12-14.md#emulator-matrix-on-main-8ca0205-mac-2026-12-15) | Run 2026-12-15. Shader shows on SameBoy (OpenGL), Dolphin (Vulkan), PPSSPP and Flycast (both), Azahar (Vulkan), melonDS (OpenGL, red and blue swapped). Guest failures without any shader: Vulkan on Venus in Eden, Ryujinx and Cemu; OpenGL/EGL in Azahar; mGBA shows no picture; DuckStation stable does not start. Hook does not find Dolphin's or ares's picture; layer silent in ARMSX2 and RetroArch | Plain runs only, 2026-12-15, on CI `gamer-image-16` ([details](research/test-results-2026-12-14.md#emulator-matrix-on-main-8ca0205-windows-pc-2026-12-15-plain-runs)): 16 of 18 emulators open a window, including Cemu on Vulkan, Azahar on OpenGL, DuckStation, Mupen64Plus and DeSmuME. Eden and Ryujinx are killed by the guest's out-of-memory killer; Vita3K's firmware install fails. An image built locally on Windows has no working Punktfunk (a symbolic link becomes a file). Shaders not run | Not run |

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

## Known gaps

- **A real game and its save.** Dolphin ran the homebrew program Swiss, which writes no save, so no Dolphin save has gone through the mount to the server yet. Dolphin was started with `--user {mount}/users/dolphin` and `APPIMAGE_EXTRACT_AND_RUN=1`; whether the folders it created there stayed local was not checked. The shader layer was not turned on in this run.
- **The session's display.** `stream` arms Punktfunk pairing and returns the PIN. Placing an emulator's window on a session's own Punktfunk output, and two sessions at once, are not done.
- **Runtime in the manifest.** The manifest download is tested for the image only. No runtime is published in a manifest yet: the Windows runtime is a release on the fork, and the Mac runtime is a hand-built folder. See [release-manifest.md](release-manifest.md).
- **Service and installer.** The agent runs from a terminal. On Mac and Windows it must run in the signed-in desktop session, because the virtual machine needs the GPU.
- **Fault cases not yet tested:** the guest restarting during play, the WebDAV going away during `cache`, and an expired command.

The remaining work is listed with instructions in [research/deferred-tasks.md](research/deferred-tasks.md), tasks A1 to A15.

- **Reaching an arcade.** Tailscale in the image joins the user's tailnet; see [networking.md](networking.md). Tested only up to the approval link.

- **Image with the session tooling.** The image that holds the pad broker, the replay buffer and Mesa build `26.3.2-g3` is built by CI after this change merges. No test has run on that image yet.
