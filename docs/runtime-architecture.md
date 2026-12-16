# The arcade platform

**Goal:** A standard Linux application should get the same GPU capabilities and near-native performance on an arcade as on the underlying hardware. Use one image definition for arm64 and amd64 on macOS, Windows and Linux. Aim for at least 95% of matched native rendering **and** streaming throughput across most desktop hardware. Latency, smoothness, picture quality and input response must also be indistinguishable in play. A high frame count alone cannot establish that.

## What runs where

The [Arcade API contract](../contract/README.md) separates the backend's session decisions from the host agent. One lightweight agent verifies signed commands and reports results. Procedures handle the environment and session. The guest runs commands as systemd units, not through a second agent.

| Host | Current execution path | Graphics and hardware encoding |
|---|---|---|
| Apple silicon | OmacVM's patched QEMU boots arm64 Linux. | Venus forwards Vulkan to KosmicKrisp on Metal. Video uses VideoToolbox. |
| Windows x86-64 | The Windows QEMU fork boots amd64 Linux. | Venus forwards Vulkan to the host driver. Video uses Media Foundation. |
| Linux | The local transport checks an existing user session. Deployment of an isolated image on an ordinary Linux host is outstanding. | Direct host GPU access is the target, not a verified result. |

In the VMs a boot probe tests buffer sharing with Zink (OpenGL over Vulkan). The fallback is virgl. VA-API video stays on virgl in either case. A successful probe does not certify complete GPU functionality. Do not select drivers by application, machine or vendor. Keep hardware encoding vendor-neutral, without CPU frame copies or software fallback.

## Session boundary

1. The backend selects a [release manifest](release-manifest.md). Host procedures check resources and prepare the environment. The agent reaches the VM over SSH or uses the local Linux transport.
2. The session WebDAV supplies applications, games, tools and user files. The guest mounts it with rclone, caches packages and applies configuration. Do not install emulators on the host or bake them into the image.
3. Unmodified Punktfunk provides virtual displays, input, capture and streaming. Hyprland composites windows. Optional OpenGL and Vulkan passes shade the game picture, not the entire desktop.
4. Stop the application, flush pending writes before unmounting, then shut down the environment. Verify saves by reopening them in a new session.

## Development rule

**Measure the platform before changing it.** Freeze one [candidate](arcade-status.md), run the [paired matrix](test-matrix.md) across all three host families and record every [gap](gaps.md). Review shared causes and tradeoffs together before changing code. A blocker is evidence to collect, not permission to tune one application. After review, change the smallest shared layer, test the failure, check other hosts for regressions and repeat the matrix under a new candidate ID.
