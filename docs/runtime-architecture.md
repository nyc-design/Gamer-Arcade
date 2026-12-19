# The arcade platform

**Goal:** A standard Linux application should get the same GPU capabilities and near-native performance on an arcade as on the underlying hardware. Use one image definition for arm64 and amd64 on macOS, Windows and Linux. Aim for at least 95% of matched native rendering **and** streaming throughput across most desktop hardware. Latency, smoothness, picture quality and input response must also be indistinguishable in play. A high frame count alone cannot establish that.

## What runs where

The [Arcade API contract](../contract/README.md) separates the backend's session decisions from the host agent. One lightweight agent verifies signed commands and reports results. Procedures handle the environment and session. The guest runs commands as systemd units, not through a second agent.

| Host | Current execution path | Graphics and hardware encoding |
|---|---|---|
| Apple silicon | OmacVM's patched QEMU boots arm64 Linux. | Venus forwards Vulkan to KosmicKrisp on Metal. Video uses VideoToolbox. |
| Windows x86-64 | The Windows QEMU fork boots amd64 Linux. | Venus forwards Vulkan to the host driver. Video uses Media Foundation. |
| Linux | The [isolated amd64 trial](test-matrix.md#linux-spot-prerequisites) mounts the shared image read-only under the host kernel. The agent still checks an existing user session. | A Tesla T4 passed native GPU readback and direct hardware HEVC capture. This does not establish support for other hosts. |

In the VMs a boot probe tests buffer sharing with Zink (OpenGL over Vulkan). The fallback is virgl. VA-API video stays on virgl in either case. A successful probe does not certify complete GPU functionality. Do not select drivers by application, machine or vendor. Keep hardware encoding vendor-neutral, without CPU frame copies or software fallback.

## Session boundary

1. The backend selects a [release manifest](release-manifest.md). Host procedures check resources and prepare the environment. The agent reaches the VM over SSH or uses the local Linux transport.
2. The session WebDAV supplies applications, games, tools and user files. The guest mounts it with rclone, caches packages and applies configuration. Do not install emulators on the host or bake them into the image.
3. Unmodified Punktfunk provides virtual displays, input, capture and streaming. Hyprland composites windows. Optional OpenGL and Vulkan passes shade the game picture, not the entire desktop.
4. Stop the application, flush pending writes before unmounting, then shut down the environment. Verify saves by reopening them in a new session.

## Development rule

**Integrate maintained components first.** Compare the pinned code, upstream fixes and supported configuration against the failing user action. Check [patch ownership](arcade-status.md#upstream-reuse-and-patch-ownership-2026-12-18) before taking responsibility for another fork. A downstream change needs an independent regression, a user benefit and a test for removing the change. See the [delivery standard](delivery-standard.md#use-upstream-first).

For Linux isolation, compare [Wolf](https://github.com/games-on-whales/wolf) before writing a container session manager. For streaming, compare [Sunshine](https://github.com/SunshineStream/Sunshine) before adding an encoder or transport. Neither comparison replaces the need to prove accelerated graphics inside the Mac and Windows guests. Do not change the approved stack or add dependencies without review.

Use the [assigned Backlog.md task](../AGENTS.md) and [paired matrix](test-matrix.md). Reuse valid results and run the affected checks on changed inputs. Preserve the original candidate. Do not repeat the whole campaign for a documentation change or assume a single emulator needs a new driver patch.
