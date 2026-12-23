# Arcade evidence log · 2026-12-23

Use the [shared Backlog.md board](https://github.com/nyc-design/Gamer-Arcade/tree/backlog/backlog/tasks) for current status, assignments and acceptance criteria. This log records evidence at specific revisions. Earlier links to `gaps.md` refer to the archived tracker. Follow [AGENTS.md](../AGENTS.md) and the [test matrix](test-matrix.md) rather than historical instructions.

**The matrix uses `21-upgrades2` for local session tests, not for performance acceptance.** Image 21, the original agents and the frozen Mac runtime are unchanged. Use the [Gamer-Arcade Windows release](https://github.com/nyc-design/Gamer-Arcade/releases/tag/gamer-runtime-windows-fec7df5) and build the procedures from the runner's checkout. Keep `21-loopback1` at `e80cfa3` for replay. Keep earlier [matrix](test-matrix.md#run-the-harness) rows separate. The [cross-host decision](gaps.md#cross-host-decision-december-17-2026) authorized shared platform fixes. Keep `21-storage2` and `21-storage3` unchanged as references.

## PS3 and Vita package checks, 2026-12-23

At `9ae23ea` the [matrix runner](test-matrix.md#ps3-and-vita-inputs) added RPCS3 and Vita3K setup without changing the image or `21-upgrades2` procedures. A Linux check streamed all four upstream AppImages for RPCS3 `33afa21f` and Vita3K `7546104e` without executing them. Each SHA-256 matched its pin and each 64-bit ELF header identified the expected machine (62 for x86-64 or 183 for ARM64).

All 62 matrix tests passed. The tests exercised guest setup with synthetic inputs and simulated installer processes. They covered missing system files and fonts after a zero exit, changed packages and firmware, title layout, renderer arguments and cleanup. No authorized firmware, guest startup, gameplay or clean-start Rice comparison was tested. Citra and the ARM64 Mupen64Plus and DeSmuME packages remain unverified.

A later staging check on both hosts verified the existing RPCS3 and versioned Vita3K AppImage hashes. The original Vita3K packages were preserved. The PS3, Vita system and Vita font update headers passed the local format checks. The two new updates matched the checksums in the published download paths and the independently downloaded copies. This does not verify installation. All 63 matrix tests passed with the versioned Vita3K selection, including the case where the original file is also present.

The PS3 system and Vita font downloads used HTTP after certificate name mismatches. Matching download checksums and independent copies do not authenticate the transport. The original Vita system update was already present.

At `8c9daa4` a Windows-hosted x86-64 guest on the g11 image installed Vita3K system files and fonts. The guest verified the staged title and removed the disposable files. The archived Citra CLI linked and returned help with exit 0. Mupen64Plus and its bundled plugins, including Rice, had no missing linked libraries. Its help command returned 1 with output. Neither command tested gameplay. Citra is not enabled. E07 is retired under PR #105, not a pass.

RPCS3 `33afa21f` wrote the system library and logged successful installation of firmware 4.93, then failed during process teardown with exit 143. At `bbe8b32` the Windows guest verified a fresh installation with the [narrow teardown warning](test-matrix.md#ps3-and-vita-inputs) and removed the disposable files. The installer still exits abnormally. All 64 local matrix tests passed, including rejection of stale logs, other builds and missing library files. All four Windows trials flushed, unmounted and shut down. The guard reclaimed their disks.

At `06c9d16` the M4 hosted two 3 GiB ARM64 guests on g11. The archived Citra CLI linked and returned help with exit 0. The Fedora Mupen64Plus 2.6.0 launcher and plugins including Rice linked, but the core could not resolve `liblirc_client.so.0`. A private staging path mismatch stopped the first trial before firmware installation. After correcting the trial paths, RPCS3 verified the installation with the same teardown warning as on Windows. The guest removed the temporary firmware. The host memory pressure check stopped the trial before Vita3K, so ARM64 Vita installation remains unverified.

Both guests flushed, unmounted and stopped. Both disk guards reported no immediate increase in free space. A later check found neither disk and measured 106.18 GB free, back at the starting level. No game, stream or clean-start Rice comparison ran on either host.

## Verified VM upgrades and explicit rollback, 2026-12-23

**TASK-43.** On Linux arm64, `5fa2e4b` passed 69 storage and 53 matrix tests. The 13 generated procedures matched `21-upgrades1` (`8ca58e5dd6a75d484821782bd153f285a9bbb32ef05a9aa744245e7c02997517`). Tests used real file downloads and extraction with simulated host, QEMU and SSH responses. They covered interrupted and corrupt downloads, changed cached files, a sibling session, a guest reporting the wrong version and explicit rollback. A failed upgrade never launched an older version.

The manifest checks at `4fd41fb` reproduced the previous manifest bytes for images 21 and 38 with Windows runtime `fec7df5`. A separate Linux run during implementation downloaded the published amd64 files into an empty temporary cache. Selecting image 21 downloaded four files including the runtime. Selecting 38 downloaded three image files. Selecting 21 again reused the verified installation without downloading any payload files. The trial removed its cache afterward. This run preceded the final cleanup and reconnect guards.

The release selections came from local test parameters. These results do not establish backend deployment, native VM startup, or publication of a new release. No desktop or cloud host was used.

The combined procedures after PR #103 use `21-upgrades2` (`01af1b4d97415af5aead7788809c4628f24d3b6c5cac3a53f6e9e8c45124c197`). All 72 storage tests and 53 matrix tests passed. A simulated interruption after SSH pinning rejected a retry with a different manifest. Retrying the original manifest recovered the same guest and recorded its installations for rollback. The startup time added by hashing cached files was not measured.

## Interrupted boot and open saves, 2026-12-23

Windows compared `bff25ac` with `10f3744` (`21-storage4`) using the `aff0aed` agent and the same g11 image, renderer and process-local driver as the [independent session trials](#independent-vm-sessions-2026-12-23). The signed test boot paused immediately before or after endpoint publication so the mock could cancel the real agent job. Before the change, cancellation just before publication left a detached guest that neither boot nor shutdown could recover. The test had to power it off through its pinned SSH connection.

With the changed procedures, signed shutdown stopped an unpublished guest. In separate cancellations, boot retry kept the same guest, active disk and snapshot on both sides of publication. The pending guest passed graphics admission before becoming available. A persistent marker and an unrelated file survived reboot. Without an SSH pin, a live reservation still blocks reuse. The separate three-boot storage check recovered a package and pending save after a forced exit left a 22,544,384-byte scratch file. No snapshot remained after shutdown.

With a synthetic save held open, rclone reported no queued uploads, active uploads or errors. The server had no file, but the old flush reported success. The new flush refused while the file was dirty and succeeded after close. A separate 4 MiB upload remained cached when the mock went offline and the test stopped rclone abruptly. Unmount refused while offline. After recovery the server and a fresh mount both matched the original SHA-256. All five disposable disks were released and their identity backups verified. These local checks do not measure cold and warm reads, stalls or memory use for a large game over remote WebDAV.

## Independent VM sessions, 2026-12-23

Windows at `aff0aed` used the matching agent, `21-sessions1` procedures, g11 image `401b6c33`, renderer `c6d303dc` and process-local Vulkan library `bcc242da`. Two signed boot requests arrived together. Both VMs passed the hardware check with a test limit of 3,072 MB each. The agent restarted and found the same two guests. Each guest wrote a different value to the same relative save path on its own mock WebDAV. Shutdown refused a mounted session even with `force`. With 1,440 MB available, a third boot failed for lack of memory. Local tests separately covered low commit and failed graphics admission.

Two mGBA `d1ffd5840` instances showed changing guest pictures at 1280×720 and 1024×768. Only the guest receiving streamed controller input reported a pad and buttons 304 and 305. Both clients decoded stereo Opus. Both guest audio monitors had non-silent game sound. With separate 797 Hz and 1327 Hz signals, the respective frequency amplitudes were 3021/36 on the first monitor and 246/3043 on the second. Stopping the first session and repeating its shutdown left the second game moving with sound. These checks did not measure client audio separation or verify two physical controllers.

Both two-VM trials flushed, unmounted and reclaimed both disks. The three-boot storage check also recovered its synthetic pending save after interruption and reclaimed its disk. The short trials do not measure long-session cache growth or matched balloon cost. The [contract](../contract/README.md#running-in-the-environment) requires per-session boot, connection reporting and shutdown. The test used the signed mock because the backend at `7f23f1d` still uses arcade-wide lifecycle commands.

## Enrollment on Linux arm64, 2026-12-23

**TASK-13.** At `68e7ff4`, the built agent enrolled against the local mock and subscribed to Redis. The agent moved an existing credential to `enrollment.json` and subscribed again after restart. The credential bytes stayed identical and the file mode was `0600`. The agent tests also verified authenticated claims after migration and a forced restart, rejection of invalid state and precedence when both filenames exist.

The mock rejected ten malformed requests without consuming the code. The same code then worked once. Unknown and reused codes returned `403`. Requests in the frozen arm64 and x86_64 formats worked on the mock's legacy route. The agent passed formatting and Clippy checks, 33 default tests and 26 tray library tests. The existing real-systemd test was ignored. The storage and matrix suites passed 57 and 52 tests respectively.

This was not a deployment or desktop test. [Gamer PR 29](https://github.com/nyc-design/Gamer/pull/29) at `7f23f1d` defines the request and response, but its enrollment handler still returns `501`.

## Windows disk recovery, 2026-12-23

**TASK-35.** The Windows NTFS run of [verify_vm.py](../testing/storage/verify_vm.py) at `e60c4de` passed three boots on the Ryzen 5800H. Two image 21 attempts failed during startup. The successful run used the verified local g11 guest, renderer `52fe127` and process-local Vulkan manifest. The loaded renderer path and hash matched. This is not a pass for image 21.

The first clean shutdown reduced allocation from 341,311,488 to 206,831,616 bytes. Interrupting the second boot left 341,245,952 bytes allocated and a 22,806,528-byte snapshot. The third boot recovered the snapshot. Both restarts preserved enrollment, the cached test package digest and the synthetic pending save with its dirty marker. The last shutdown reduced allocation from 341,311,488 to 206,962,688 bytes. Removing the fresh disk returned exactly 206,962,688 bytes to the host. Both identity backups matched. No trial VM, mock, command or snapshot remained active.

The original NTFS replacement failed with access denied under lock. At `e01f0d3`, both retained 8 GiB test disks passed the logical comparison and kept their identities. NTFS reported 6,356,992 allocated bytes each instead of 207,159,296. Host space varied independently. The second replacement recorded a net loss of 782,336 free bytes, so the guard did not count that operation as verified host reclamation.

An independent full SHA-256 check on a 301-range NTFS fixture preserved the disk, configuration, enrollment and pending command. Allocation fell by 67,108,864 bytes and host free space rose by 20,332,544 bytes. On Linux ext4 a separate offline fixture returned 33,538,048 bytes with matching hashes. All 16 Windows host-storage tests and 56 Linux storage tests passed. The new three-boot check has not run on macOS.

## Host storage accounting, 2026-12-22

**TASK-35.** On Linux, `8430183` reduced a disposable disk from 16,781,312 to 20,480 allocated bytes. Host free space increased by 16,760,832 bytes. The contents matched byte for byte after replacement. The [recovery tests](../testing/storage/test_host_storage.py) also covered refusal of open disks, failed replacement, pending commands and identity preservation. The storage (54), matrix (52), image (15) and controller broker (7) suites passed.

The [local build wrapper](../image/README.md#building) reported Linux daemon memory and preserved a wrapped failure code of 7. The Docker retention preview found no eligible artifacts. Selection and the Mac footprint parser used fixtures. No Docker artifacts were removed. The [trial storage checks](test-matrix.md#trial-storage-and-recovery) still need repeated boots on additional machines and filesystems. The new Mac and Windows host paths have not been run natively.

## Eden station gameplay, 2026-12-22

**E10 and C1.** The official Eden `3726c5790d` GCC build restored a Pokémon Legends Z-A station save in a fresh profile on Vulkan on both the M4 Mac and Windows desktop. On the Mac, the player resumed from an autosave and walked to dialogue. On Windows, the player walked down the platform and made a manual save. The changed save matched its exported digest after restoration on a new boot. The player then walked from the saved position to the Talk prompt.

The Windows run used `3284c98`, `21-scanline1`, the local g11 image and renderer `52fe127` with a process-local Vulkan implementation. Both Vulkan sessions passed the first-draw and loaded-library checks. Each used DMA-BUF capture and one VA-API encoder without reported fallback or journal faults. Decoded HEVC showed movement and the save confirmation. These keyboard trials did not measure performance or streamed controller input.

The official OpenGL build showed the same failures on both hosts. GLSL produced a black station. SPIR-V showed vertical bands even though the Talk prompt responded on Windows. The December 22 gameplay exception extends the Mac decision to Windows only. OpenGL did not pass. Recheck the exception when the Eden pin changes.

## Streamed controllers and replays, 2026-12-22

The M4 ran the `57ff2d7` guest with the `daaec07` runtime and stock Punktfunk 0.49.0 clients over loopback. The guest used hash-checked files mounted over the installed versions, not a rebuilt image. These were functional checks, not latency measurements.

The broker at `1fbb6f7` passed 21 uinput checks and 24 with a streamed Xbox pad. The same game-side effect produced identical low and high rumble values on two successive connections without another upload by the game. mGBA opened the broker pad. Directional input, a live A-to-Start remap and the reset matched the existing gameplay pictures. Two simultaneous clients had separate Xbox and DualSense pads. Changing from Xbox to DualSense did not switch the running game to the new pad.

With a DualSense connected first, mGBA opened `hidraw` instead of the broker. Restricting the streamed source and relaunching made mGBA open the broker instead. A fresh guest with the `2c579db` rule passed `udevadm verify` and all 31 connected-pad checks. The client received rumble. Separate motion and touch events were observed, but game-level analog control and two-player assignment remain unverified.

The previous replay join failed on backwards audio timestamps. With `dd55319`, two signed saves from a 30-second buffer produced 2400×1504 HEVC clips with 1,201 and 1,087 frames. VideoToolbox decoded both through the end with FFmpeg's `-xerror`. The AAC tracks averaged −19.7 and −20.0 dB. Four earlier clips after client changes decoded but contained silence. The cause of the silence was not isolated.

In a 206-second sample the recorder held 29–30 open files. A separate 660-second stream included game stops and relaunches. Across 62 samples over 594 seconds, Punktfunk held 120–122 files and the recorder rose from 30 to 56, then stayed at 56. At 56, 32 descriptors were DMA buffers. The recorder kept seven sync files and eight render nodes. The same recorder and host still held 56 and 121 files respectively near disconnect. This does not establish a leak or a stable upper bound across repeated launches.

## Headless package compatibility, 2026-12-21

The arm64 build of the [headless patch](#headless-refresh-pacing-2026-12-20) used the Arch `0.16.0-2` recipe and produced `aquamarine 0.16.0-2.1` as a `.pkg.tar.xz` archive. The newer package requires `libdisplay-info.so.4`. Upgrading that library alone left the g11 Venus driver unable to find `libdisplay-info.so.3`. The published g11 amd64 and 32-bit Venus packages also reference version 3. The image builds the original version 3 library separately rather than redirecting requests to version 4.

In disposable copies of both g10 and g11 arm64 containers, all 38 Aquamarine package files were present. With both library versions installed, `gamer` loaded Aquamarine, Venus and Mesa EGL and ran `Hyprland --version` with immediate symbol resolution. The package also installed and loaded when rebuilt against the original version 3 dependencies. These container checks did not test amd64 execution.

**Packaged M4 gameplay.** A fresh guest used image `57ff2d7` and Mac runtime `daaec07`. The guest compositor loaded the complete arm64 Aquamarine library `1ae74c88aa80` from package `cfe9c2ec17a9` alongside both display libraries. The loader used a temporary library directory, not the earlier method override. The mapped libraries included Venus. This verified the staged package, not a newly assembled disk image.

The [60 Hz regression](../scripts/research/guest-bench/headless-pace.sh) at `80730b8` passed at 59.94 FPS on a 2400×1504 headless output. On the same 1920×1280, 60 Hz game scene as the [baseline](#m4-allocator-lifetime-and-shader-cost-2026-12-20), Azahar Vulkan kept VSync enabled and the speed limit at 100%. After warm-up, all 60 unshaded readings averaged 99.83% speed and 29.92 FPS. The median reported frame work was 1.84 ms and the 95th percentile was 2.11 ms. The character moved and returned at both ends of the minute. The VM reported no stalls. The launcher needed cancellation after the stop timeout. The original save hash matched and the guard reclaimed the disk after flush, unmount and shutdown. This single local run did not measure streaming or input-to-display latency.

## Headless refresh pacing, 2026-12-20

TASK-30 isolated a shared timing issue in Aquamarine 0.16.0 on the M4. On a 60 Hz headless output, Hyprland 0.57.2 can request the next frame while the current frame callback is running. Aquamarine used the actual wake-up time for that request and restored the intended deadline too late. The [headless patch](research/patches/aquamarine/0001-headless-frame-deadline.patch) sets the deadline before notifying listeners. Idle outputs and timers that missed a full interval restart from the current time. No application settings or physical outputs change.

The private arm64 control replaced only the scheduling method in the guest compositor. With image `57ff2d7`, Mac package `daaec07` and a 1920×1280 output, the same 1,200-frame Wayland `vkcube` FIFO run improved from 50.04 to 59.98 FPS. In separate traces, median presentation notification intervals fell from 20.35 to 16.63 ms. The 95th percentile fell from 23.44 to 21.85 ms, so some variation remains. Hyprland's alternate scheduler alone gave 50.05 FPS.

With default VSync and a 100% speed limit, an unshaded Azahar Vulkan minute on the corrected clock averaged 99.83% speed and 29.92 FPS. Median reported frame work was 2.25 ms, compared with 17.43 ms in the earlier three-run baseline below. Movement and return were visible at both ends. A separate uncapped Vulkan minute on the original clock averaged 275.35% speed and 82.38 FPS with shorter button presses. Neither observation measures input-to-display latency or a streamed result.

Use `sh scripts/research/guest-bench/headless-pace.sh 60` in an idle guest to check that FIFO stays near 60 FPS without forcing unlimited presentation. Retire the patch when the distribution library maintains the requested cadence under load and restores normal-speed VSync gameplay without the patch. The method control is not a packaged image test.

## M4 allocator lifetime and shader cost, 2026-12-20

**TASK-30.** Uncapped Azahar OpenGL aborted OmacVM during Metal allocator destruction, including with Metal validation enabled. The [driver patch](research/patches/omacvm-runtime/README.md#metal-command-allocator-lifetime) in `daaec07` keeps each recording's storage exclusive and paces submitted work. Exclusivity alone exhausted the Venus host memory budget. The clean arm64 package passed the pinned driver suites and signature checks. The [regression](../hosts/macos/test-allocator-lifetime.c) from `51b2a80` used eight allocators for eight recordings instead of one, then completed a queue wait signaled by the recording thread. All four modifier checks matched all 4,096 pixels each.

The VM loaded the packaged OmacVM, KosmicKrisp `e30ba08875fc` and virglrenderer `209d60751a23`. Under uncapped OpenGL load one pool released 12,266 allocators with a peak of six live. No pool reported a ceiling wait or failure. The VM and graphics context survived. We excluded the uncapped series from timing because the faster movement sometimes entered a dialogue. We also excluded earlier runs on a different package.

**Normal-speed comparison.** The M4 on AC used runner `ee90c9c`, image `57ff2d7`, Azahar 2127.1 and the preset from `c1f1265` at 1920×1280 and 60 Hz. Each configuration restored the same full save in a separate profile. The API indicator, Zink renderer log for OpenGL and mapped libraries confirmed the paths through Venus. The plain runs loaded neither hook. The disabled and active runs loaded the matching OpenGL `daa8ecce9abe` or Vulkan `a4119770403a` library. Only the active runs showed 240 scanline cycles on both panels.

After a 30-second warm-up, each configuration ran three 60-second samples. Each sample repeated two left and two right inputs every four seconds. All 72 pictures from the first and last cycles matched the expected direction more closely than the opposite direction. This demonstrates movement and return, not equivalent input latency. The VM reported no stalls. Both shader mounts were removed, the original save hash matched, and the guard reclaimed the test disk after flush, unmount and shutdown.

Each FPS value averages 60 rounded Azahar readings. The range is the minimum to maximum run mean. Speed is relative to the game's target, not native hardware. Work time is Azahar's frame statistic, not a GPU timer or input latency.

| API and hook | Mean FPS by run | Median FPS | FPS range | Median speed | Median work by run (ms) | Median work (ms) |
| --- | --- | ---: | --- | ---: | --- | ---: |
| OpenGL, absent | 29.917, 29.917, 29.917 | 29.917 | 29.917–29.917 | 99.83% | 2.755, 2.745, 2.390 | 2.745 |
| OpenGL, disabled | 29.917, 29.917, 29.900 | 29.917 | 29.900–29.917 | 99.82% | 2.835, 2.790, 2.825 | 2.825 |
| OpenGL, active | 29.917, 29.917, 29.917 | 29.917 | 29.917–29.917 | 99.83% | 2.940, 2.630, 2.920 | 2.920 |
| Vulkan, absent | 28.633, 28.633, 28.717 | 28.633 | 28.633–28.717 | 95.63% | 17.440, 17.430, 17.395 | 17.430 |
| Vulkan, disabled | 28.717, 28.683, 28.667 | 28.683 | 28.667–28.717 | 95.83% | 17.405, 17.420, 17.430 | 17.420 |
| Vulkan, active | 28.667, 28.550, 28.650 | 28.650 | 28.550–28.667 | 95.60% | 17.440, 17.515, 17.435 | 17.440 |

The scanlines showed no consistent FPS loss against the plain controls. OpenGL stayed near the cap, so these readings cannot establish uncapped headroom. Vulkan ran about 4% below target even without the layer. No display stream, native comparison or input-to-display timing was performed.

## Scanlines at native resolution, 2026-12-20

For TASK-9, TASK-55 and TASK-57, the M4 used the [shared preset](session-tooling.md#scanlines-on-opengl-and-vulkan) from `c1f1265`. Both trials verified the same WebDAV shader and preset hashes. The private controller reused runner `ee90c9c` (`21-recovery3`), image `57ff2d7` and runtime `e292ed3`. These were guest captures, not `21-scanline1` matrix scores. Neither trial streamed or measured performance.

**Eden Vulkan.** The old preset produced a gradient at 1920×1080. On the same restored station scene in `3726c5790d`, Eden mapped Venus and Vulkan layer `a4119770403a`. With the new preset, all 540 pairs of rows alternated in brightness before and after restoring the effect and during movement. Compared with the disabled picture, median channel gains were 1.00 and 0.75 on alternating rows. With the preset off, both row groups averaged 102.54. After resizing to 1280×800, all 360 pairs in the 720-row picture alternated. Both 40-row borders stayed black.

**Azahar OpenGL.** The process mapped Gallium, Venus and hook `daa8ecce9abe`. Both panels of the restored game showed 240 cycles in the wide layout, including after movement. The rotated layout showed 400 and 320 cycles and black side borders. Both layouts lost their peaks when disabled and regained them when restored.

On both APIs a missing preset failed and the next valid load succeeded. The applications needed cancellation after the stop timeout. Both sessions flushed, unmounted and shut down. The guard reclaimed both test disks and the original save hashes matched.

## First draw and layered rendering, 2026-12-19

TASK-4 tested guest `57ff2d7` with the [Layer patch](research/patches/mesa/0011-zink-fragment-layer.patch) from `950d515` (SHA-256 prefix `5f84ebff`). On the Ryzen 5800H the installed Windows Vulkan implementation lost the first point even without a query. The isolated AMD 25.8.1 implementation passed with the same system driver. The DLL version and reported Vulkan version were identical across passing and failing implementations. Selecting only a manifest loaded two AMD drivers. Disabling the switchable graphics layer in the isolated process left one verified driver and renderer `52fe127`. With that driver, stock g10 passed the point but read red twice from the layered test.

With the Layer correction, the M4 (`ebfee51`) and Windows guest each rendered one white center pixel and preserved all 24 blue neighbours without a warm-up. Separate processes passed texel views, 15/16/17/31/32/33/513/1 samples and red then green. Both hosts presented moving Vulkan and OpenGL over 2400×1504 HEVC with direct DMA-BUF and VA-API. No CPU path was reported. These checks do not measure throughput.

On the M4, runner `2263524` and mGBA `d1ffd5840` restored a save, accepted movement and menu input, and wrote a new 131,088-byte save. A fresh guest loaded only that save. All seven captures matched the [reference](#mgba-gameplay-on-the-m4-2026-12-19) pixel for pixel. Movement, the menu and the shader were reversible. Both streams decoded with motion and both sessions exited cleanly. The [matching Windows gameplay test](#mgba-gameplay-on-windows-2026-12-19) used the same candidate. These were staged libraries, not the packaged g11 image or the production launcher.

The M4 image at `8ce97c2` used the published arm64 g11 package from `30f6711`. All 112 provider links resolved to the packaged files. The `gamer` user loaded EGL, GLX and Venus through the provider. The library hashes matched the earlier disk at `55d5d79`.

With `21-draw3`, the guest portion of the Windows first-draw check passed over SSH on the M4. Separate processes passed the point, texel, query and layered checks above without staging replacement libraries. `vkcube` and `glxgears` mapped the packaged guest drivers. Both runs used the verified `ebfee51` host libraries. Both produced moving 2400×1504 HEVC over Wayland DMA-BUF with one VA-API open per stream and no reported CPU path. The Mac run did not exercise Windows driver selection or rejection.


## Windows first-draw admission, 2026-12-20

The amd64 image at `1b09fd1` used the published g11 packages. All 111 Mesa provider links matched. The `gamer` user loaded EGL, GLX and Venus. At first, the check started while the guest still reported temporary virgl. Punktfunk was active but Xwayland had no socket. EGL failed even with the verified driver. `87ee890` (`21-draw5`) waits for the socket before loading EGL and attempts the draw only once.

On the 5800H, the signed boot procedure rejected the installed Vulkan implementation for a failed point or sample count. The VM powered off without publishing a descriptor or leaving a snapshot. A new launch with the separately configured manifest loaded only the verified AMD 25.8.1 Vulkan library and renderer `52fe127`. The 5,120 MiB guest reported `first_draw_verified`. Separate processes passed the original no-clear point, all 24 untouched neighbours, texel views, 15/16/17/31/32/33/513/1 samples and red then green. No guest libraries were replaced.

`vkcube`, `glxgears` and mGBA `d1ffd5840` mapped the packaged drivers. Each presented moving 2400×1504 HEVC over Wayland DMA-BUF with one additional VA-API open and no reported CPU path. QEMU used the video engine. Both control rows passed. At teardown `glxgears` returned 1. The guest journal showed no crash or GPU reset. mGBA restored the [Windows save](#mgba-gameplay-on-windows-2026-12-19). Continue, gameplay, movement, return, the menu and dismissal matched all six unshaded reference pictures exactly. Decoded frames distinguished Continue, gameplay and movement. The interactive row remains unscored. These checks did not exercise the separate PR 90 shader change or establish Eden compatibility.

## Hidden screens in a Vulkan texture, 2026-12-20

The TASK-57 regression test uses one 256×386 texture with two 256×192 screens. Only the lower screen is visible. Before the fix, the Vulkan layer kept trying to measure the upper screen and used 256×192 for both. At `558dcd5`, the [measurement order](vulkan-shader.md#size-and-turn-of-each-screen) let the lower screen take its 800×600 display size while the upper screen retained its default size.

All nine Vulkan release tests passed locally. This is a test of screen selection and placement, not a hardware or timing result. The Azahar Vulkan trial used separate textures and the melonDS trial used OpenGL. Neither exercises this Vulkan case.

## Output resize placement, 2026-12-20

On the M4 guest, `testing/screens/run.sh` at `a498b81` passed 16 checks and failed all five checks that required a half-screen window to follow a resolution change. The windows kept their original 1024×960 rectangles when the output shrank from 2048×960 to 1600×800, leaving part of the right window off screen.

With `gamer-screens` and the reloaded Hyprland configuration from `07f0836`, all 21 checks passed. Both windows followed their halves at 1600×800 and 1920×1080 without another placement command. At 1600×900 the left window kept its custom 500×400 size and the right window filled its half.

The test used two headless outputs and two Wayland `vkcube` windows in an existing guest, not a rebuilt image. For TASK-54, the owner accepted the shared guest placement checks without a separate two-device trial. These checks did not verify physical client reconnects or sound during gameplay.

## Dual-screen shader layouts, 2026-12-20

The M4 used the [same guest, runtime and signed procedures](#live-shader-changes-2026-12-20) and verified the two PR 89 libraries before launching games. These checks used only the guest output. They do not measure stream latency or establish native performance.

**Azahar 2127.1 (TASK-9, TASK-55 and TASK-57).** On both OpenGL and Vulkan, a fresh profile restored Pokémon X from a copy of the full save tree. Directional input changed the town scene while the other screen remained visible. At 1920×1280 the game screens were 751 and 500 rows high. Each showed a 240-cycle scanline pattern. With the layout turned on a 1280×1920 output, the panels showed 400 and 320 cycles. On both APIs, the peaks disappeared when disabled and returned after restoration. Tint covered the upper half of each displayed panel, not the upper half of the whole window. Side borders stayed black.

The OpenGL status bar showed zero frames per second in several black captures during a load, including with the preset off. Only later captures with the field visible counted as gameplay. Some Vulkan gameplay captures reported 95–97% speed. Neither observation isolates shader cost.

**Separate OpenGL windows (TASK-55).** With `256x192` as the source resolution, melonDS 1.1 showed each screen in a separate 1024×960 window on the same guest output. The original hook rejected both presets because each window showed just one region of the shared texture. At `8facdf9`, the hook [keeps the visible screen's index](opengl-shader.md#two-screens-in-one-texture). The guest verified the replacement arm64 library against SHA-256 `61e6aa971b3beaf65519da259af71e437936946738da57ea60bc75c9a7567668` before launch.

Both windows accepted tint and scanline changes. On the animated title screen, each 1024×768 picture showed 192 cycles, zero when disabled and 192 after restoring the preset. The default test profile had no keyboard bindings.

A fresh guest used the same verified library with explicit keys. Input advanced the opening dialogue in Pokémon Platinum. Reducing the output from 2048×960 to 1600×800 left both windows at 1024×960, clipping the pictures. Reapplying the existing left and right placements resized each window to 800×800. This was not automatic reflow.

Each resized picture occupied rows 111–710. Tint covered rows 111–410 in each window and left the outer borders unchanged. Both pictures showed 192 cycles, lost that peak when disabled and regained it on restoration. Advancing the controls guide changed only the first picture. A click on the second screen's No button changed both pictures.

**Combined window regression.** In a single 1600×1536 window with the changed hook, both 757-row pictures showed tint on their first 379 rows. The 192-cycle peak disappeared and returned independently on both pictures. Advancing the guide changed only the first picture. The guest journal reported no application crashes during this session. These results cover the interactive introduction, not overworld movement or play on two client devices.

## Live shader changes, 2026-12-20

On the M4, signed `21-recovery3` commands from `ee90c9c` exercised the g10 guest with the `e292ed3` runtime and a guest-only output. A missing preset returned success on both RetroArch OpenGL and Vulkan with the RGB565 core. The renderer then reported an error. Restoring the real scanline preset returned failure even though the next status showed the correct preset running. Both renderers attributed the previous frame's result to the next settings.

At `46aae50`, the control reply uses the version from the completed frame. A new preset list clears the preceding status. An unconfirmed load must not inherit a successful status from another window. Release builds of both libraries, formatting, Clippy and all 23 Rust tests passed in the Linux workspace. The new regression covers a late window result, an unsupported context, a failed load and a successful replacement.

**RetroArch (TASK-23).** The original libraries ran Pokémon Blue with Gambatte (RGB565) and SameBoy (XRGB8888) on both OpenGL and Vulkan. The shader control identified the presentation API separately from the core format. Input changed 2,254 to 4,459 pixels across the four cases. After resizing to 1280×720, the 160×144 game occupied 800×720 pixels. All four captures showed tint at x=240–1039 and y=0–359, with no tinted pixels outside that rectangle. The scanlines repeated every five output rows. The 144-cycle component disappeared when disabled and returned after restoring the preset.

**Live replacement (TASK-55 and TASK-57).** A fresh M4 guest verified and temporarily mounted both arm64 libraries from `46aae50`. Gambatte on Vulkan reported a load error for the missing preset. SameBoy on OpenGL reported a draw error because no preset was loaded. Both commands failed as expected, and the first valid replacement succeeded on each API. Input changed 4,459 pixels in each case. Both captures retained the exact 288,000-pixel tint region after resizing. The 144-cycle component fell to zero when disabled and returned on both APIs.

| Library | SHA-256 of the tested arm64 file |
| --- | --- |
| OpenGL | `daa8ecce9abe3512a16e0b3027853db3e519522a5111b885820f2d213507eefb` |
| Vulkan | `a4119770403a72a92b5852a6157d43d17b8c28838e08d9243978ba924f87d45a` |

**Two screens (TASK-9).** The same OpenGL build ran melonDS with the matrix hardware recipe and `256x192` per screen. The [earlier small window](opengl-shader.md#two-screens-in-one-texture) could not resolve individual scanlines. At 1600×1536 and 1536×1200, the two stacked screens each occupied 757 and 589 rows respectively below a 22-row menu. Each screen showed tint in its own upper half. The side borders stayed black. Both screens had a distinct 192-cycle peak in row brightness before disabling and after restoring scanlines. With the preset off, the peak disappeared on both screens at both sizes.

These checks used guest captures, not a published image, a client stream or a timing comparison. They do not cover separate DS windows, DeSmuME or every rotated layout. The [M4 mGBA development build](#mgba-gameplay-on-the-m4-2026-12-19) already had separate placement evidence.

## Live session actions and restart, 2026-12-20

The M4 ran signed mock commands from `3404adb` on the g10 guest with the `e292ed3` runtime. The `21-recovery3` procedure digest was `a5cb2983e1d5f32365a0b4cee2fac4a722ff5bf4163920307d3885def1f16fa1`. A temporary guest bind supplied the exact recorder from `1425796`. This was not a rebuilt image, a client stream or a latency test.

**TASK-45.** During Pokémon X on Vulkan, the broker changed the virtual pad's south button to east for both press and release. The running shader reported the top-half preset and then confirmed it was disabled. Screenshots reached WebDAV. On two stops, the procedure reported a new game window. After checking the quit question, the test sent the player's answer to that address through `shortcut`. The game exited with code zero both times without cancellation, including once with the default 20-second deadline.

The original recorder produced two frames despite a successful upload. The direct MPEG-TS muxer rejected a hardware HEVC packet. A Matroska pipe restored continuous recording, but including an open segment broke hardware decode at the last frame. With only completed segments and a requested keyframe interval of 60 frames, two uploaded 1600×1000 HEVC clips with AAC decoded through the end on VideoToolbox. Their video durations were 7.97 and 9.93 seconds for an eight-second request. Segment boundaries are approximate. Saving waits for the current segment to close.

**TASK-44.** The agent refused an expired action. Two concurrent mounts wrote different bytes to the same relative name on independent mock servers. One mount flushed while the other was offline. After reconnection the other upload succeeded, and a fresh guest read the correct bytes. The second session could not capture or remap the active desktop. These checks cover separate storage and refusal of conflicting controls, not simultaneous multi-VM gameplay. After a clean unmount, the VM shut down with a signed test command still running. The replacement boot had a different identity and the agent reported the old command as `lost` with no exit code.

## Shared session recovery and package retention, 2026-12-20

The M4 ran signed mock commands through the agent on the existing g10 Linux image with 4 GiB requested and the Mac package from `e292ed3`. The new logic lives in the guest procedures. These runs did not use the production Arcade API or change the host virtualization code.

At `fdc0cfa`, a game process wrote a save and its child aborted. The wrapper exited zero, but the launch procedure reported a failure with signal 6 from the same command's journal. With WebDAV offline, flush reported one pending write and unmount refused to delete it. After reconnection, flush uploaded the file. A second session read identical bytes and launched cleanly. A separate unresponsive program was still running after a one-second graceful stop request. The response took 1.64 seconds including command delivery. The agent then cancelled the launch. A zero retention limit left no packages after unmount.

On the same revision, Azahar 2127.1 ran Pokémon X from the package store using Vulkan. A fresh profile saved in Vaniville Town. The game did not close within ten seconds, so the agent cancelled the launch before the successful flush. The second session verified the exact 415,232-byte main file before launch but returned to language selection. A third fresh profile restored the complete save tree, including the archive metadata and extra data. All four files matched. The game resumed, accepted input and displayed the original save time and location. This proves a restore with the full tree, not which individual companion files are essential.

With a 1 GiB retention limit, the active emulator and game used 2,233,011,171 bytes. Evicting strictly by age sometimes removed the emulator before the 2 GiB game, even though the game could never fit. At `ee39a41`, two independent sessions on the M4 each retained only the 85,527,523-byte emulator after unmount. The WebDAV mock recorded one emulator request across both sessions. The game needed 32 range requests each time. A second cache request during each session fetched neither file again. The three disposable trials shut down and passed the private disk guard.

Local generated-procedure tests also exercised changed hashes, concurrent session references, low disk space, invalid upload replies and interrupted environment publication. The publication tests use simulated processes. They do not prove active-file sharing or snapshot reclamation on a Windows host.

## Windows alternate conversion texture, 2026-12-22

**Windows host capture to send measured 11.44 ms median and 19.01 ms p95** over 1,872 timings in seconds 30–90. The [single-texture control](#windows-with-the-main-display-clock-2026-12-21) measured 11.58 and 26.35 ms. The second texture helped when Media Foundation still held the previous input. The median remains above 10 ms. Neither recording measures controller to display.

At `1def25d`, renderer trial `0031` let the producer prepare a compatible free texture without waiting for the previous tracked sample. On the renderer clock, early conversions covered all 1,442 fresh releases in seconds 30–90, up from 1,384 of 1,507. In 90 cases the previous input had not retired at producer submission. All 90 used the other texture. For those overlapping inputs, median time from VA receipt to conversion completion fell from 1.876 to 0.124 ms. Median producer submission to coded feedback fell from 17.12 to 15.64 ms in that group, but rose from 10.72 to 10.91 ms across all fresh releases. Producer submission to VA receipt still took 3.26 ms at the median. Keep the alternate for private testing only.

The probe timed 6,965 of 6,982 pictures with no mismatches. All 6,984 renderer transfers reconciled, including 1,392 reuses. The decoded recording changed in 38 of 96 samples. The test kept the same restored save, display libraries, guest driver, normal pacing and 2400×1504 hardware HEVC at 60 Hz. Both loaded modules matched. The guest reported Wayland DMA-BUF and no CPU path. There were no conversion rejections or completion event warnings. The storage guard reclaimed the disk.

The gameplay row was unmatched. One system copy sample overlapped the primary window. Across 49 shared seconds with only QEMU in nearby GPU samples over the whole session, the median was nearly unchanged at 12.07 versus 12.06 ms. The p95 fell from 20.62 to 16.78 ms. Only 13 shared seconds qualified in the primary window.

The compiled regression failed on the pinned series through `0030` and passed with `0031`. The [worker and renderer build](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50987505125) passed without publication. Only the renderer DLL changed in the verified 169-file runtime copy.

A separate test enabled Zink render pass tracking (`ZINK_DEBUG=rp`) only in Hyprland. The probe exited after 35.3 seconds of warmup and sampling. The renderer rejected 53 direct conversions with `E_UNEXPECTED`. The trace reconciled 709 accepted transfers, but only one of ten decoded samples showed broad changes. Exclude the invalid run, retain the disk and leave render pass tracking at its default. The rejection does not identify which source precondition failed.

## Windows native capture and encoder controls, 2026-12-22

**The [gameplay control](#windows-with-the-main-display-clock-2026-12-21) remains at 11.58 ms median from host capture to send.** The native reference measured 10.10 ms from the successful capture request to the last loopback datagram. Neither result measures controller to display. The difference does not isolate virtualization overhead or establish a hardware limit.

No guest or QEMU ran during the native tests. The same Windows adapter decoded 48 moving gameplay pictures into GPU textures before timing. A 2400×1504 window presented the loop at 60 Hz. Windows Graphics Capture acquired only that window. A GPU copy, D3D11 conversion to NV12 and a checked fence preceded hardware HEVC encoding through Media Foundation. The receiver verified the datagrams after each timed send. Unlike the guest, this test did not run the game live or send with Punktfunk. The Windows presentation stamps were ahead of retrieval, so timing started at the capture request.

Each run lasted 96 seconds. Seconds 30–90 contained 3,535, 3,556 and 3,540 timings. Medians were 9.84, 10.10 and 10.25 ms. The corresponding inclusive p95 values were 17.29, 17.52 and 17.64 ms. All three saved clips decoded with motion. Only the test and desktop appeared in GPU samples. The short loop sent about 44 Mbit/s of coded payload despite the requested 17.326 Mbit/s. Do not use the request as measured throughput.

At branch revision `74a2a4b`, separate native GPU surface tests kept the same source pictures and bypassed window capture. Enabling the transform's low-latency property and explicitly setting the mean bitrate after negotiating media types each reproduced the control's first 145 coded pictures byte for byte. Neither change materially reduced latency. Reducing encoder effort to zero saved less than 0.2 ms and reduced fidelity in the separate synthetic comparison. The combined low-latency and zero-effort test had another GPU user. A one-frame buffer request still sent about 42 Mbit/s and did not improve the median.

An explicit video encoder bind on the NV12 texture appeared faster in isolation. A 96-second test alternated 48-picture blocks in both orders on one transform. Timing began after allocation and used the existing GPU pictures directly. Across 3,601 samples in seconds 30–90, the median through the final datagram differed by only 0.013 ms. Both configurations used the same conversion and completion checks. All 5,760 inputs returned their expected timestamps. The first 145 coded pictures matched the control. An earlier attempt failed to serialize its measurements and was excluded. Keep the current texture flags and encoder settings.

## Windows compositor command order, 2026-12-22

Disabling Zink command reordering only in Hyprland did not help. The first run had 5,024,496 kB of guest memory and the guest killed the game for lack of memory. Keep that disk and exclude the run. The second run required at least 7,300 MiB available before sizing and at least 5,540,000 kB inside the guest. It received 5,540,588 kB.

With the [same display clock](#windows-with-the-main-display-clock-2026-12-21), capture to send measured 11.98 ms median and 31.95 ms p95 over 1,961 timings in seconds 30–90. The probe timed 6,850 of 6,894 pictures, all 6,895 transfers reconciled and 41 of 95 samples changed. Over 70 shared seconds with only QEMU in nearby GPU samples, the median rose from 11.72 to 12.01 ms. The guard reclaimed the second disk. Keep the default Zink configuration.

On the renderer clock, 1,384 fresh releases in the control took a median 3.07 ms from producer submission to the VA request. In the slowest 5% by producer-to-feedback duration, that interval rose to 6.00 ms. The corresponding hardware acceptance-to-notification medians were 6.04 and 6.47 ms. With reordering disabled, the producer-to-VA median rose to 3.18 ms across 1,489 fresh releases. The capture client waits for the producer fence before publishing the picture. It also waits for conversion before requesting encode. Earlier GPU conversion overlaps part of the first interval, so adding the native conversion time would count work twice. The probe and renderer lack a shared picture identifier. Do not pair their slowest pictures by position or subtract their timestamps.

## Windows GPU queue notification comparison, 2026-12-21

**Keep the [main display clock control](#windows-with-the-main-display-clock-2026-12-21).** The guest returned from GPU submission calls sooner, but the next submission took longer to begin. The [isolated build](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50766004557) at `4437a2a` passed its compiled registration and teardown tests. All 175 runtime files matched the build. QEMU registered the Windows Hypervisor Platform (WHPX) notification port, kept the renderer completion event and removed the port at shutdown. Remove trial patch `0038` and leave the launcher unchanged.

A guest trace on the original runtime found 43 capture windows with a matching compositor poll and scheduler wake. The median time from poll entry to wake was 1.833 ms. From wake to poll return it was only 0.034 ms. The nearest DMA fence signal preceded wake by 0.002 ms, but the trace did not establish the fence identity. The interval before wake includes GPU work and delivery. It is not a measurement of GPU execution alone.

The following unmatched runs used the same game, save, display libraries, guest driver, normal pacing, early conversion and 2400×1504 hardware HEVC at 60 Hz. The probe window covers seconds 30–90 after the first timed picture. The counts in the last three columns cover each full recording.

| GPU notification path | Window timings | Host capture to send, median / p95 | Timed / total pictures | Reconciled transfers | Changed / sampled pictures |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original with guest trace | 2,009 | 12.25 / 25.48 ms | 5,741 / 6,422 | 6,424 | 44 / 88 |
| QEMU `ioeventfd=on` | 1,630 | 11.66 / 23.82 ms | 7,606 / 7,612 | 7,615 | 25 / 105 |
| The same option with the WHPX port | 2,091 | 11.71 / 23.91 ms | 6,236 / 6,653 | 6,656 | 46 / 92 |

The second VA submission ioctl returned in a median 447, 14.5 and 13 microseconds respectively. The gap from its return to the next submission grew from 0.476 to 1.532 and 1.937 ms. These are short guest samples, not paired pictures. Across 63 shared seconds with only QEMU observed on the GPU, the WHPX port increased median capture to send from 11.45 to 11.92 ms compared with `ioeventfd` alone. Against the untraced control over 72 shared seconds, the median changed from 11.93 to 11.96 ms. Two system copy samples overlapped the WHPX primary window.

The independent renderer trace also showed no gain. For new releases that used early conversion, median producer submission to VA receipt was 3.07 ms in the untraced control and 3.14 ms with the WHPX port. Across the control's 1,384 such frames, the median from producer submission to coded feedback was 10.58 ms. Even counting only producer submission to VA receipt and encoder dequeue to output notification on each frame gave a median of 9.57 ms. That calculation excludes other required work and is not a lower bound for a different implementation. It does not measure controller response.

The first private notifier mock stopped before boot because its test fixture was missing. The corrected copy verified both mock scripts and their test fixtures. All three gameplay runs verified the loaded modules, used Wayland DMA-BUF without a reported CPU path and recorded no conversion rejection or event fallback. The storage guard reclaimed all three disks.

## Windows with the main display clock, 2026-12-21

**Windows host capture to send measured 11.58 ms median and 26.35 ms p95** across 1,867 timed pictures in seconds 30–90. This was an unmatched gameplay test, not a controller-to-display measurement. The probe timed 7,252 of 7,391 pictures. All 7,392 renderer transfers reconciled. The recording changed in 33 of 102 samples.

The task branch merged `53a6e2d` at `282ab80`. The Windows runtime sources match `34dc0d7`. The private direct-video guest used the verified amd64 Aquamarine and display library from image 36 over session WebDAV. The compositor mapped both libraries and Venus. The [60 Hz FIFO regression](../scripts/research/guest-bench/headless-pace.sh) passed at 59.48 FPS in an isolated run. That run's stream probe exited before launch. The next attempt stopped at the disk space guard. Both state disks were retained. Lossless compression of earlier padded recordings restored headroom without changing their SHA-256 digests.

The successful run kept early GPU conversion, the same save, normal pacing and 2400×1504 HEVC at 60 Hz. Over 154 shared seconds with only QEMU in nearby GPU samples, the median fell from 12.27 to 11.79 ms compared with the [earlier timing control](#windows-inline-conversion-timing-2026-12-21). The p95 fell from 20.20 to 19.33 ms. These comparisons do not validate a packaged branch image.

With the same clock and early conversion, the [retained-buffer driver](#windows-guest-capture-buffer-reuse-2026-12-20) at `70551ed` reduced repeated attachments from 7,389 to 60. The primary window measured 11.40 ms median and 24.22 ms p95 over 2,007 timed pictures. But across 85 shared seconds, the median changed from 11.85 to 11.83 ms and p95 rose from 17.10 to 17.35 ms. Among pictures with positive queue time in the primary window, the median rose from 11.87 to 11.98 ms. Keep the current driver without extra references. The probe timed 6,836 of 7,119 pictures. All 7,121 transfers reconciled and 37 of 98 samples changed.

Both gameplay runs verified the loaded graphics modules and the VA driver. Wayland DMA-BUF reported no CPU path. Neither run rejected a conversion or fell back to timer polling. The guard reclaimed both disks.

## Windows compositor completion, 2026-12-21

A private guest trace on `34dc0d7` measured 112 DMA-BUF exports by the capture thread in four seconds. All 112 fences were immediately readable. Export through poll took 16.5 microseconds at the median. The implicit wait must stay in place for pending writes. A second trace included the compositor. In 62 windows matched by guest timestamps, the compositor submission thread spent a median 2.62 ms in poll before capture delivery. That interval includes guest scheduling and does not measure GPU execution alone.

The first trace attempt returned only a length. The next two runs used smaller result records. All three verified both modules and reconciled the transfers without a reported CPU path or event fallback. The recordings changed in 46 of 90, 44 of 92 and 45 of 88 samples. The guard reclaimed all three disks. The compositor trace measured 12.57 ms median and 27.33 ms p95 from host capture to send across 1,946 timed pictures in seconds 30–90. It was unmatched.

With `VN_PERF=no_timeline_sync` on the compositor, Mesa kept the device timeline and exported sync files but omitted its separate guest timeline sync objects. Capture to send measured 10.54 ms median and 19.48 ms p95 over 2,179 pictures in the same window. The probe timed 7,668 of 7,697 pictures. There were no mismatches, CPU transfers reported or event fallbacks. Both modules matched, all transfers reconciled and 32 of 106 decoded samples changed. The guard reclaimed the disk. Only five compositor trace windows matched, so the shorter wait cannot be attributed to one syscall.

That apparent improvement did not reproduce. In seconds 40–60, 496 of 660 timed pictures had a positive queue interval below 0.5 ms. The independent renderer clock still measured median producer submission to VA request intervals of 2.75 and 2.58 ms in its corresponding ten-second windows. These are separate clocks and populations. The direct capture path can substitute delivery time for a missing or implausible presentation timestamp. The recording does not retain that choice. Do not credit the short queue interval as a faster compositor copy.

The repeat without syscall tracing measured 11.74 ms median and 25.98 ms p95 across 1,970 timed pictures in seconds 30–90. One conversion was rejected. Across 38 shared seconds with only QEMU observed on the GPU, p95 increased from 20.53 ms in the control to 22.28 ms. Keep the standard timeline configuration. The stream changed in 37 of 89 samples. The guard reclaimed the disk.

## Windows release fence comparison, 2026-12-21

The [renderer trial](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50744049210) at `d886604` attached a Vulkan fence to the last video release instead of requesting a separate empty submission. Host capture to send measured 11.96 ms median and 24.58 ms p95 across 2,130 timed pictures in seconds 30–90. Across 166 shared seconds with only QEMU observed on the GPU, the median changed from 12.22 to 12.15 ms and p95 rose from 18.59 to 19.03 ms. The extra fence ownership logic did not justify keeping patch `0031`.

A second run at the same revision set `ZINK_DEBUG=flushsync` on Hyprland. The primary window measured 11.73 ms median and 29.90 ms p95 across 1,951 pictures. Only 12 seconds of that window qualified for the paired comparison. Both the median and p95 were higher in those seconds. Keep threaded submission. The probe timed 6,633 of 6,898 pictures in the first run and 6,772 of 6,773 in the second. Both unmatched runs verified the loaded modules and registered the completion event without fallback. Neither reported a CPU transfer. Decoded pictures changed in 43 of 95 and 38 of 93 samples. The guard reclaimed both disks.

## Windows inline conversion timing, 2026-12-21

The [no-stuffing renderer](#windows-hevc-padding-2026-12-21) at `34dc0d7` recorded a complete Windows performance counter trace for all 6,852 transfers. Of 5,703 conversions, 5,325 used early work. Across 1,432 new producer releases that used early work in seconds 30–90 of the renderer trace, the median from Vulkan submission to VA request was 3.399 ms. The median from hardware input acceptance to output notification was 6.079 ms. The median from Vulkan submission to coded feedback was 11.084 ms. The first interval includes D3D submission on the Vulkan thread. The trace alone cannot attribute the whole wait to that call.

The probe separately timed 6,288 of 6,847 pictures. The unmatched capture-to-send median was 12.10 ms and p95 was 24.68 ms over 1,992 pictures in seconds 30–90. Both graphics modules matched, with no event fallback or reported CPU path. The decoded stream changed in 45 of 94 samples. The guard reclaimed the disk.

Moving conversion to a bounded worker at `b449cfb` reduced the unmatched median to 11.66 ms but raised p95 to 32.77 ms over 1,901 pictures in the same window. Across 34 shared seconds with only QEMU observed on the GPU, the median fell from 12.28 to 11.57 ms but p95 rose from 21.36 to 23.44 ms. The longer comparison over 194 shared seconds also showed a higher p95. The worker was removed because it increased delivery stalls.

The worker trace reconciled 6,681 transfers. The probe timed 6,553 of 6,679 pictures. Both modules matched and neither event fallback nor a CPU path was reported. The decoded stream changed in 42 of 92 samples. The guard reclaimed the disk.

## Windows HEVC padding, 2026-12-21

**Windows host capture to send measured 12.06 ms median and 24.72 ms p95** over 2,038 timed pictures in seconds 30–90 at `34dc0d7`. The median time outside queue and encode fell from 1.21 to 0.18 ms. The same 2400×1504 HEVC stream used normal pacing, 60 Hz output, the restored game save and `GAMER_EARLY_VIDEO=1`. This was an unmatched run, not a controller-to-display test.

The [renderer build](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50728431903) honors VA's request to disable stuffing by omitting a final HEVC filler unit from the reported length. An offline replay of the size rule on the [previous recording](#windows-paired-conversion-signals-2026-12-21) shortened 5,735 of 7,300 pictures. The stream went from 790,558,810 bytes to 240,468,216 bytes. Decoded frame hashes matched for the first 360 pictures. The compiled test covers retained padding, partial output, malformed bytes and feedback length. The lock, direct video checks with and without sanitizers, ten trace tests and wake regression passed.

The live probe timed 6,705 of 6,736 pictures. All 6,736 transfers reconciled. Of 5,605 conversions, 5,259 used early work. The received stream changed in 46 of 93 samples. The guard reclaimed the disk.

A [second renderer](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50729757732) at `72c394b` grouped a single legacy Vulkan batch with the GPU wait and signal. Unlike the [earlier general trial](#windows-capture-submission-batching-2026-12-20), this tested grouping with early conversion. The primary window measured 11.89 ms median and 26.26 ms p95 over 1,865 pictures. Across 34 shared seconds with only QEMU in nearby samples, the median and p95 were both worse than `34dc0d7` (12.10 and 27.46 ms versus 11.70 and 22.81 ms). Keep separate submissions. The probe timed 6,934 of 6,954 pictures. All 6,956 transfers reconciled. Motion changed in 39 of 96 samples. The guard reclaimed the disk. Both trials verified the loaded modules and registered the completion event without fallback. Neither build published a runtime.

## Windows paired conversion signals, 2026-12-21

**Windows host capture to send measured 12.42 ms median and 24.94 ms p95** over 2,072 timed pictures in seconds 30–90. The [renderer build](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50725852517) at `004a5ee` issued both fence signals with the early GPU conversion. The 2400×1504 HEVC stream kept 60 Hz output, the same save and normal pacing. Across 30 shared seconds with only QEMU in nearby GPU samples, the median was 12.17 ms versus 12.86 ms for `38f3945`. The session was unmatched. Only seven of 1,805 pictures with positive queue time in the full primary window took less than 10 ms.

The run verified both loaded modules and one native event registration without fallback. All 7,301 GPU transfers reconciled. Of 6,133 conversions, 5,606 used work prepared at producer release. Another 1,168 pictures reused a held conversion. The probe timed 7,268 of 7,300 pictures without mismatches. The decoded recording changed in 33 of 100 samples. The storage guard reclaimed the disk.

The transform reported a target of 17,326,000 bit/s. About 70% of the recording consisted of HEVC filler despite the guest disabling bit stuffing. The renderer passed that padding through to the guest along with the coded picture. This observation motivated `0030`. It does not establish the latency cost of the padding.

## Windows conversion at producer release, 2026-12-21

The opt-in [renderer build](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50722928205) at `38f3945` started the GPU blit after queuing the Vulkan signal. The guest still submitted the VA request and waited for conversion. Of 5,475 conversions, 5,066 matched a picture prepared before the VA request. Another 1,341 pictures reused retired samples' pixels. All 6,816 transfers reconciled. No source signal failed and no CPU path was reported. The probe timed 5,653 of 6,813 pictures without mismatches. The recording changed in 39 of 94 samples. The guard reclaimed the disk.

**Windows host capture to send measured 13.19 ms median and 27.89 ms p95** over 2,016 pictures in seconds 30–90. Only the renderer changed from the [balanced encoder runs](#windows-hardware-encoder-effort-2026-12-21). The same 2400×1504 HEVC settings, guest, save and normal delivery pacing remained in use. Over 40 shared seconds with timings and only QEMU in nearby samples, median encode time fell to 8.61 ms from 9.31 and 9.44 ms. The median queue time rose to 2.79 ms from 2.39 and 2.55 ms. None of the 1,340 pictures with positive queue time in the candidate's QEMU-only seconds of the primary window arrived at the send endpoint within 10 ms. Repeat ticks can have zero queue time. The run was unmatched and did not measure controller to display.

The same renderer ran once with Windows execution-speed throttling disabled only for the verified QEMU process. Only 251 pictures had timings in the primary window. Median and p95 rose to 32.17 and 182.38 ms. All 6,998 transfers reconciled and the stream changed in 49 of 96 samples. The guard reclaimed the disk. Uneven timing coverage prevents attributing the stall to the scheduling change. Keep the default process policy.

## Windows hardware encoder effort, 2026-12-21

**Windows host capture to send measured 13.48 ms median and 30.04 ms p95** for 2,079 timed pictures in seconds 30–90 at `de4b745`. An independent repeat measured 13.42 and 35.82 ms for 1,696 pictures. Both used the [held picture control](#windows-held-picture-conversion-2026-12-21) with only the renderer DLL changed. The guest driver, save, 2400×1504 HEVC stream, 60 Hz output and normal delivery pacing stayed the same. Both sessions had other GPU activity and remain unmatched. Neither measures controller to display.

[Patch `0028`](../hosts/windows/runtime-build/patches/virglrenderer/0028-balance-live-encoder-effort.patch) changed the transform's quality versus speed setting from 100 to 50. The [renderer build](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50715709548) passed without publication. Both runs verified the loaded modules and used Wayland DMA-BUF without a reported CPU path. All 7,427 and 6,513 renderer transfers reconciled, including 1,560 and 1,293 reused conversions. The decoded stream changed in 34 of 102 and 44 of 90 samples. The disk guard reclaimed both disks.

The probe timed 7,048 of 7,426 pictures and 5,048 of 6,510 on the repeat. Whole-run p95 rose from 23.35 ms in the control to 33.09 ms, then measured 24.52 ms on the repeat. The largest delays in the first run occurred in seconds 120–180. In the repeat only 135 pictures had timings in seconds 230–300. Do not infer a stable tail improvement from those samples.

A separate hardware test encoded the same moving synthetic pattern for 145 frames at each setting. The transform reported the same 17,326,000 bit/s target. The streams were 15,803,482 and 15,816,767 bytes, so those short clips did not achieve the requested average rate. Against the same offline NV12 reference, average PSNR was 57.60 and 57.53 dB. Overall SSIM was 0.999619 and 0.999636. This checks decoded synthetic pictures, not gameplay quality. The video processor speed hint, the transform's display remoting and live streaming scenarios, and smaller slice requests showed no repeatable advantage. None is enabled.

A disposable guest started Hyprland with `GALLIUM_THREAD=0` and verified the running process. Over 41 shared seconds with only QEMU in nearby GPU samples, capture to submit measured 2.44 ms median versus 2.43 and 2.56 ms in the two standard runs. Host capture to send measured 13.21 ms median and 35.97 ms p95 versus 13.17 and 25.08 ms, then 13.51 and 31.59 ms. All 6,896 transfers reconciled. The probe timed 6,830 of 6,884 pictures. The unmatched stream changed in 40 of 95 decoded samples. The guard reclaimed the disk. Keep the standard compositor settings.

## Windows held picture conversion, 2026-12-21

The [conversion comparison](#windows-conversion-completion-2026-12-20) found 22 late fences on held pictures. [Renderer patch `0027`](../hosts/windows/runtime-build/patches/virglrenderer/0027-reuse-held-video-conversions.patch) skips only the GPU blit when the reserved NV12 texture still contains the requested picture. It does not wait for a busy texture, retain extra references or skip an encoder submission.

The compiled regression submitted one picture and two repeats with different guest handles. It counted one blit, three GPU waits and six fence signals. Changes in source allocation, release value, crop or output range forced a new blit. The tests also covered unaccepted input, in-place processing, unavailable input flags and a failed wait. The direct video tests passed with and without sanitizers. All ten trace cases, the completion wake check and the 64-patch lock passed locally.

At `f192286` the running renderer reused 1,316 of 6,586 pictures, with 5,270 GPU conversions. All sample lifetimes reconciled. The renderer registered the completion event once without warnings. The guest used direct Wayland DMA-BUF capture and VA-API with no reported CPU path. The probe timed 6,475 of 6,583 pictures without mismatches. The decoded stream changed in 44 of 91 samples. The [renderer build](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50711769903) passed without publication. The loaded renderer, QEMU and process-scoped driver matched the candidate. The guard reclaimed the trial disk.

**Windows host capture to send measured 14.94 ms median and 31.13 ms p95** across 1,940 timed pictures in seconds 30–90. The [control](#windows-venus-control-sockets-2026-12-20) measured 15.28 and 33.63 ms. Both used the same guest driver, save, pacing and 2400×1504 HEVC stream at 60 Hz. Other GPU users appeared in both runs. Over 47 shared seconds with timings and only QEMU in nearby GPU samples, the control measured 15.38 and 32.83 ms versus 14.69 and 27.17 ms. These unmatched observations do not establish controller-to-display latency or native parity.

## Windows conversion completion, 2026-12-20

**Windows host capture to send remains 15.28 ms median and 33.63 ms p95** in seconds 30–90 of the [retained control](#windows-venus-control-sockets-2026-12-20). Neither diagnostic recording replaces the control or measures controller to display.

At `fcd69d2`, an independent reader checked the GPU conversion fence without releasing frames. In the available 206 seconds, 90 of 5,794 renderer checks started at least 10 ms after the flush returned. The [agreed bounds](../.vnoc/nodes/R3/2TWNX5T1DTSC5TQDVDS2BH21R3/direct-windows-video-logic-review.md#windows-conversion-check-december-20-2026) classified 79 delays as late fences, ten as late renderer checks and one as inconclusive. No observations were missing, blocked, cancelled or timed out. The median lower bound on the pending fence was 15.15 ms for those 79 pictures. This includes queueing and synchronization, not just GPU execution.

Of the 79 late fences, 57 followed a new write. The other 22 read a held picture whose previous read had finished at least 26 ms earlier. A new Vulkan write cannot explain those 22 delays. Of the ten late checks, seven followed a new write and three read a held picture. Both delays in seconds 30–90 from the first renderer capture were late checks. Of the 79 late fences, 73 occurred in seconds 90–150. Prioritize conversion work for the bursts, but do not attribute the control median to those bursts or to QEMU polling.

Both trials verified the same loaded host modules, guest driver file hash, save, normal pacing and 2400×1504 HEVC at 60 Hz. The 169-file runtime differed from the control only in the renderer DLL. The observer-off trace reconciled 7,424 transfers but the probe timed only 794 pictures. With observation enabled, the probe exited early and the final guest encoder check failed. The row is invalid even though all 5,794 renderer transfers reconciled. Across 33 shared seconds with timing and only QEMU in nearby GPU samples, the probe timed 179 pictures off and 1,014 on. Motion differed too. The pair cannot establish the observer's performance cost.

The [renderer and worker checks](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50679573938) passed without publication. Local tests covered observer lifecycle, ten trace cases, sanitized and ordinary direct video, completion wake and the source lock. The storage guard reclaimed the control disk and preserved the invalid session. The private services stopped. The temporary patch and its tests were removed after the comparison.

## Windows video device scheduling, 2026-12-20

**The retained Windows control measured 15.28 ms median and 33.63 ms p95 from host capture to send.** Raising the video device priority at `e97fdcc` gave 16.16 ms median and 37.88 ms p95 over 1,645 timed pictures in seconds 30–90. The control had 1,830. Remove the priority change. Neither recording measures controller to display.

The [renderer traces](#windows-per-frame-timing-preparation-2026-12-20) showed delays between submitting conversion and observing the conversion fence. In seconds 30–90 from the first renderer capture, rank pictures by elapsed time from `capture` to `feedback` on the Windows counter. In the slowest 98 of 1,974 pictures with the `edc9eda` VA driver, the median from `convert` to `source_done` was 12.38 ms. In the slowest 93 of 1,862 with `70551ed`, the median was 11.17 ms. Those intervals include time until the renderer checks the fence. They do not isolate GPU execution or prove scheduling caused the delay.

Only the renderer DLL differed from the [control](#windows-venus-control-sockets-2026-12-20) in the 169-file runtime. The trial verified the loaded modules and read back priority +1 once on the D3D11 video device. The guest used the same memory cap, save, scoped Vulkan driver, `edc9eda` VA driver, normal pacing and 2400×1504 HEVC at 60 Hz. Guest MemTotal was 8 kB lower. The probe matched 6,484 of 6,562 pictures through 321 seconds with no mismatches.

Windows recorded two system copy samples in the primary window versus four in the control. In the 43 shared seconds with timings on both sides and only QEMU in nearby GPU samples, p95 still rose from 29.89 to 34.55 ms. The whole recording also had a higher p95. Seconds 230–300 looked faster, but the recordings did not show equivalent motion. Only 26 of 90 candidate samples showed broad changes versus 47 of 87 control samples. None of the final six candidate samples met the motion threshold. Both runs reported a median of 14 new pictures per second, not a measure of game speed.

One completion event registered without warnings. All 6,563 transfers reconciled with no conversion rejections or reported CPU path. The disk guard reclaimed the trial disk. The [Windows build and worker checks](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50668629508) passed without publication. The local checks covered priority handling, direct video with and without sanitizers, nine trace cases, completion wake and the source lock.

## Windows Venus control sockets, 2026-12-20

**Windows host capture to send measured 15.28 ms median and 33.63 ms p95 with the retained renderer.** In seconds 30–90 after the first timed picture, disabling small-write buffering on the local Venus sockets changed the median by just 0.03 ms but increased p95 to 37.30 ms. Remove `0027` because the median improvement did not justify the worse tail. Neither run measures controller to display.

The control used `b5fe6cf` and the candidate used `de0a6b7`. Only the renderer DLL differed in the two private copies of the `75f9522` event runtime. Both verified the loaded modules, scoped Vulkan driver, `edc9eda` VA driver, same save, 5,540,588 kB guest memory, normal pacing and 2400×1504 HEVC at 60 Hz. Per-frame renderer timing was off. The [native Winsock test](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50663161503) confirmed `TCP_NODELAY` on both endpoints. Neither run logged a socket option error.

| Capture to send, median / p95 in ms | Control (timed pictures) | Candidate (timed pictures) |
|---|---:|---:|
| Seconds 30–90 | 15.28 / 33.63 (1,830) | 15.25 / 37.30 (1,932) |
| Seconds 230–300 | 14.42 / 17.99 (978) | 14.38 / 17.87 (1,024) |
| All available timings | 14.59 / 23.11 (6,152) | 14.58 / 25.53 (6,502) |

Windows reported four system copy samples in the primary window for the control and three for the candidate. The 47 shared seconds with at least two GPU samples within two seconds and only QEMU in those samples favored the candidate. Restricting those seconds further to the 43 with timings from both runs gave 15.33 / 31.14 ms versus 14.80 / 29.77 ms. Across all 263 shared seconds with timings and the same GPU filter, p95 was worse again at 23.21 ms versus 22.22 ms. The results do not establish a consistent benefit or a native performance score.

The probe matched 6,152 of 6,309 pictures through 320.95 seconds and 6,502 of 6,521 through 320.94 seconds, with no mismatches. The median capture-to-submit queue time was 2.717 ms versus 2.660 ms in the primary window. Both runs registered one completion event without warnings. Wayland DMA-BUF reported no CPU path. All 6,311 and 6,522 transfers reconciled without conversion rejections. The decoded streams changed 47 times in 87 samples and 46 times in 90 samples. The disk guard reclaimed both disks.

## Windows guest capture buffer reuse, 2026-12-20

**Windows host capture to send measured 15.57 ms median and 33.39 ms p95** over 1,558 timed pictures in seconds 30–90 without renderer timing instrumentation. The [native event control](#windows-native-completion-event-2026-12-20) was faster at both percentiles. Remove the extra encoder references from `70551ed` and keep only the independent memory type correction in [Mesa 0012](research/patches/mesa/0012-direct-video-processing.patch). Neither run measures controller to display.

The private g11 build changed the VA driver to `70551ed`. The Vulkan and Gallium libraries matched the control. The driver held a GPU buffer reference in each encoder slot after successful conversion submission. It still validated each descriptor and waited for each conversion. With renderer `b5fe6cf`, repeated attachments and type requests each fell from [4,688 in 4,691 transfers](#windows-per-frame-timing-preparation-2026-12-20) to 58 in 6,524 transfers. Both traces used three sources with no additional GL imports. The shorter trace ended early, so compare counts rather than latency. The new trace measured a median of 7.478 ms from encoder dequeue to output notification. It took another 0.059 ms from polling to feedback.

The separate performance run restored the `75f9522` renderer and QEMU. The scoped driver, save, 5,540,588 kB guest memory, normal pacing and 2400×1504 HEVC at 60 Hz matched the control. The candidate sampled three Windows system copies in seconds 30–90 and the control sampled two. Restricting the comparison to 43 shared seconds with at least two GPU samples within two seconds and only QEMU in those samples gave 15.085 / 31.753 ms over 1,145 pictures versus 14.906 / 28.577 ms over 1,420. The candidate's median capture-to-submit queue time was 3.047 ms in the original window.

The probe received 6,503 pictures without mismatches but matched timings for only 2,328. The last timing was at 228.04 seconds. There is no comparison for seconds 230–300. The available subset measured 14.742 / 29.925 ms, but comparing that subset to the whole control would be misleading. Both new runs registered one completion event without warnings. Wayland DMA-BUF reported no CPU path. All 6,524 and 6,508 transfers reconciled without conversion rejections. The decoded streams changed 45 and 46 times in 90 samples each. The disk guard reclaimed both trial disks.

A compiled test of Mesa 26.3.2 with mocked kernel calls imported one buffer through two descriptors. Before the correction, the second lookup left the memory type at zero instead of returning 2. Both lookups now return 2 with one resource query. Without slot retention the separate lifetime regression failed on the first submission. The [direct video checks](../hosts/windows/runtime-build/test-direct-video.py) now pass with and without address and undefined behavior sanitizers. They cover recycled descriptors, invalid planes and offsets, failed flushes, ring wrap and teardown. Nine trace tests and 15 image tests passed. The patch applied without fuzz to the reconstructed g11 sources and matched the edited files byte for byte.

The unpublished `26.3.2-g12-r2g` recipe drops slot retention and its lifetime test. Compared with `r2e`, only the memory type lookup changed in the replayed guest sources. The lookup regression, direct video checks with and without sanitizers, nine trace tests, 15 image tests and source lock passed locally. The Windows runs used the private `r2f` combination, not a packaged `r2g` image.

## Windows per-frame timing preparation, 2026-12-20

At `b5fe6cf`, the [optional renderer trace](../hosts/windows/runtime-build/README.md) uses one Windows counter from Vulkan producer submission through the return of coded feedback. It counts repeated GL imports separately from renderer attachments and type requests. A second read of a held picture does not count as a new producer submission. The trace does not measure the guest's entire capture-to-send path or GPU execution time.

The [Windows renderer and worker checks](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50609011826) passed without publication. The archive checksums and all seven patched source files matched the local replay. Compiled tests covered the ordinary and timed trace output and the poll callback. The direct video checks passed with and without sanitizers. Nine trace tests, the completion event regression and the source lock passed. The timing checker rejected an untimed fixture when timing was required.

**The [native event result](#windows-native-completion-event-2026-12-20) remains the reference.** The Windows probe exited before the requested sample finished, despite returning zero. The run was invalid for performance comparison. The recording showed seven changes in 64 samples. The disk remained after shutdown.

The private `75f9522` runtime loaded the `b5fe6cf` renderer with the same scoped Vulkan driver, `edc9eda` VA driver, save, guest RAM and 2400×1504 HEVC settings. One completion event registered without fallback. Wayland DMA-BUF reported no CPU path. All 4,691 transfers reconciled without conversion rejections. The three sources had no further GL imports after first use, but the renderer counted 4,688 more attachments and 4,688 more type requests.

For 3,215 new producer releases, the median from Vulkan submission to the renderer's conversion request was 3.127 ms. That interval includes guest work and scheduling. The trace does not isolate the cost of reattachment. The median from the conversion request to encode start was 2.190 ms, including the surface wait. A further 1,476 pictures reused an earlier release and were excluded from both figures.

Across all transfers, the median from encoder dequeue to the output notification was 7.464 ms. Once the output was ready, the renderer polled it after a median of 0.027 ms. Polling more often would not address the larger waits before encoding. Preserve both the conversion fence and coded buffer wait.

## Windows guest capture without a sampler, 2026-12-20

At `e284085`, guest Mesa takes the RGB resource directly from each imported DMA-BUF. The direct video command needs the resource handle but does not sample the texture. The regression failed on `edc9eda` because the old code requested a GL sampler. The replayed patch matched the edited source and passed the regression with and without address and undefined behavior sanitizers. The test checks all 13 command words, rejects missing or staged input and verifies that a failed flush preserves the previous fence.

The [Windows build and worker checks](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50599225792) passed without publication. Windows Docker Desktop rebuilt the VA driver on the same private g11 base. The new library loaded as `gamer`. The Vulkan and Gallium libraries matched the previous guest by SHA-256. The private guest used `e284085` for VA only. Neither the separate `g12-r2c` recipe nor its `g12-r2d` rollback was published.

**Decision: revert the sampler change and keep the [native event runtime](#windows-native-completion-event-2026-12-20) at `75f9522`.** In seconds 30–90, host capture to send measured 14.977 ms median and 38.2659 ms p95 over 1,875 timed pictures. The control measured 15.2885 and 32.3757 ms over 1,958. The candidate sampled three Windows system copies and the control sampled two. Restricting both runs to the same 45 seconds with at least two QEMU-only GPU samples within two seconds of each second gave 15.157 and 37.5086 ms for the candidate (1,522 pictures) versus 14.984 and 26.3234 ms for the control (1,463 pictures). The median difference reversed and p95 was worse in both comparisons.

Both runs verified the same loaded QEMU, renderer and scoped Vulkan driver, one completion event without fallback, restored save, 5,540,588 kB of guest RAM and 2400×1504 HEVC at 60 Hz. The candidate loaded the new VA driver. Wayland DMA-BUF reported no CPU path. All 6,505 transfers reconciled without a conversion rejection. The recording changed in 44 of 89 samples. Only 5,575 of 6,487 received pictures had timings, including 477 in seconds 230–300. These results do not establish native performance or controller-to-display latency.

Three setup attempts ended before measurement and lacked package receipts. Their disks were retained. One attempt captured a permission error reading the service environment during startup. The successful runner allowed bounded retries but required both settings on the same active service PID before measurement. The guard reclaimed the successful trial disk.

## Windows capture submission batching, 2026-12-20

The Windows renderer at `3c8eb1d` sends the optional GPU wait, guest work and release signal in one Vulkan call instead of two or three. The guest still waits for the producer and conversion fences. The new regression failed on `75f9522` and passed on the candidate for both Vulkan submission APIs. It checked first use, reuse, unrelated submissions, a large batch and device loss. The direct video tests also passed with address and undefined behavior sanitizers. The completion event regression, six trace cases and lock check passed.

The [renderer build](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50594257205) and worker checks passed without publication. Both archives matched their checksums. The submission header matched the local test input. The encrypted transfer to Windows passed authentication and SHA-256 verification. Both 169-file runtime trees matched the expected digests. Only `libvirglrenderer-1.dll` changed.

**Decision: remove batching and keep the [native event](#windows-native-completion-event-2026-12-20).** In seconds 30–90, the candidate had 1,941 timed pictures. Host capture to send measured 15.232 ms median and 33.145 ms p95, against 15.2885 and 32.3757 ms without batching. Both windows sampled two Windows system copies. Restricting the comparison to the 50 shared seconds with at least two QEMU-only GPU samples within two seconds on either side gave 15.244 / 33.1461 ms for batching and 15.080 / 29.907 ms without it. The observed median difference changed direction. Neither comparison establishes an improvement.

The run verified `75f9522` QEMU, the candidate DLL, the scoped driver, one native registration, the same restored save and the 5,632 MiB cap. Guest MemTotal was 5,540,580 kB, eight kB below the baseline. Normal pacing, adaptive retrieval off, the VA driver and 2400×1504 HEVC at 60 Hz matched. Wayland DMA-BUF reported no CPU path. All 6,457 transfers reconciled with zero rejections. The recording changed in 44 of 89 sampled pictures. Only 5,185 of 6,454 received pictures had timings, including just 226 in seconds 230–300. Do not use the late window for comparison. WSL was visible after shutdown. Its start time is unknown. This was not a native performance or controller-to-display test.

One earlier setup action failed before measurement and had no package receipt, so its disk was retained. The successful trial waited for the running service to expose both required settings before proceeding. The guard reclaimed its disk.

## Windows native completion event, 2026-12-20

With the Windows event registered, `75f9522` measured **15.29 ms median and 32.38 ms p95 from host capture to send** in seconds 30–90. The timer-only median was 2.32 ms higher on the same binaries. The event reduced the observed median but did not reach the 10 ms goal. Both runs sampled Windows system copies twice during this interval. These are diagnostics, not performance acceptance or controller-to-display measurements.

The [unpublished full build](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50586559454) passed the native event regression and worker tests. The private runner verified all 169 runtime files against the archive, then checked the loaded QEMU, renderer and process-scoped Vulkan driver. QEMU registered one event in the first run and none with `GAMER_DISABLE_GPU_WAKE=1`. Neither run logged a fallback. The restored Eden Vulkan save, 5,540,588 kB guest MemTotal, g11 image with the `edc9eda` VA driver, 2400×1504 HEVC stream at 60 Hz, normal pacing and disabled adaptive retrieval matched.

| Poll mode | Timed / received | Seconds 30–90: samples, median / p95 (ms) | Seconds 230–300: samples, median / p95 (ms) | Whole run: median / p95 (ms) |
| --- | ---: | ---: | ---: | ---: |
| Native event | 7,277 / 7,439 | 1,958, 15.29 / 32.38 | 973, 14.50 / 18.35 | 15.67 / 31.02 |
| Timer only | 6,444 / 6,447 | 1,888, 17.61 / 40.92 | 1,010, 17.26 / 21.09 | 17.19 / 28.42 |

Use the [same clock windows and percentiles](#windows-polling-and-delivery-trials-2026-12-20) as the earlier trials. Timings cover only pictures matched to host timing messages. In seconds 230–300 only the event run had QEMU alone in all 45 GPU samples. The control also sampled system copies and WebView2. As a secondary check, select the longest shared stretch in seconds 30–300 where each second has at least two GPU samples within two seconds on either side and all name only QEMU. In that interval (70–124 s), the event measured 15.72 / 37.50 ms over 1,593 timings versus 16.99 / 36.67 ms over 1,563 for the control. Neither this interval nor the whole session shows a consistent p95 improvement.

Both streams used Wayland DMA-BUF, with no reported CPU path or conversion rejections. All 7,442 and 6,451 transfers reconciled through conversion, source release, hardware acceptance and retirement. HEVC decoding showed 33 and 44 sampled changes. The median reported new-picture rates were 15 and 14 per second. The disk guard reclaimed both measured sessions. A separate control boot failed during setup before measurement and lacked a package receipt, so its disk was retained.

## Windows polling and delivery trials, 2026-12-20

The Windows renderer `bbcf580` avoids making a GL context current when no feedback or GL fence needs it. It reuses the adapter identity from the device probe. Neither change produced a clear latency improvement over `24e4f33`. The guest reported 5,540,588 kB of RAM on `bbcf580` versus 6,056,684 kB on `24e4f33`, so the renderer comparison is not controlled.

Both `bbcf580` runs used the same guest RAM, restored Eden Vulkan save, isolated g11 guest with the `edc9eda` VA driver, loaded host modules, 2400×1504 HEVC settings and 60 Hz output. Adaptive retrieval was off. Only the second run requested `PUNKTFUNK_DELIVERY=burst`. The figures below measure capture to send on the host clock. Each interval starts at its lower bound and excludes its upper bound, relative to the first timed picture. The median uses both middle samples for even counts. The p95 uses inclusive interpolation.

| Delivery | Timed / received | Seconds 30–90: samples, median / p95 (ms) | Seconds 230–300: samples, median / p95 (ms) |
| --- | ---: | ---: | ---: |
| Default | 6,727 / 6,731 | 1,889, 17.53 / 33.12 | 989, 17.24 / 21.10 |
| Burst | 6,445 / 6,450 | 1,900, 17.00 / 35.84 | 1,000, 16.45 / 20.21 |

The `24e4f33` default-delivery reference had 1,932 timings at 17.28 / 37.36 ms in seconds 30–90. Windows reported system GPU copies during that window in all three runs. Exclude those windows from performance acceptance. Only QEMU appeared in the GPU samples for seconds 230–300 of the two `bbcf580` trials. A WSL process appeared after the burst trial and was gone at the next check. Its exact start time is unknown. These single observations do not prove throughput or network quality. Burst reduced delivery time on the same machine but did not consistently improve the tail. Keep normal network pacing.

The [transfer checks](../hosts/windows/runtime-build/README.md) reconciled all 6,745 and 6,452 captures through hardware acceptance and retirement with zero conversion rejections. Both sessions used Wayland DMA-BUF without a reported CPU path. The two HEVC recordings decoded with 38 and 44 sampled changes. Both sessions reported a median of 14 new pictures per second across reporting intervals. Neither receiver estimate is valid for controller-to-display timing.

The `bbcf580` trials used Windows QEMU `2ce303cf` without a subscription to the renderer poll descriptor. QEMU polled the renderer while processing commands and on a one-millisecond timer while work remained. The test process loaded SDL and desktop OpenGL without a visible EGL module. The timer interval does not measure the actual delay before the guest receives a completed picture.

At `d066b9b`, the polled Windows renderer attempted to wake QEMU after a Vulkan timeline update, D3D11 conversion or encoder output. The existing fence checks and timer remain active. The [isolated full build](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50580393985) passed the Windows wake regression, worker checks, runtime smoke tests and source verification. Publication was disabled. The local ARM64 ThreadSanitizer process stopped at startup with an unexpected memory mapping. The same worker test passed under ThreadSanitizer in CI.

Both `d066b9b` trials used the timer. The attempted wake logged `cannot create completion event, using timer` and QEMU never registered a wait. A separate native Windows check created, signaled, waited on and reset a manual-reset event. Passing the event to the C runtime as a file descriptor failed with `EBADF`. The revised pair passes the borrowed Windows handle directly. The Windows regression now uses a real event rather than mocking the descriptor conversion.

The timer control measured **17.40 ms median and 33.82 ms p95 from capture to send** over 1,989 pictures in seconds 30–90. A system GPU copy overlapped that interval. Only QEMU appeared in the 46 samples during seconds 230–300, with 966 pictures at 17.18 / 20.72 ms. Neither interval proves controller-to-display latency. The attempted wake also had system copies in the later interval. Do not compare these two runs as different polling modes.

Both trials verified the loaded executable, renderer and process-scoped driver, restored the same save and used the same 5,632 MiB cap and normal pacing. Guest MemTotal differed by 4 kB. All 7,083 and 6,423 direct transfers reconciled with no conversion rejections. Decoded HEVC had 35 and 41 sampled changes. The control lost its two shutdown reports after a guest action failed. The fallback run verified the `edc9eda` VA driver and Wayland DMA-BUF capture with no reported CPU path. Both disks were reclaimed.

## Windows direct video and encoder latency, 2026-12-19

The Windows trials used a private g11 guest with the VA driver from `edc9eda`, the process-scoped Radeon Vulkan driver and the pinned Windows runtime with only the renderer replaced. The loaded modules matched the expected hashes. These are not tests of a published combined image. The Mesa package workflow built `26.3.2-g12-r2b` on both architectures from `edc9eda` without the separate g11 graphics patches.

The same Eden Vulkan workload used one 2400×1504 HEVC stream at 60 Hz and unmodified Punktfunk 0.49.0. The table shows capture to send on the host clock, including startup over 322 seconds. The rightmost column uses seconds 230 through 300 from the first timed picture. Both columns give median / p95 in milliseconds. These are single observations under variable memory pressure, not matched native trials.

| Renderer | Adaptive retrieval | Timed / received | Whole connection | Seconds 230–300 |
| --- | --- | ---: | ---: | ---: |
| `debc96a` | On | 7,489 / 7,621 | 41.98 / 89.35 | 81.48 / 99.70 |
| `debc96a` | Off | 6,646 / 6,703 | 19.91 / 42.37 | 19.42 / 25.42 |
| `24e4f33` | On | 6,367 / 6,380 | 17.82 / 47.74 | 17.30 / 20.62 |
| `24e4f33` | Off | 6,327 / 6,336 | 17.11 / 27.55 | 17.27 / 20.95 |

Punktfunk can defer collecting an encoded picture until the next submission. The Windows guest setting in `9368deb` disables that escalation. The live trial set the same variable through a temporary service override and verified the running process. The boot units were tested separately. The Windows renderer now reuses the processor and output view until the source or output size changes. With adaptive retrieval off, median encode time in the final window fell from 14.38 to 12.31 ms. Media Foundation took 7.63 ms on average across complete 300-frame groups.

Both `24e4f33` runs reported a median of 14 new pictures per second and zero repeats per second across reporting intervals. Both decoded HEVC recordings changed in 45 sampled transitions. The [direct video checks](../hosts/windows/runtime-build/README.md) reconciled 6,342 and 6,382 captures with conversion, source release, hardware acceptance and retirement. Neither run reported a conversion rejection or CPU path. These observations do not establish the hardware driver's internal operations, unique gameplay rate or input latency.

The earlier `debc96a` Vulkan cube controls reported 60 new pictures per second with either setting at 60 Hz. At 120 Hz the median fell from 67 to 65 with adaptive retrieval off. Neither setting sustained 120. Do not infer a throughput improvement. The `24e4f33` run with adaptive retrieval off reported 15.13 / 27.46 ms to the same-machine receiver. The median was less than the host time, so the clock correction cannot support that comparison. Client decode and display were not measured.

## Mac capture with padded rows, 2026-12-20

The M4's native Punktfunk 0.49.0 host fitted a 2400×1504 request to 2314×1504. At that encoded size, the guest package at `faefa3d` repacked the input on the GPU even though all 6,104 NV12 submissions went directly to VideoToolbox. At 2304×1496, the same package sampled the input directly. The two runs matched the four native game checkpoints at each size. Guest clock movement exceeded 2 ms in both runs. These single runs do not establish end-to-end latency or native throughput parity.

At 2304×1496 and 60 Hz, the local native stream took 9.956 ms at the median and 19.319 ms at p95 from capture to send. The guest at `faefa3d` took 8.440 ms and 9.323 ms respectively. The guest median was 1.516 ms lower and p95 was 9.996 ms lower over seconds 30–90. These timings predate the padded-row change.

At `e292ed3`, [the Mac overlay](research/patches/omacvm-runtime/README.md#mac-capture-images) binds the visible width instead of including unused texels at the right edge. The M4 package build tested a 61-pixel rectangle backed by 64-texel rows. A framebuffer read verified the last pixel of the first row, the first pixel of the next row and the last pixel of the image. All four Vulkan modifier cases passed with Metal heaps and IOSurfaces in separate processes. All 16 pixel checks matched 3,904 pixels each. The signed package passed the polled and threaded video checks, all six ownership cases and the 1080p crop check.

The `e292ed3` guest replay used a focused 2314×1504 output at 60 Hz with variable refresh disabled. The loaded OmacVM, renderer and KosmicKrisp matched the package. The shader sampled the IOSurface directly without repacking. All 3,234 NV12 submissions used encoder storage directly across five buffers. The renderer reported no CPU copies, failed binds or row conversion failures.

All seven game checkpoints matched pixel for pixel after cropping 43 pixels from each side of the 2400×1504 references. The decoded 2314×1504 HEVC stream contained 96 distinct crops in 250 samples. The application exited zero. The session flushed, unmounted and stopped, and the disk guard reclaimed the trial disk. This replay verified the transfer path, not a latency improvement.

## Mac bitrate encoder latency, 2026-12-19

The M4's VideoToolbox session requested real-time pacing even though the guest already paced submissions. An instrumented 2400×1504 HEVC replay measured 14.10 ms median and 18.21 ms p95 from submission to the VideoToolbox callback. The render fence and callback delivery each took less than 0.03 ms at the median. The [bitrate settings](research/patches/omacvm-runtime/README.md#mac-capture-images) reduced submission-to-callback time to 5.01/5.34 ms without low-latency rate control. Neither the image nor Punktfunk changed.

The full M4 package at `faefa3d` passed the pinned build, both modes of the B2 encode and decode checks, all six ownership cases and the 1080p crop check. The comparison used uninstrumented packages, the same g10 guest with 4 GiB of RAM, mGBA 0.11-9234, the same restored save, timed controller inputs, one 60 Hz output and the stock probe. All eight game captures matched byte for byte. Both applications exited zero. The loaded package files matched, and the post-disconnect journal reported Wayland DMA-BUF, one VA-API open and no fallback.

The table uses the stock probe's per-picture host times over 60 seconds starting 30 seconds after the first timed picture. Each cell shows median / p95 in milliseconds. The host total runs from capture to send, not to display. Each stage has its own distribution.

| Mac package | Timed pictures | Queue | Encode | Host total |
| --- | ---: | ---: | ---: | ---: |
| `19c3003` | 3,481 | 1.93 / 2.91 | 19.70 / 37.64 | 21.86 / 40.48 |
| `faefa3d` | 3,536 | 1.61 / 2.19 | 6.88 / 7.71 | 8.58 / 9.97 |

The original 38.60/57.03 ms result was whole-connection capture to receipt, not host processing. The stock probe estimates the clock offset at connect. On fresh boots, the guest monotonic clock changed rate relative to its raw clock. Some runs reported receipt before send or lost most timing samples. The probe excludes nonpositive capture-to-receipt samples and clamps negative transport estimates to zero. Even the controller comparison above has incomplete timing coverage. Do not score a latency delta across those clocks. The new package's 60 Hz controller run recorded 5,785 frames, zero mismatches and 5,784 timing reports. Its whole-connection capture-to-receipt estimate was 11.73/13.16 ms.

Decoding every fifteenth picture of the new 60 Hz stream produced 386 observations. There were 22 transitions between the two reference poses. The same eight controller checkpoints matched at 120 and 165 Hz, and both runs exited zero with no reported mismatches. The 60-second host median / p95 was 8.80 / 9.95 ms at 120 Hz and 8.62 / 10.01 ms at 165 Hz. Over the whole connection, including setup, host p95 was higher at 20.69 and 19.00 ms respectively. The game ran at normal speed. The output settings do not establish 120 or 165 unique pictures per second.

Separate runs using mGBA's scripting window reported two signal 11 exits on shutdown with the new package. An instrumented control without the change exited on signal 6. The cause is unverified. These are not clean gameplay passes. No native stream or matched throughput ratio is established.

## Direct Mac encoder input, 2026-12-19

The M4 package built at `19c3003` with the [Mac overlay](research/patches/omacvm-runtime/README.md#mac-capture-images) passed the prerequisite check and the full pinned build. The first build at `638497d` failed the upstream `b-window` case because the new generic allocation log no longer identified successful window allocations. The replacement keeps window and image reports separate. The unchanged case passed on both drivers. All eight cross-context pixel tests passed on the incremental renderer before the logging correction.

The same package passed the unmodified polled and threaded encode and asynchronous decode suites with the loaded library verified. Both encoder modes exercised a buffer registered before its codec. The pipeline decoded all 12 pictures in order for each codec. The [six ownership checks](research/patches/omacvm-runtime/README.md#encoder-ownership-check) at `ba6da7b` rejected a busy partial write after handle destruction, incorrect plane formats and sizes, and a replaced handle. The encoder completed a valid picture after both resources were released.

The initial attempt to send 320×240 directly to a 304×232 session scaled the picture. Both codecs decoded at the requested size but the lowest luma PSNR was only 23.5 dB. Encoding the full surface and changing the crop offsets in the sequence header gave 53.6 dB for H.264 and 69.9 dB for HEVC. A separate 1920×1088 HEVC pattern decoded at 1920×1080. The last white row, first grey row, last grey row and first black row had mean luma 230, 114, 111.9 and 16.1. The bright bottom padding was absent.

The two fresh mGBA 0.11-9234 gameplay sessions used the same g10 Layer setup and `2263524` harness as the [sampling controls](#direct-mac-capture-sampling-2026-12-19). The loaded OmacVM, renderer and KosmicKrisp matched the unpacked package after resolving paths. Each session recorded Wayland DMA-BUF capture, one VA-API open and no fallback report. The streaming context sampled the Vulkan IOSurface directly. Two shader draws convert each picture into the encoder's own NV12 planes. No row repack, CPU frame upload, plane blit or rejected encode was observed. The guest journal did not give a numerical CPU fallback peak. These checks cover the renderer handoff, not VideoToolbox internals.

| Guest output | Direct encoder submissions across five buffers | HEVC packets in the client recording | Distinct centre crops at two samples per second |
| --- | ---: | ---: | ---: |
| 2400×1504 | 3,167 | 3,059 | 75 of 245 |
| 1920×1080 | 3,210 | 3,101 | 76 of 248 |

All seven input checkpoints matched the control at each resolution. The restored save matched in both sessions. At every checkpoint PF-0 was focused at the requested dimensions and 60 Hz with VRR off. Both sessions flushed, unmounted and stopped. The encoder and recording intervals were not aligned, so the counts do not measure dropped frames. Neither shared-use run establishes matched throughput or latency.

## Direct Mac capture sampling, 2026-12-19

Two instrumented M4 controls at `4d33805` showed why the guest's Wayland DMA-BUF report is not enough. The host read a Metal heap and uploaded a 2400×1504 texture on the CPU. At the last paired checkpoints the upload and encode counters both reached 3,180 and 3,240 respectively. The resources were dedicated Vulkan images, not the transfer buffers covered by OmacVM's window switch.

At `4735abb` an incremental renderer build on the M4 used the Vulkan row pitch and sampled the same IOSurface directly in the conversion shader. The HEVC run logged direct sampling and no GPU row repacking, guest map errors or CPU encoder copies. The loaded renderer and KosmicKrisp hashes matched the trial package. The `2263524` harness used the g10 Layer setup and mGBA development build 0.11-9234. All seven controller checkpoints and the restored save matched the control. PF-0 remained focused at 2400×1504 and 60 Hz with VRR off. Decoding yielded 73 distinct centre crops in 247 samples. Each of the four modifier cases passed in separate Metal heap and IOSurface processes. All 16 reads matched all 3,904 pixels.

The renderer at `4735abb` still blits the two converted planes into the encoder's pixel buffer. Separate private trials rendered directly into the encoder's storage at 2400×1504 and 1920×1080. Each reached the 3,181st direct submission without a row repack or busy buffer. These are functional trials, not a clean package build, proof of VideoToolbox internals or a matched throughput comparison.

## Agent on an isolated amd64 Linux endpoint, 2026-12-19

TASK-41 verified the [Linux endpoint](runtime-architecture.md#linux-endpoint) at `037afb8` on a Tesla T4 with driver 580.196.07. The [endpoint trial](test-matrix.md#linux-spot-prerequisites) used the unchanged image 27 root, Cage `bb90d095` and stock Punktfunk 0.49.0. Each boot started a private user manager with a new boot ID and SSH key. The real agent ran signed commands, returned journal markers and exit code 4, cancelled a command and reconnected to a running unit. When the test removed the unit while the agent was offline, the agent reported it lost.

Both instances passed offscreen OpenGL texel and Vulkan pixel readbacks on the T4. The test started the reference client through the same pinned SSH endpoint in a separate user unit. Direct capture and NVENC streamed the SDL3 Vulkan workload over private loopback. NVDEC decoded 271 and 279 HEVC frames with the player visible at three and four horizontal positions. Both streams delivered keyboard input and non-silent audio. The second boot restored score 6 and advanced to 7. Shutdown removed the descriptor, runtime directory and management link and disconnected the image each time.

This verifies one prepared amd64 host, not ARM64, other GPUs, remote clients, a windowed OpenGL game or performance parity. The Mac and Windows VM paths were not exercised on hardware in this trial.

## Isolated amd64 Linux stream, 2026-12-19

TASK-12 used the [Linux trial](test-matrix.md#linux-spot-prerequisites) on one Tesla T4 with driver 580.196.07. Earlier OpenGL texel and Vulkan pixel readbacks passed on the host and the shared image 21 root. The desktop trial used the unchanged image 27 root, a private Cage `bb90d095` parent and the image's Hyprland, PipeWire and Punktfunk 0.49.0. At `851b056` direct capture and NVENC returned all 240 HEVC frames through packet loopback without a mismatch.

The client payload at `10aebd1` paired a stock reference client over private loopback in each of two new namespaces. Streamed keyboard input moved the SDL3 Vulkan player. The second desktop loaded score 7 with a fresh home and advanced to 8. NVDEC decoded 288 and 333 frames at the requested 1280×720 mode. The player appeared at four and six distinct horizontal positions in the sampled frames. Both streams delivered non-silent audio. Both desktops exited zero and left no processes in their user namespaces. The VM and disk were deleted. The final marker checks accepted this recording of test results and rejected the preceding failed run offline.

This verifies the test workload, not an agent launch, gamepad, remote network or performance target. An earlier SDL Wayland OpenGL window failed to obtain an EGL display. Offscreen OpenGL readback does not resolve that failure. Linux ARM64 and other GPU vendors were not tested.

## Shared Mesa selection on Windows, 2026-12-19

TASK-26 tested `5bc51b1` with `21-mesa1` (procedure digest `4276520d9f0a32bfcf628ac443728489333e2164bd33006b645871ebcd58c956`). The [provider from PR 50](#shared-mesa-provider-2026-12-17) and `launch.py` match `57ff2d7`. The test reused that g10 image on the Ryzen 5800H desktop. It verified all 111 provider links against the two guest packages. The image definition at `5bc51b1` still selected g9. This test did not rebuild the image or change a release.

Each disposable guest used 5,120 MiB. QEMU loaded renderer `52fe127` and only the process-local AMD 25.8.1 Vulkan driver. The point, query, texel and layer checks passed with TASK-4’s `5f84ebf` candidate. The trial mounted that Gallium file over the matching guest library inside the temporary VM. Venus already matched. Neither bundled application received a test driver path. The generated launch procedure selected the image provider.

- Azahar 2127.1 and Dolphin 2609b each loaded the expected Mesa EGL, Gallium and Venus libraries in three OpenGL samples. Both retained their own EGL and GLX dispatch libraries, Qt, libpng and C++ runtime. Two samples of the unbundled `glxgears` control showed guest GLX Mesa, Gallium and Venus.
- The decoded streams showed Pokémon X’s language selection, Pokémon Colosseum’s memory card prompt and Story Mode menu, and moving gears. Dolphin’s original configured input movie selected Vulkan despite the OpenGL request. That run loaded Venus without Gallium. For the OpenGL comparison, a copy changed only the movie’s 16-byte `videoBackend` field to `OGL`. The first OpenGL sample was black during startup. The later two scenes matched the decoded stream. These menu checks do not certify gameplay in either emulator.
- The separate mGBA development case restored the [Windows native game save](#mgba-gameplay-on-windows-2026-12-19). Both positions, the return step, the open menu and the closed menu matched the earlier guest pictures pixel for pixel. The decoded stream showed Continue and both positions. The separate GL frontend selection was still in effect.

All five 2400 by 1504 HEVC streams reported Wayland DMA-BUF capture and VA-API encoding without a reported CPU path. The application rows remain `UNMATCHED` because the picture comparisons were external. The launcher cancelled Azahar and Dolphin during teardown. The gears process returned 1 and mGBA returned 0. No application window survived cleanup. The guard reclaimed all three temporary disks. The tests do not establish performance, stock Windows driver support or a fresh Mac result.

## Windows trial storage, 2026-12-19

TASK-46 found 95 Windows test disks using 194.15 GiB of allocated space. The authorized cleanup removed 58 obsolete mock disks after checking the filesystem, sessions, pending work, package hashes and exclusive access. A separate pass verified 885 recovered identity and configuration files. The disks released 134.51 GiB. Free space rose from 15.83 to 150.24 GiB. The other 37 disks, recordings and Docker storage were preserved. The g9 and g10 image digests and the Eden station save still matched.

At `b404d21`, the shared matrix checks for 32 GiB on the writable state volume. All 39 tests passed on Linux. Windows passed 37 and skipped two. The Windows Eden inventory reported two ready and none blocked without booting a guest. The shared matrix reuses its disk. The separate private Windows driver now reclaims only its own verified disposable disk. A synthetic ext4 trial verified recovery and removal. Low space, prior state, pending work, a changed state identity and a wrong package all prevented launch or deletion. No production cache or game behavior changed.

## Cemu registration and battle on Windows, 2026-12-19

For TASK-3 (C2/E05), the Windows guest reached a controllable Pokkén Tournament v64 battle on both OpenGL and Vulkan. Runner `9939b02` changes the isolated x86-64 test profile for Cemu `2.6-4`, not the shared image, driver or application. The trials used g10 `57ff2d7`, runtime `52fe127` with its loaded renderer verified, the unchanged `21-loopback1` procedures (`8b2bcf5`), 5,120 MiB and a 2400×1504 HEVC stream at 60 Hz.

**Registration.** At `b3963da` the Vulkan application reported signal 11 on stderr after face selection. The Cemu log still reported `CPU-Mode: 3` despite the legacy text setting. The stack points to file handling. [Cemu fixed a race in a filesystem callback](https://github.com/cemu-project/Cemu/commit/783d88a892) after 2.6, but the stack alone does not prove that race caused this crash. The numeric `cpuMode = 1` selected the single-core recompiler, not the interpreter. The game accepted the offline test name, passed face selection and partner selection, and wrote a new save. Recheck the default mode on a future package before retaining the profile.

**Fresh sessions.** Two clean guests at `9939b02` independently restored all seven files by digest. Both reached the Ferrum map without registration. A private 24-binding GamePad profile used the broker and controlled keyboard input instead of continuously confirming menu items. Both runs entered Single Battle at Ferrum Stadium, paused on command and resumed. OpenGL showed a critical hit. Vulkan reached Battle Results and wrote a changed save. Both exports matched their guest hashes. Both applications remained live until the harness stopped them and exited zero. The Vulkan journal search also matched `coredump` five times without a signal number. The search alone cannot establish whether a process crashed.

**Delivery.** The game used Zink over Venus for OpenGL and selected Venus on Radeon for Vulkan. Each session reported direct Wayland DMA-BUF capture, one VA-API encoder open and no reported CPU path. QEMU used the video engine. The closest central picture matches in the decoded stream appeared in order for eight OpenGL and fourteen Vulkan captures. These are functional observations, not a visual parity score or a latency measurement. Windows System activity during Vulkan boot excludes that run from timing. The controller and input driver remain private test equipment. Neither the ARM64 package nor the [M4 failure](#cemu-image-request-2026-12-18) changed.

**Native control.** Windows Cemu 2.6 and the x86-64 guest both selected CPU mode 1 and Radeon. The Vulkan format query returned the same limits on both paths: 16384×16384×1, 15 levels and 2,048 layers. In both startup traces, image 37 requested 480×288×1, format `B10G11R11_UFLOAT_PACK32`, flags `0x8`, usage `0x17`, one layer and ten levels. Both created views covering levels 0–9 and separate views of levels 0, 3 and 4. This extent permits only nine levels (0–8). The driver accepted the invalid request on both paths. This does not justify raising the limit or clamping the image or view in Venus. The M4 nightly used different usage flags. Native startup was not a native gameplay or performance comparison.

## Gameplay handoff, 2026-12-18

These private trials followed the earlier local streaming checks. None changed production or established a new playable game. The task notes identify the private evidence and the unchanged trials to avoid.

- **C1 and E10:** On M4, Eden `3726c5790d` generated an OpenGL SPIR-V compositor that queried a 1D texture, divided by a zero height and sampled a 2D texture at a clamped vertical coordinate. At pass 398, the five input row averages were 54, 28, 27, 27 and 25. All five output rows averaged 150. The shader already contained that logic before Zink. A stale cache has not been established as the cause.
- **G2:** On Windows, the `5f84ebf` hardware candidate passed texel views but returned zero samples for 15 passes. All eight bytes of the expected red and green layered pixels were zero. Admission stopped before Eden. This does not explain the M4 compositor.
- **C3 and E02:** The official `d1ffd5840` development build with isolated guest GL dispatch displayed a moving Pokémon Ruby introduction on M4 through VideoToolbox HEVC. All 20 samples showed the guest graphics libraries. That introduction did not verify input or saves. The December 19 gameplay checks cover both on the [M4](#mgba-gameplay-on-the-m4-2026-12-19) and the [Windows desktop](#mgba-gameplay-on-windows-2026-12-19). The stable pin did not change.
- **C2 and E05:** With runner `08ee588`, Windows Cemu `2.6-4` accepted name entry but exited at face selection on both APIs. Restoring seven files in a fresh guest returned to name entry. That is not a gameplay save.

## Local stream forwarding and Eden OpenGL, 2026-12-18

The matrix and session probes run on the QEMU host. At `08ee588`, `boot` accepts `local_stream_only` so these probes can use the existing QEMU forward on `127.0.0.1:9777`. The storage harness also requests loopback. Default LAN behavior and guest tailnet access are unchanged. The local probe does not need a firewall exception. Do not suppress Windows security notifications or create a rule for each runtime copy.

All 35 matrix and seven lifecycle tests passed. The inventory reported 27 ready and 17 blocked on M4, and 29 ready and 15 blocked on Windows. Neither inventory scored gameplay. A diskless Windows QEMU socket check using the pinned executable showed only loopback listeners for SSH and UDP 9777. The existing executable already had firewall rules. That check cannot establish what a first launch at a new path displays. An M4 hardware trial used the signed boot procedure with the private graphics candidate. The probe paired on loopback and captured 2400×1504 HEVC. The full Windows guest was not admitted. After the build, Docker Desktop exited but the WSL virtual machine retained about 2.2 GiB. Normal shutdown did not release it. The corrected Windows Mesa packages were recovered from the export and checked without rebuilding.

**C1, G1, E10.** With the separate `950d515` Layer candidate, Eden `3726c5790d` on M4 used OpenGL SPIR-V (`backend=4`). With asynchronous GPU emulation off, one run continued drawing past the earlier stop. Its 32-slice volume had color on every slice and the sampled composite was lit. The displayed station still consisted of broad bands. This is not a reliable stall fix or a playable scene. In a longer debug run Venus refused more host recording memory at the 2816 MiB limit. The export failed and the run is invalid. Do not raise the limit or repeat the long debug run.

A shorter capture confirmed High GPU accuracy, multicore enabled and asynchronous GPU emulation off. The host and guest libraries matched, the original save matched after export, and the guest stopped without a Venus refusal. Eden logged 142,523 zero-size range errors at index 3 and 421 integer-format clear errors. [Eden's OpenGL buffer code](https://github.com/eden-emulator/mirror/blob/8aeb5cdd3d727b3040d5da1f230b005f35a3c577/src/video_core/renderer_opengl/gl_buffer_cache.cpp#L215-L218) clears `GL_R32UI` with `GL_RED`. Its [transform feedback code](https://github.com/eden-emulator/mirror/blob/8aeb5cdd3d727b3040d5da1f230b005f35a3c577/src/video_core/renderer_opengl/gl_buffer_cache.cpp#L364-L371) passes the range arrays to `glBindBuffersRange`. Neither error is a proven cause of the bands. Do not change Mesa validation to accommodate these calls. The Layer change remains outside the published image.

## Upstream reuse and patch ownership, 2026-12-18

The goal of this block was to stop maintaining duplicate implementations without changing the release manifest. The December 15–16 gameplay baseline did not change. The previous total of 71 counted only six Mac patch files. At `7ecf64f` the repository actually contained **88** tracked `.patch` files. The new tree contains **76**, all distinct by Git blob. This removes 12 files, not 12 independent runtime fixes.

| Component | Before | After | What the comparison established |
|---|---:|---:|---|
| Mac builder and renderer | 12 | 10 | [OmacVM `a039f51071`](https://github.com/gillesgoetsch/OmacVM/commit/a039f51071eb8209fd4a39f43d6b8c0ad6e2d78a) is one commit past the previous pin. Its fence condition and action match the local change. Its pinned KosmicKrisp alignment patch is byte-identical. Removed both local patches and the standalone driver build script. |
| Windows runtime | 57 | 57 | All 34 inherited QEMU patches and nine inherited renderer patches match [TryOmarchy `a84df56b32`](https://github.com/omacom/try-omarchy-windows/tree/a84df56b327878843729a2bfe01ec739121af205/runtime-build) in order, digest and file content. The two source commits match too. Keep this snapshot in the source package. Do not maintain a second copy or fetch a mutable branch during builds. |
| Duplicate Windows research directory | 9 | 0 | Every file matched the [locked renderer series](../hosts/windows/runtime-build/patches/virglrenderer/) byte for byte. The build, license and source archive inputs did not change. All 57 lock entries passed `validate-lock.py`. |
| Guest Mesa and Linux | 8 | 8 | The published series stays pinned. Removing WSL-only `0002` and `0003` from a clean Mesa 26.3.2 comparison changed only three D3D12 files. The other 12 patch targets were identical. |
| Test-only patches | 2 | 1 | Removed the superseded encode feedback retry, retained the separate Mac fence-order trace and kept both out of production. |

**Mac verification.** At `f208ca4` OmacVM's own regression rejected the unpatched loop and passed the replacement. The clean M4 build ran the regression against the actual patched QEMU source. A Venus ring completion no longer needs a Gamer patch to prevent premature release of unrelated OpenGL work. The build verified both patch manifests, the signature and the image, command, sampler and video suites. Both image paths passed 129 cases. The KosmicKrisp command suite reported 507 cases with four skips. The two MoltenVK command runs reported 28 and 40 skips. Three encoder checks reported zero early completions. The prior separate Metal validation evidence applies to the unchanged image test and driver sources, not a new validation-layer run.

The matrix inventory reported 17 blocked and 27 unmatched cases. Those are not gameplay passes. The isolated package check passed its shared preflight and booted the existing `g9` image. Both loaded libraries matched the extracted package. Wayland `vkcube` used Venus with Zink selected. Punktfunk delivered direct DMA-BUF capture and the hardware-required VideoToolbox HEVC encoder opened at 2400×1504. All 50 decoded samples were distinct, with sustained center movement after startup. No host refusal appeared. The client exited successfully and the guest powered down cleanly. This is a compatibility test, not matched throughput, a zero-copy proof or gameplay acceptance.

**What remains downstream.** The [Mac recipe](research/patches/omacvm-runtime/README.md) retains the packaging and driver selection changes, guard label, renderer synchronization, shader and image handling, Metal sharing, sampler checks and regression inputs. These address different operations from QEMU fence matching. Windows retains QEMU `0035`–`0036` for timeline separation and sparse storage. Renderer `0010`–`0021` cover memory, resource and fence handling, diagnostics, GPU encoding and empty vertex input. Recheck the corresponding regressions before retiring them. WINQ's renderer tip matched the pin. Its newer QEMU [nested virtualization](https://github.com/cmspam/winq-emu-qemu/commit/d2e21afb) and [UTF-8](https://github.com/cmspam/winq-emu-qemu/commit/bf211fd8) changes overlap `0001` and `0009` but are not equivalent. The former handles a narrower error. The latter does not set the C runtime locale for both executables. Do not discard either inherited change on title alone.

The [Mesa series](research/patches/mesa/README.md) still needs independent color, completion, descriptor lifetime and video driver checks. Against the Mesa mirror at `463e59ebbb`, `0001`, `0002`, `0003`, `0005` and `0006` still applied forward. Changed context in `0004` and `0008` was not proof of a fix. The upstream compositor still bound `shader_params` directly and the video paths still used the ordinary loader. The [kernel alignment patch](research/patches/linux/README.md) still applied forward to Linux `f9a8dc781b`. Retest older bundled Mesa on a 16 KiB host before retirement. A clean patch application is a source comparison, not a hardware test.

The WSL patches have no current VM consumer. The next justified Mesa release must remove them and test both architectures. Changing the series now would trigger package and image publication for an inactive driver. Do not overwrite `g9` or the separate `g10` candidate. Compare maintained alternatives before adding another subsystem. [Wolf](https://github.com/games-on-whales/wolf) addresses container sessions and [Sunshine](https://github.com/SunshineStream/Sunshine) addresses streaming. Neither comparison proves support for our guest GPU path. See the [mandatory delivery rules](delivery-standard.md#use-upstream-first).

## Station submission and maintenance decision, 2026-12-18

The separate [scene branch checkpoint](https://github.com/nyc-design/Gamer-Arcade/blob/950d515/docs/arcade-status.md#station-submission-stall-2026-12-18) is not in the release. Windows confirmed a failed vertex link and stale stage. The corrected Layer candidate passed the M4 two-layer test. Vulkan camera movement reversed, but 124 later OpenGL SPIR-V pictures were identical despite verified guest stick values. This was guest input, not end-to-end streamed control proof.

On M4 the draw and Gallium counters stopped. Three drawing-thread samples waited in Eden's mutex acquisition. The CPU stacks indicate a buffer-cache modified-range traversal. They do not establish why the traversal stalled or why the earlier image was banded. Changing CPU backends did not restore motion. Do not add another Mesa patch without an independent shared failure. The Windows build finished, but memory blocked guest admission. Neither the existing Vulkan success nor the Mac package change proves moving OpenGL gameplay.

## Cemu controller profile, 2026-12-18

The M4 OpenGL test advanced past the title with a normal player-one Wii U GamePad profile in a fresh session. Runner `f8e2575` used the same `ebfee51` package, `57ff2d7` image, 4,608 MiB, pinned ARM64 nightly and Pokkén v64 as the [unconfigured control](#cemu-streamed-input-2026-12-18). The image and runtime hashes matched. No emulator or platform code changed.

After stream connection, a private setup check used the pinned package’s SDL3 library. It required a single stable gamepad and verified that its event node belonged to the broker. The first controller profile used the complete SDL identifier prefixed with `0_` and 24 mappings. The setup check rejected ambiguous devices, an empty identifier, a non-broker device and an existing profile. These checks used test data before the guest run.

Cemu held the matching event device in all 39 samples where the process was present, compared with none of 33 previously. Both face buttons registered in 39 of 40 two-second intervals. The probe logged eight snapshot reports but no completion marker. The 4,480-frame HEVC recording showed the introduction by frame 1,080. Dialogue advanced to the trainer name prompt, which required the Wii U GamePad at frames 4,080, 4,200, 4,320 and 4,440. This demonstrates input response, not battle gameplay or save restoration.

The graphics controls and loaded package checks passed. The application log reported OpenGL, the multi-core recompiler and 20 unclassified shader warnings. No signal was observed. The application exited, the VM flushed, unmounted and stopped, and guarded recovery reclaimed 1,688,555,520 bytes. The result remains `UNMATCHED`. Use supported GamePad text entry or a verified post-registration save to reach a battle. The Vulkan image request remains a separate failure.

## mGBA gameplay on Windows, 2026-12-19

TASK-2 used runner `10761e6` and the same `21-loopback1` procedures as the M4. The official x86-64 development AppImage reports `0.11-9234-d1ffd5840`. Stage it as `mGBA-0.11-9234-d1ffd5840-x64.AppImage` with SHA-256 `8b426aa532addf97bd9c9d1960af8d2da7e5a2855f148b09295fcb5e152ba2e2`. Use the capitalized `.AppImage` suffix because the Windows trial cleanup guard checks the exact spelling. The application loaded guest GL dispatch and Mesa EGL. The x86-64 package did not include its own GLES library.

Both 5,120 MiB guests used image `57ff2d7` and TASK-4’s isolated Layer candidate `5f84ebf`. The private driver selected AMD 25.8.1 for the agent process tree without changing the installed driver. QEMU loaded only the expected AMD Vulkan driver and renderer `52fe127`. The point, query, texel and layer checks passed in both guests. The application loaded the expected Gallium and Venus libraries in all four samples.

Direct SDL controller input started Pokémon Ruby, opened the in-game menu and wrote a 131,088-byte save. A fresh VM and profile received only a verified copy of that save. Continue restored the truck scene pixel for pixel. Moving up matched the first session’s second position exactly. Moving down returned to the original frame. The shader changed only the upper 2,256 by 752 pixels starting at x=72. Re-enabling the shader restored the same tinted frame. Both sessions reported Wayland DMA-BUF capture, one VA-API encoder open and no CPU capture path. Both streams were 2400 by 1504 HEVC. Decoded frames from the second stream matched Continue, the tinted scene and both player positions in the guest captures. The restored application exited with code zero. Both guests shut down cleanly.

The matrix records `UNMATCHED` because gameplay and image comparisons require separate interactive checks. This verifies one desktop configuration, not the installed driver, a performance target or a shared production library policy. The default `mgba` case still selects 0.10.5.

## mGBA gameplay on the M4, 2026-12-19

TASK-2 (C3/E02) used runner `878905b`, the `21-loopback1` procedures (digest `8b2bcf5051d6977459457a7bafdd37985cb1e8fd9c2188def9ec95ea3eb697b6`), guest `57ff2d7`, host package `ebfee51` and 4,096 MiB of guest memory. `check --only mgba-dev --lane gamer` expects the official `mGBA-0.11-9234-d1ffd5840-arm64.appimage` with SHA-256 `4219046c1eb6654d0aeb0b5ed47f86ace6add62db8dbb8e69ccc81038d160ab2`. The development build accepts the guest ES 3.2 context that [0.10.5 rejected](#mac-mgba-context-selection-2026-12-18). Neither build was patched.

The runner stages a private game copy because mGBA writes saves beside the game. It selects the Qt OpenGL display and maps SDL controller buttons with `[gba.input.SDLC]`. The guest graphics directory exposes only GL frontends to the selected test process. All eleven samples showed guest GLES, Mesa EGL, Gallium, Venus and the OpenGL hook alongside bundled libepoxy. Both loaded host libraries matched the package. There was no global library override or graphics version cap.

The interactive test supplied a copy of a 131,088-byte in-game save from the earlier direct controller session. It supplied no previous profile or emulator state. Start reached Continue and A restored the truck scene pixel for pixel. Moving left shifted the scene by 150 pixels. Moving right restored it exactly. Start opened the menu and B closed it. The top-half preset changed only the upper 2,256 by 752 pixels of the game at x=72. The lower half and both side borders were unchanged. The guest reported Wayland DMA-BUF capture and one VA-API open. The host encoded 2400 by 1504 HEVC. The save digest was unchanged after reload, the application exited with code zero and the guest shut down without a Venus refusal.

The interactive driver provided the controller events, save transfer and frame comparisons. The matrix alone does not automate gameplay or award a pass. This result does not establish Windows coverage, performance or a production graphics policy for other applications.

## Mac mGBA context selection, 2026-12-18

Three instrumented M4 sessions used runner `62382ff`, package `ebfee51`, image `57ff2d7`, 4,096 MiB and the official [mGBA 0.10.5 ARM64 AppImage](https://github.com/mgba-emu/mgba/releases/tag/0.10.5). The release download and the staged file matched byte length and SHA-256. The two library configurations failed at different stages.

With the bundled GLES library, EGL reported ES 3.2 on hardware Zink over Venus. The bundled frontend returned an empty version with the same context current on the same thread. A window surface became current and the observer recorded 61 successful buffer swaps before its logging limit. The guest HEVC recording yielded 69 samples at 30-frame intervals. None of the last 20 center crops had a channel above 16. The final 15 showed no pixel changes above 20. The application exited on stop, but the game area stayed black.

With the guest graphics libraries in a diagnostic profile, the earlier EGL trace showed a successful window surface and a current surfaceless context. A separate probe of the running `mgba-qt` executable recorded successful Qt context creation, a request for ES 2.0, a returned format of ES 3.2 and a false return from [DisplayGL::supportsFormat](https://github.com/mgba-emu/mgba/blob/0.10.5/src/platform/qt/DisplayGL.cpp). [Display::create](https://github.com/mgba-emu/mgba/blob/0.10.5/src/platform/qt/Display.cpp) rejected the renderer before gameplay. The stream showed a setup or error dialog. The stop request still reported `running`, so this is not a clean application exit. The follow-up journal collection failed after the decision trace was saved.

The first observer expected the process name to match the executable. The actual process name was `AppRun`. The next probe verified the executable digest but could not register the version probes. Only the final diagnostic supplied the version comparison. The graphics controls and package path and hash checks passed. All three VMs flushed, unmounted and stopped. Guarded recovery preserved the identities and reclaimed the disposable disks. No library replacement, version override or performance result follows from these observations.

Runner `4c60b72` checks the official ARM64 package digest before delivery. All 35 matrix tests passed on Linux. On the Mac, 33 passed and two Linux-only tests were skipped. The E02 check admitted OpenGL and blocked the unsupported Vulkan recipe. The new pin does not change the image or procedures. Interactive play and shader placement remain open.

## Cemu streamed input, 2026-12-18

Two private M4 sessions used runner `f86473d`, package `ebfee51`, image `57ff2d7`, 4,608 MiB and the [pinned ARM64 nightly](#cemu-recompiler-selection-2026-12-18) with Pokkén v64. Each used a fresh OpenGL profile without a controller configuration. The upstream client sent alternating face buttons and moving axes. The first observer enumerated devices only at launch and found no gamepad. That observation cannot establish missing input.

The second observer checked every two seconds. The broker gamepad was absent at the first check and readable at all 33 subsequent checks. Both face buttons registered in each of those 33 intervals. Cemu was running at all 33 checks. None showed an open input event device in the Cemu process or a controller profile XML file. Sampling cannot exclude brief opens. This verifies delivery to the broker, not consumption by Cemu.

The two guest streams contained 5,586 and 4,640 frames. Sampling every 120th frame showed moving images and a recurring title prompt. The second recording still showed the prompt at frame 4,200. Neither session demonstrated a response to input or interactive play. Both logs reported OpenGL and the multi-core recompiler. Cemu mapped bundled SDL3, Gallium 26.3.2 and Venus. Shader warnings remain unclassified.

The query and texel controls passed. The loaded executable and libraries matched the package paths and hashes. Both sessions exited, flushed, unmounted and stopped. Verified identity recovery preceded reclamation of 1,881,235,456 and 1,852,092,416 allocated bytes. Both results remain `UNMATCHED`. No benchmark ran.

## Cemu recompiler selection, 2026-12-18

Both the old `2.6-4` and nightly `2a7f632d2` AppImages contain AArch64 executables. Both matched their published package digests. Executable architecture alone does not identify the code generator. Upstream `PPCRecompiler.cpp` in `v2.6` calls the x64 generator. The nightly selects `PPCRecompiler_generateAArch64Code` on ARM64. The extracted nightly contains that generator's diagnostics and AArch64 assembler symbols. Both builds contain the same initialization message.

The [older signal 4](evidence-through-image-19.md) is not the [nightly Vulkan failure](#cemu-image-request-2026-12-18). The nightly reported the multi-core recompiler before the invalid image request and subsequent abort. That run does not verify all recompiled instructions. The earlier OpenGL log contains shader warnings. The recording alone does not verify gameplay.

At `68f142e`, the matrix selected the pinned nightly instead of looking for an x86-64 package and unconditionally blocking the Mac. The M4 guest preflight for E05 returned two ready, zero blocked. Both rows remain `UNMATCHED`. All 34 matrix tests passed on Linux. The Mac passed 32 and skipped two Linux-only tests. No new VM or timing run was needed. The Windows package, guest image, procedures and original campaign results are unchanged.

## Cemu image request, 2026-12-18

On the M4, one diagnostic boot used g9, the `5ee65b7` renderer with the mip logger, the arm64 Cemu nightly `2a7f632d2` and Pokkén v64. The guest reported the multi-core recompiler. The observer verified the mounted executable and bundled Vulkan loader and virtio driver. The host loaded the expected renderer and KosmicKrisp libraries.

Guest image creations 33–36 succeeded at one mip level with dimensions 8×4, 1×8, 4×2 and 128×80. Call 37 requested 480×288×1 with ten mip levels. The host decoded the same extent and count. Both sides also agreed on format 122, type 1, usage `0x80017`, flags `0x8`, tiling 0, one layer and one sample. The guest received `VK_ERROR_FORMAT_NOT_SUPPORTED`.

The largest dimension permits only nine levels. The excessive count was already present at the Vulkan API boundary before Venus. Do not change the host limit. This does not explain how Cemu chose the count or diagnose the separate recompiler failure. The guest shut down cleanly and the private harness preserved identity before reclaiming the trial disk.

## Private trial storage, 2026-12-18

The M4 diagnostic harness created a new persistent state directory for every output directory. The 40 data disks belonged to different test identities. Their combined allocation did not measure how much one installed agent retains after shutdown.

Of those disks, 38 had clean filesystems, no open handles, local mock enrollment, empty sessions and no unknown files. Cached packages matched the source fixtures by SHA-256. The operator recovered and verified 535 identity and configuration files before removing the disposable disks. Free space rose from 15.51 to 81.23 GiB. One remaining disk was open and another contained a command record. Both were retained. The installed agent and its disk were untouched.

The private harness now applies the same checks to its own trial after shutdown. Syntax checks and simulated success, failure and isolation cases passed. This is not a change to the production cache or evidence of eviction under a storage budget.

## Packaged Mac station replay, 2026-12-18

A fresh M4 boot used `ebfee51` with the `57ff2d7` image. Both loaded libraries matched the verified package. Eden reported OpenGL 4.6 over Zink and Vulkan 1.4. Its process mapped Gallium and the virtio driver. Guest graphics checks passed and the input monitor saw both buttons. Eden remained present in all 58 late memory samples. The original, restored and exported save digests matched.

All 76 sampled pictures after the fade were entirely black. In this comparison the central scene stayed dark in the prior OpenGL recording too. The Vulkan reference showed movement and 96.03–97.79% of the sampled region was visible across four intervals. The packaged replay lacked even the earlier OpenGL overlays, so equal game progress is not established. This is not evidence that the package caused the failure. The guest flushed writes, unmounted and shut down. The private cleanup checks preserved identity and reclaimed the trial disk. No benchmark ran.

## Mac station shader installation, 2026-12-18

The M4 used package `ebfee51`, image `57ff2d7`, Eden `3726c5790d` and a 4,608 MiB ceiling. At volume draws 1, 48 and 120, Eden requested vertex program 60. Compilation failed because `gl_Layer` was undeclared. Linking failed too. Program 58 remained active immediately after the bind and at draw entry. Program 58 did not select a layer. Fragment program 61 linked and ran without a geometry stage. At draw 120 the [three sampled input rows](#mac-station-composite-inputs-2026-12-18) had 1,798, 1,748 and 1,783 lit pixels. The volume and composite output had zero RGB.

Eden's `SetupOutPerVertex` in `src/shader_recompiler/backend/glsl/glsl_emit_context.cpp` redeclares `gl_PerVertex` without `gl_Layer`. The generated vertex stage uses the omitted member. Independent separable GLSL 460 controls on hardware Zink over Venus reproduced the rejection with both default and compatibility profiles. Adding `int gl_Layer;` to the block or leaving the entire block implicit passed compilation and linking in both profiles. The [Windows replay](#windows-station-volume-replay-2026-12-18) tested the active program, not whether the intended program linked. Neither a Windows Vulkan stage comparison nor a new OpenGL bind trace ran because the host did not meet the admission requirements.

Withholding `GL_ARB_shader_viewport_layer_array` from one diagnostic process selected Eden's existing geometry path. The first observed draw changed an empty volume to 32,743 nonzero RGB texels out of 32,768 across all 32 slices. Vertex 61, geometry 62 and fragment 63 compiled, linked and were active. Geometry 62 referenced `gl_Layer`. The composite sampled the same volume storage, but draw 1 used a placeholder scene and draws 48 and 119 had dark floating-point rows. No sampled output pixel exceeded the light threshold. **This verifies layered writes, not recovery of the lit scene.**

Two earlier attempts stopped before launch. A separate probe that requested the withheld feature exited with signal 11 and is inconclusive. The first application comparison lacked a draw report and showed a bright static center. The instrumented comparison above showed a black static center. Across the [four late intervals](#station-gameplay-comparison-2026-12-18), neither recording showed central changes above 20/255 between samples. The Vulkan reference had 96.0–97.8% central visibility and movement in every interval. No override was deployed.

The stock trace and both application comparisons passed the guest query and texel controls. The loaded executable and both libraries matched package paths and hashes. Eden mapped system Gallium and Venus, both pad buttons registered and the restored and exported saves matched. All five trials flushed, unmounted and stopped. Identity recovery preceded disk reclamation. No performance measurement ran.

## Mac station composite inputs, 2026-12-18

Two M4 replays used the [same package and image](#packaged-mac-station-replay-2026-12-18), Eden `3726c5790d` and 4,608 MiB each. The first observer saw the same draw as the [Windows volume replay](#windows-station-volume-replay-2026-12-18): 32 instances of a single triangle into a complete layered 32³ `RGB10_A2` attachment. The tracked vertex source contained `gl_VertexID` but neither `gl_InstanceID` nor `gl_Layer`. The fragment source contained `gl_Layer`. No tessellation or geometry stages were bound.

The first draw changed alpha from zero everywhere to nonzero at all 1,024 positions of slice zero. RGB stayed zero throughout the volume. This live observation differs from the absence of writes in the isolated Windows hardware replay. The first composite bound a placeholder, and the floating-point image at draw 32 was still dark. Neither draw established loss of a lit scene.

The second observer waited for a 1920×1080 floating-point input with at least half the middle row above 0.047 in at least one RGB channel. It required the bound 3D view to share storage with the volume producer. Three qualifying draws over four seconds used two alternating source textures. Each entry below counts lit pixels out of 1,920 per row.

| Volume draw count | Floating-point input at 25%, 50% and 75% of image height | RGBA8 output immediately after the composite |
|---|---|---|
| 119 | 1,798 / 1,739 / 1,784 | 0 / 0 / 0 |
| 137 | 1,761 / 1,672 / 1,783 | 0 / 0 / 0 |
| 148 | 1,800 / 1,740 / 1,786 | 0 / 0 / 0 |

In each draw the 3D input had zero RGB in all 32,768 texels and nonzero alpha only on slice zero. The one-dimensional input returned zero red. Every sampled RGB component of the output was exactly zero. The [Windows composite](#windows-station-composite-inputs-2026-12-18) showed the same loss before encoding. These draws do not establish which input causes the loss or why the volume is black.

Starting at frame 1,200, every thirtieth frame of the guest recordings gave 71 and 70 samples respectively. The center was entirely black throughout. No color channel changed by more than 20 on the 0–255 scale between consecutive late samples. Both input buttons registered, but continued game progress was not established.

Both runs passed the guest query and texel controls. The loaded executable and both libraries matched the package paths and hashes. Eden mapped system Gallium 26.3.2 and Venus. The original, restored and exported saves matched. Both guests flushed, unmounted and stopped. Verified identity recovery preceded reclamation of 2,051,842,048 and 2,054,369,280 allocated bytes. No benchmark ran.

## Windows station draw trace, 2026-12-18

The `57ff2d7` Windows guest used `52fe127`, Eden `3726c5790d`, the same station restore and input sequence, and 5,120 MiB of memory. An initial observer stalled before a game window opened. The corrected observer preserved the loader’s caller on `RTLD_NEXT` lookups. Eden then mapped system Gallium and the Venus driver. The loaded renderer path and DLL hash matched the control. The restore and independent export matched the source save.

Six guest captures showed 0–3.98% visibility in the [central region](#station-gameplay-comparison-2026-12-18). Three bounded traces recorded 350 framebuffer transitions each. In one span two offscreen passes each submitted 184 draws with 487,620 vertices or indices. A third submitted 247 draws with 778,563. These counts establish that substantial geometry reached the OpenGL entry points, not that fragments survived or that the correct image reached the final composite. The first trace did not read attachment contents.

The attachment observer sampled the same Windows stack. The launcher granted 4,096 MiB on its first boot. At tick 130 the guest had no available memory or free swap. The kernel reported killing Eden before the readback window. The requested 5,120 MiB is a ceiling, not a guarantee. This run supplies no picture evidence.

With 5,120 MiB the observer read the central 60% of the middle row of large attachments. The 247-draw pass produced varying depth and nonzero color in three outputs. A later 1920×1080 floating-point image had 1,114 of 1,152 samples above 0.047 in at least one RGB channel. After a 1×1 pass and a 32×32 pass, a three-vertex draw to an eight-bit RGBA target produced zero RGB across the sampled span. The later overlay target also had a black center. This localizes the search to a late stage rather than absent geometry or encoding. It does not yet identify the input views of the three-vertex draw.

This run did not establish continued game progress. All six guest captures had a black center and the same overall visible fraction. The rendering trace stopped growing and a guest CPU thread stayed busy. The restore and export matched the original save. Keep the earlier changing-overlay recording as the uninstrumented reference.

A separate metadata capture matched the actual texture views by their underlying storage. The three-vertex composite bound a view of the floating-point image and a view of a layered 32×32×32 `RGB10_A2` texture. A 96-vertex draw produced that texture without an active geometry shader. The output mask enabled all four channels. The later readback trigger missed the draw because submissions had stopped. Moving the trigger earlier sampled a different sequence of draws. Neither run proves the contents of the sampled three-dimensional view. Both preserved the save.

Triggering on the 96-vertex layered draw itself captured the texture and its sampled view. Both contained zero RGB across all 32,768 texels and exactly 1,024 nonzero alpha values. The alpha count does not establish which slices received writes. The floating-point source was also dark along the three sampled rows in that invocation, so it cannot explain the earlier loss of a lit source. Six guest captures showed 0–4.53% central visibility. The source, restored and exported saves matched.

An independent OpenGL control drew 96 vertices to generate a 32³ `RGB10_A2` gradient. A second draw sampled each slice into a 32×32 RGBA output. Each case ran in a fresh process without a warm-up clear. The hardware path returned 1,024 incorrect output pixels. Both the direct storage and two-view cases retained all 32,768 uploaded marker values. The uninitialized case read back zeros throughout. On the same guest, separate llvmpipe controls matched all 32,768 gradient values and 1,024 output pixels in each case. The software controls check the test, not the platform.

In two more fresh hardware processes the same shader wrote zero of 1,024 expected values for slice zero. This happened both with a single-slice attachment and with a layered attachment. The remaining 31,744 uploaded values were preserved in both. The software controls passed.

A separate preservation test required a red background on the right half of each slice and a gradient on the left. The test cleared the actual attachment to red and restricted the draw to the left half. With and without views, both renderers preserved 16,384 red texels, drew all 16,384 gradient texels and returned the correct 1,024 composite pixels. This control does not replace the failing fresh draws. The contrast is consistent with the [fresh draw failure](#direct-windows-vulkan-draw-2026-12-18), not proof of a layer selection failure or of Eden’s cause. No clear was added to the platform.

These Windows trials reused one private test disk. After shutdown the filesystem was clean, sessions were empty and both cached packages matched the original fixtures. The harness preserved the mock identity and verified recovery before reclaiming 1,754,726,400 allocated bytes.

## Windows station composite inputs, 2026-12-18

A private observer sampled three separate pairs of draws during the same station replay on Windows. The trial used the `57ff2d7` guest, renderer `52fe127`, Eden `3726c5790d` and 5,120 MiB. The observer resolved sampler uniforms and texture bindings at draw entry. It read the destination immediately after each draw returned. It did not substitute textures or clear any attachment.

The 96-vertex draw used a complete layered framebuffer with a 32³ `RGB10_A2` texture. All 32,768 texels had zero RGB before and after every observed draw. Only slice zero had nonzero alpha, at all 1,024 positions. The observer found `gl_VertexID` but not `gl_Layer` in the vertex shader source strings it tracked. No geometry shader was bound. Those observations do not establish whether the draw wrote identical values or why the volume remained black.

The next triangle sampled that same volume through a different view. A one-dimensional input also returned zero red. The two-dimensional floating-point input alternated between two storage objects. Each cell below counts pixels with at least one RGB component above 0.047 out of 1,920 pixels per row.

| Draw pair | Floating-point input at 25%, 50% and 75% of image height | RGBA8 output at the same rows |
|---|---|---|
| First | 1,800 / 1,849 / 1,920 | 0 / 0 / 0 |
| Second | 1,697 / 1,918 / 1,920 | 0 / 0 / 0 |
| Third | 1,819 / 1,891 / 1,920 | 0 / 0 / 0 |

All sampled output RGB values were exactly zero. The guest capture at tick 158 had 55.58% central visibility. The following five captures at ticks 180 through 255 had none. The loss is visible at the composite, before presentation or encoding. A working OpenGL comparison still needs to distinguish the volume producer, the other inputs and the composite state. This result does not identify the cause on the Mac or link the game to the separate fresh-draw failure.

The loaded renderer path and DLL hash matched. Eden reported Zink over Venus. A separate inspection action failed, so this trial has no independent process library map. The sampler completed 320 observations. The original, restored and exported saves matched. The VM stopped cleanly. After verifying the sole cached package, empty sessions and identity recovery, the harness reclaimed 4,455,464,960 allocated bytes. This diagnostic is not a timing result.

## Windows station volume replay, 2026-12-18

Two more [station observations](#windows-station-composite-inputs-2026-12-18) identified the exact OpenGL draw on `57ff2d7` with renderer `52fe127`, Eden `3726c5790d` and 5,120 MiB. The earlier total of 96 vertices was **32 instances of one three-vertex triangle** starting at vertex zero. Neither tessellation nor geometry stages were bound. The captured vertex source used `gl_VertexID` but contained neither `gl_InstanceID` nor `gl_Layer`. The fragment source contained `gl_Layer`. Both composites again sampled a lit floating-point image and a black volume.

After Eden stopped, separate processes replayed the second producer draw with the captured stage sources, uniform buffer ranges, raster state and two views of the layered texture. The control cases uploaded a red marker instead of the original contents. The last control also replaced the fragment output with constant magenta. No case added a clear. Each replay generated 32 primitives. The counts below are for the isolated replay, not the live game.

| Initial volume and fragment shader | Zink over Venus: samples passed / texels changed | llvmpipe: samples passed / texels changed |
|---|---:|---:|
| Captured contents and original shader | 0 / 0 | 32,768 / 0 |
| Red marker and original shader | 0 / 0 | 32,768 / 1,024 |
| Red marker and constant magenta | 0 / 0 | 32,768 / 1,024 |

The software controls changed only slice zero. The original shader wrote black there and the constant shader wrote magenta. With the captured contents both renderers returned the same black volume, despite the different sample counts. Restoring rasterization alone would not make this replay populate the other 31 slices. The software control is not a working gameplay reference. Compare how a working path selects the layer for each instance before attributing the scene loss to a driver or the application.

The QEMU module path and DLL hash matched. Eden mapped system Gallium 26.3.2 and Venus. The sampler completed 322 observations, but five consecutive guest captures had the same central visibility. This run does not establish continued gameplay. The original, restored and exported saves matched. After shutdown, the cached fixture and identity recovery passed verification. The trial reclaimed 1,697,054,720 allocated bytes. Neither the Mac nor performance was tested.

## Station gameplay comparison, 2026-12-18

On Windows the existing `57ff2d7` guest recordings used renderer `52fe127`, Eden `3726c5790d`, the same station save and the same controller sequence. The save digest was unchanged in each run. Three guest output captures at sampler ticks 158, 220 and 255 span about 97 seconds per run. OpenGL showed changing overlays over a black scene before encoding. Vulkan showed the station and movement.

For each recording, the comparison sampled every 73rd decoded picture at 160×100. It matched the three guest captures by the smallest mean absolute channel difference. Between the first and last matches, 0–4.5% of the central region was visible in 18 OpenGL samples versus 98.4–100% in 20 Vulkan samples. The region covered columns 32–127 and rows 23–56. A pixel counted if any RGB channel exceeded 12. These nearest matches are not synchronized frames.

On the M4, the earlier g10 OpenGL recording and a Vulkan station reference each supplied 45 samples across four post-load intervals. The OpenGL region stayed at 2.14% visible with no median movement. Vulkan showed 97.88–98.71% visibility and motion. Both sessions restored and exported the same save. The controller sequences differed and the recordings lack individual input acknowledgements. The persistent picture difference rules out a single transition frame, not an application or driver cause. Memory pressure reached warning level before the new `ebfee51` test, so no new Mac guest started.

A separate Windows replay disabled Zink command reordering for the application only. It used the same g10 image, 5,120 MiB guest, renderer DLL, save and input sequence. The loaded DLL matched `52fe127`. Eden mapped system Gallium 26.3.2 and Venus. The process environment showed `ZINK_DEBUG=noreorder` at all six captures.

The early overlay matched but the scene did not return. Five guest captures between ticks 180 and 255 were black. The last 29 of 91 stream samples were also dark. Between ticks 180 and 300, `CPUCore_2` was the busiest thread with more than 90 CPU ticks per observation in 121 of 121 samples, versus zero observations meeting both conditions in either reference. The later dialogue did not match, so this run does not isolate the cause of the original failure. Do not change the default. The exported save matched the original. QEMU and both listeners stopped. The disposable disk was removed after verification. No performance comparison was made.

## Direct Windows Vulkan draw, 2026-12-18

A standalone Vulkan 1.3 hardware test used the vertex and fragment shaders captured from the [Windows guest point test](#windows-queue-fence-validation-2026-12-18). Each case started a fresh process on the same Radeon device without QEMU, Venus, Zink or OpenGL. The test uploaded 25 blue pixels, drew a white point with attachment load and store enabled and read back the whole image. It reproduced zero samples and an unchanged blue center. Disabling explicit validation also reproduced the failure. The validation runs reported no core or synchronization errors.

A conventional render pass, dynamic rendering, two draws, a full memory barrier and separate submissions all failed to recover the point. Removing the query still left the image blue. A full-screen triangle also produced zero samples, both at 5×5 and 257×257. An empty pass on another image did not help. Clearing that other image through either a render pass or a transfer command restored the point and preserved all 24 neighbours. The triangle control covered all 25 pixels at 5×5.

The missing draw can occur outside virtualization. This does not identify the driver as the cause or explain the cross-host Eden failure. The clear remains a diagnostic control only. No production workaround or timing change was made.

## Windows native driver comparison, 2026-12-18

A legacy Vulkan 1.2 render pass tested the same physical Radeon through two implementations. The original SPIR-V 1.6 modules were not valid inputs to the older API. The test changed the module version to 1.5 and validated both modules with `spirv-val --target-env vulkan1.2`. With the Vulkan memory model requested, the proprietary driver still returned zero samples. The hardware Direct3D 12 implementation rejected device creation because it lacks the Vulkan memory model and device scope. This refusal is not a failed draw.

A second pair used the same instructions on both implementations with the GLSL450 memory model and without those two capabilities. Both modules passed validation. Each fresh process uploaded 25 blue pixels, drew one white point with a precise query and read the full result. Neither test used an extra clear, QEMU, Venus or Zink.

| Hardware path on the same Windows PC | Samples | Center | Blue neighbours |
|---|---:|---|---:|
| Native Vulkan 1.3.260, driver 26.12.1 | 0 | Blue | 24 |
| Dozen 1.2.359 over Direct3D 12, Mesa `e3fc7749c6` | 1 | White | 24 |

The test excluded Microsoft Basic Render Driver. The working path also lacks `shaderOutputLayer`, so the common-feature result does not establish a replacement for the guest driver. The difference depends on the implementation. It does not establish the cause of the game failure.

A separate hidden native OpenGL 4.6 context tested the [layered gradient](#windows-station-draw-trace-2026-12-18). The native linker required an explicit `gl_PerVertex` output declaration. With that declaration and known initial data, three direct-storage trials produced all 32,768 correct texels. Three trials using distinct views retained every initial value instead. The trials used fresh processes and reversed the order. Without initial data, both paths missed the draws. The half-image preservation controls passed with and without views. The guest failed even the initialized direct-storage case, so native and guest outcomes are not identical. No production initialization, driver preference or fallback changed.

## Windows queue fence validation, 2026-12-18

The Windows Radeon host booted the same `57ff2d7` guest with [the renderer from #57](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50226742505) at `378167a`. The archive, source lock and renderer checksums matched. QEMU loaded the expected DLL from a copy of the pinned runtime. The [previous renderer](#windows-decoded-vulkan-draw-2026-12-18) requested an unsupported `SYNC_FD` export for an internal queue fence. The queue waits on that fence directly and recycles it. The correction leaves guest-requested exports and native descriptor support unchanged.

With core and synchronization validation active, none of the four processes reported `VUID-01446` or another validation error. Both query runs reported ten unused fragment output warnings each. All four processes reported a deprecated validation setting.

| Windows hardware check | Host draws | Result |
|---|---:|---|
| Fresh point without a clear | 1 | The query returned zero. All 25 pixels stayed blue instead of just the 24 neighbours. |
| Unchanged `query_results.py` | 15 | The first 15 passes returned zero samples. The test stopped before the remaining counts, timestamps and reuse. |
| Diagnostic point after an unrelated framebuffer clear | 1 | One sample passed. The center was white and all 24 neighbours stayed blue. |
| Diagnostic query with a clear | 658 | Counts 15, 16, 17, 31, 32, 33, 513 and reuse at 1 passed, including timestamps. |

The fence correction removed the validation error but did not recover the missing draw. The diagnostic clear is not a remedy. The cause of the lost point is still unknown. These tests did not run Eden or link its black scene to the missing point. QEMU and both mock listeners stopped. Other GPU activity excludes timing comparisons. The renderer artifact is not a packaged runtime.

## Mac station preflight, 2026-12-18

The M4 package and both library hashes matched [the verified build](#mac-package-and-stream-2026-12-18). Both Eden fixtures passed preflight. The host had 12.7 GiB of free disk and 8.9 GiB of swap in use. The previous trial occupied 1.9 GiB, leaving only 0.8 GiB above the launcher's 10 GiB minimum if the new trial used the same space. The agent stopped before boot to avoid additional pressure on the shared Mac. No new picture, save or performance result was obtained.

## Mac package and stream, 2026-12-18

The [Mac builder](../hosts/macos/build.sh) at `ebfee51` produced a clean Apple silicon package from OmacVM `e19d865` and KosmicKrisp `544c046`. The build includes the [#39 recipe](#clean-mac-package-gate-2026-12-17), the [heap and content changes](#mac-external-images-2026-12-18) and a separate sampler correction. Venus now bounds enabled anisotropy to the advertised range before the driver creates a Metal descriptor. Nine checks cover the boundaries, invalid inputs and disabled filtering. The original `sampler-aniso17` case still requires a working sampler.

KosmicKrisp and MoltenVK each passed all 129 image cases with and without Metal validation. The clean build passed the KosmicKrisp command suite with 507 passes and four upstream skips. The threaded decode and encode regressions passed. Three encode checks reported zero early fences.

On the M4, a fresh g9 guest used the packaged renderer and KosmicKrisp. Both loaded libraries matched the package hashes. The guest selected Zink and ran Wayland `vkcube` through Venus. Punktfunk reported direct Wayland DMA-BUF capture and delivered a first frame. The host opened the hardware-required VideoToolbox encoder. All 15 decoded HEVC samples at 2400×1504 were distinct. The VM shut down cleanly.

The filtered logs showed encoder retrieval mode changes but no CPU-copy warning or explicit fallback count. The stream verifies the package, not game correctness, uninterrupted GPU transfers or matched performance. The Windows renderer is a separate fork. Its sampler behavior remains unverified.

## Mac external images, 2026-12-18

With Metal validation enabled, the retained M4 driver `f354431a` reported plain linear features `0xd403` but LINEAR modifier features `0xdd83`. Two Vulkan devices shared a Metal heap. The importer read all 4,096 pixels correctly for ordinary and mutable input-only cases. Both padded combined attachment cases matched all 3,904 pixels. Predicted and actual requirements agreed at 16,384 bytes with alignment 16 and type mask 1.

Venus requested `MTLTEXTURE` for image queries and creation but `MTLHEAP` for allocation and export. The driver reported the handles as incompatible. Direct dedicated texture export failed with `VK_ERROR_INVALID_EXTERNAL_HANDLE` for modifier and optimal images, even without input attachments. Heap exports passed. These direct controls did not test Venus transfers. Keep the [package gate](#clean-mac-package-gate-2026-12-17) in force.

The [follow-up at `0af0dc14`](https://github.com/nyc-design/Gamer-Arcade/commit/0af0dc1491d51093c6c038ff4cc7f2ec77192e97) made Venus use `MTLHEAP` consistently. Both drivers retained the guest DMA-BUF masks and rejected a two-layer LINEAR modifier image. The signed renderer loaded in a fresh M4 g9 guest. Zink passed cross-context pixel readback and the VM shut down. MoltenVK passed 128 unchanged image cases. KosmicKrisp still disagreed on the same four refusals, including two queries without external memory. No package was produced.

The M4 direct-driver control also tested a 61×64 padded image with Metal validation enabled. Two logical devices shared the same heap. All 3,904 pixels matched in both ordinary and mutable cases. The mutable case used an sRGB view and returned 55 for a channel stored as 128. Deliberately clearing the imported image produced 3,904 mismatches and a nonzero exit. This proves the comparison detects content loss in the direct control, not that Venus preserves those pixels.

The [content controls at `3341ea0`](https://github.com/nyc-design/Gamer-Arcade/commit/3341ea0e8daa6cf5698669d69b842c7f4dac96e2) tested both the original and heap-corrected renderer with the same KosmicKrisp build. Both passed 128 normal cases on each of KosmicKrisp and MoltenVK and preserved seven targeted legacy refusals. In each of the four disputed cases, two independent Venus contexts used the hardware device and shared the padded image. All 3,904 pixels matched, including the mutable sRGB interpretation where applicable. Both contexts refused an invalid two-layer image. Deliberately corrupting the importer failed all four cases on each revision with 3,904 mismatches per case.

Both revisions preserved the tested content. The heap correction aligns handle contracts, not a demonstrated visual or speed improvement. The production change adds no staging, conversion, synchronization or readback operations. The content test does read pixels back. No matched timing comparison has run.

Metal validation separately exposed a crash in `sampler-aniso17` on both renderers and on the unmodified upstream test. The device advertised a maximum anisotropy of 16. A request for 17 reached Metal as 32. This is not one of the four disputed modifier cases.

## Windows game capture, 2026-12-18

Two fresh g10 sessions used `57ff2d7`, renderer `52fe127` and the same Eden Vulkan restore. The first recording showed 34 changes in 95 samples. The private harness reused the capture script variable for its boot check, so the first run has no guest capture report.

With the scripts separated, the unchanged [matrix action](../testing/matrix/stream_path.py) at `0f72655` read the guest journal after disconnect. It reported direct Wayland DMA-BUF capture, one native VA-API session, no reported CPU route and no PipeWire fallback counter. The counter does not cover direct capture. The guest used the system Venus library. QEMU loaded the verified renderer DLL and used `WGL_NV_DX_interop2` with matching GL and D3D11 adapter IDs. Media Foundation encoded 2400×1504 HEVC with video engine activity and no GPU input errors.

The client recording showed 40 changes in 89 samples. The motion check compares every 73rd decoded picture. A change requires more than one percent of the central region to change after rounding, across at least six tiles. The restored save matched the file after shutdown in both sessions. No new save was made. Neither VM nor either mock listener remained. Other GPU activity and the lack of a matched native run exclude performance claims. The capture and encoder results do not rule out CPU copies between those stages.

The 33 matrix tests passed, including retention of early fallback reports and exclusion of private journal text. See the [capture protocol](test-matrix.md#capture-and-encoder-evidence).

## Windows decoded Vulkan draw, 2026-12-18

Two Windows boots of `57ff2d7` with renderer `52fe127` reproduced the [missing first draw](#windows-draw-under-vulkan-tracing-2026-12-18). The failing draw returned zero samples and left all 25 pixels blue. The diagnostic control returned one sample and changed one pixel to white. Host Vulkan received the target, pipeline, viewport, scissor, write mask and draw. Both queue submissions succeeded. The vertex and fragment shaders matched after excluding only `OpName` debug strings.

Host validation on the second boot reported `VUID-01446` in both cases. The renderer requested a `SYNC_FD` export fence for queue completion when the device reported `OPAQUE_WIN32`. Compare a valid internal fence against the original no-clear draw and query sequence. The shared error does not establish the cause of either the missing point or the black OpenGL scene. Both VMs shut down. Background GPU activity excludes timing conclusions.

[PR #57](https://github.com/nyc-design/Gamer-Arcade/pull/57) at `378167a` keeps native descriptor exports but no longer requests them for translated Windows queue completion fences. Its regression failed on the previous allocator and passed all four combinations on the candidate. The lock validated 57 patches. The local sanitizer could not start on either revision. The [CI worker and renderer](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50226742505) passed. The original transfer failed. [The subsequent hardware comparison](#windows-queue-fence-validation-2026-12-18) used the same artifact.

## Windows virtual CPU sampling, 2026-12-18

The `57ff2d7` guest used renderer `52fe127`, 4,096 MiB and the configured Dolphin replay. Both trials verified the DLL hash and the loaded path. Each had one mapped Vulkan client on a 640×480 output. The second trial changed only the virtual CPU ceiling from eight to four in a private boot procedure. The guest confirmed the processor count. Neither run changed a production default.

The observer sampled Linux thread scheduling counters every 250 ms. The table covers 54.75 seconds starting 30 seconds after observing the CPU thread. Queued time counts time runnable but waiting for CPU inside the guest. The CPU and video threads can run concurrently.

| Virtual CPUs | CPU thread running | CPU thread queued | Video thread running | Video thread queued |
|---|---:|---:|---:|---:|
| 8 | 52.751 s | 0.892 s | 15.459 s | 1.559 s |
| 4 | 52.919 s | 0.636 s | 14.484 s | 3.522 s |

The host sampled QEMU thread states at a median interval of 31 ms. During the eight-CPU window, 1,733 samples fell between two runnable observations of the guest CPU thread on the same virtual processor. The corresponding WHPX thread appeared running in 1,696, waiting in 36 and on standby in one. None showed ready. The four-CPU run had 1,277 running observations out of 1,607. The guest CPU thread moved across all four processors, so equal endpoints do not establish continuous placement. These snapshots cannot measure short waits, hypervisor exits or useful guest work. Windows exposed the counter category for virtual processors but returned no guest runtime instance during the replay.

No other GPU process appeared in the overlapping samples. Both complete logs contained desktop or system GPU activity outside that overlap, so neither trial qualifies for performance scoring. The game reported 188.18 and 198.35 frames per second respectively, but the 95th percentile frame interval went from 6.796 to 6.858 ms. These were single, unmatched local runs without synchronized native or stream endpoints. Do not infer a speedup. Four processors increased the video thread’s queued time. The evidence does not support changing the launcher or attributing the deficit to sustained host scheduler starvation.

## Windows rendering and delivery checkpoint, 2026-12-18

The Windows comparison reused the recorded `g8` Vulkan replay and scheduler traces. Both replay configurations select JIT64, dual-core emulation, DSP HLE, branch following and FMA. This checks the saved configuration, not the generated machine code. The guest CPU thread consumed 16.060 CPU seconds over 16.34 seconds. The video thread waited in 251 of 350 samples. The busiest native thread used 84.297 CPU seconds over 84.660 seconds.

In render-log intervals 5,001–15,000 the guest averaged 4.884 ms per frame at 1× and 4.930 ms at 3×. Median QEMU 3D activity increased from 27.4% to 63.9%. That pattern warrants checking CPU execution and scheduling before GPU tuning. The intervals are not synchronized by scene. Desktop composition contaminated the native samples. The streamed probe included startup and did not cover the same interval as the application log. None of these numbers establishes a speed gain or a delivery ratio.

## Windows 32-bit graphics, 2026-12-18

Two boots used the existing amd64 `4210cf6` disk and the pinned `gamer-runtime-windows-fec7df5` without an override. The loaded renderer hash matched on both boots. Both ELF32 applications opened the render node and loaded the image's 32-bit graphics libraries. Only application windows were sampled.

`glxgears32` used accelerated virgl on the Radeon. Two 640×480 samples showed red, green and blue gears at different positions. `vkgears32` loaded the Venus driver on the Radeon. The process was alive and its window was mapped, but both 34,240-pixel samples matched an all-black reference. Window readback alone does not distinguish rendering, presentation and capture failures. Check direct 32-bit Vulkan readback and a matched 64-bit presentation control on the same disk. Do not rebuild for these checks.

GPU prechecks were clear. The Vulkan run included intermittent system copies. Neither run measured performance. Both VMs shut down and no QEMU process or mock listener remained.

### Matched Windows Vulkan output

Two more boots used the same `4210cf6` disk, pinned runtime and `6c7dec5` matrix runner. The loaded renderer path and hash matched. On the first boot both `vkgears32` and `vkgears64` selected the integrated Radeon through Venus. Each process opened the render node and loaded the image's matching Vulkan libraries. Each XCB window was the only mapped application on a dedicated 640×480 guest output. Capturing that output with `grim` showed blue above, red below and green on the right for both. Between captures 19,667 pixels changed by more than 40 in at least one channel for ELF32 and 29,454 for ELF64. The earlier black X11 samples do not demonstrate missing presentation. No rendering workaround was applied.

The [offscreen check](../testing/image/vulkan_pixels.c) initially returned `VK_INCOMPLETE` for both architectures. The probe assumes one device. On the second boot that assumption still failed even with only the virtio driver enabled. A diagnostic variant queried the device count first, listed every device and used the default first device. Each architecture reported the integrated Radeon followed by two Direct3D 12 devices, including the software Basic Render Driver. Both ran on the Radeon and matched all 1,024 expected RGBA pixels. The offscreen test verifies attachment clear and readback. The moving gears independently verify shader drawing and presentation.

Both VMs shut down with no QEMU or mock listeners remaining. The GPU was clear before both runs but background activity during the runs rules out performance comparisons. This verifies the amd64 graphics component of [#48](https://github.com/nyc-design/Gamer-Arcade/pull/48), not streaming, Steam, Proton or ARM translation. The integration matches `4210cf6` under `image/` and the Mesa patch directory. The 12 image tests and 32 matrix tests passed.

## Integrated host checks, 2026-12-18

[Run 50219134829](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50219134829) passed the worker and Windows renderer build on #54. Publication was skipped.

The Windows recipe, attributes and workflow match the tested source at `52fe127` from [run 50084505156](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50084505156). Both renderer and worker jobs passed. See [resource imports](#windows-resource-imports-2026-12-17) and [stream controls](#plain-g8-streams-2026-12-17). The full distributable was not tested or published. The integrated source lock validated 56 patches. All 12 image and 32 matrix tests passed. The Linux `--prepare` check validated 17,078 bytes of startup metadata without requesting a VM. No Linux hardware result is implied.

## Shared graphics controls, 2026-12-18

The same `texel_views.py` appeared in #41, #42 and #51. The shared suite keeps one copy, the original no-clear `query_results.py` from #51 and `vulkan_pixels.c` from #42. Seven image unit tests passed. Local software rendering verified both OpenGL controls, including all eight query counts, and the Vulkan clear and readback with warnings treated as errors. These results validate the controls, not the hardware. The Windows no-clear failure remains open.

## Verification record, 2026-12-18

The [freeze review](https://github.com/nyc-design/Gamer-Arcade/blob/7d341ac/docs/gaps.md) is the baseline. Through #52 (`aaaa5e8`), eight PRs merged: #38, #40, #44–47, #49 and #52. The following results include private candidates, not just `main`. Check the current PR before acting. Reuse the listed results when the [relevant inputs match](test-matrix.md#reuse-verification).

- **Gameplay and saves:** After the initial input checks, streamed Pokémon Blue sessions on Mac and Windows saved in game and resumed from a copy of the uploaded save in a fresh session without an emulator state. Eden nightly `3726c5790d` on Vulkan also reached the station, moved and resumed from an in-game save on both hosts. These tests used private profiles and mock orchestration. They do not demonstrate automatic production restores.
- **Performance:** The [initial Windows comparison](#windows-local-vulkan-control-2026-12-17) did not align scenes. Later Dolphin replay controls at 1× and 3× had other GPU users. Neither comparison establishes a performance gain. No host has verified both 95% thresholds and responsiveness.

| Change | Evidence already collected | What remains |
|---|---|---|
| #52, WebDAV memory | The [matched memory comparison and upload recovery checks](#webdav-read-buffers-2026-12-18) passed. The mount and `21-storage3` runner merged together. | Large-game reads over a real remote connection remain unmeasured. |
| #48, 32-bit graphics (`4210cf6`) | Both g9 packages, images and disks built. The M4 passed cross-context pixel readback. Windows resolved the 32-bit demo dependencies. | Verify actual 32-bit OpenGL and Vulkan output in the Windows guest. Do not repeat the builds for a loader check. |
| #41 and #51, Zink (`a694b25`, `3fb9f31`) | The combined candidate includes the same maintenance5 patch and texel test. The texel test passed on both hosts. The M4 passed the query probe. On Windows a point was missing even without a query. | Resolve the Windows draw failure without adding a clear. Reconcile the shared patches before merging overlapping branches. |
| #50, Mesa provider (`1a97a80`) | With the combined `57ff2d7` image, both hosts loaded system Mesa for Eden OpenGL but showed dialogue over black. Windows guest captures showed the missing scene before encoding. | Establish a working OpenGL comparison. The Windows point test alone cannot explain the Mac result. |
| #43, Windows imports (`f46a3cc`) | The `52fe127` renderer ran the Windows Vulkan station restore. This tests that renderer, not the complete PR head. | The runtime source matches `52fe127`. Verify the complete packaged runtime. |
| #39, Mac runtime (`76a7538`) | The video and command tests passed. Four image cases disagreed with expected refusals. Neither full build produced a package. | Resolve the image contract discrepancy before another full build. |
| #42, Linux isolation (`10989d4`) | Software controls checked the probes, not hardware isolation. | A hardware session remains unverified. No further paid runs are authorized. |

### Multilib build and graphics checks

[Package run 50154517701](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50154517701) succeeded on both architectures on attempt two at `6e8a0eb`. Only the image README changed before `4210cf6`. All seven local image tests passed. The Windows retry recovered from the earlier Punktfunk DNS failure. The build checked the stable kernel mirror against the same Linux 7.3.9 commit as the original source.

The amd64 image installed matching Mesa and Venus versions for both word sizes. The 32-bit loader resolved `glxinfo32`, `glxgears32` and `vkgears32` in an offline container. The demos used the image's GL and Vulkan libraries. The session tools supplied libdecor and the two xkbcommon libraries. This check did not draw a frame.

The arm64 image omitted the x86 Venus library. A fresh M4 guest using the `6c7dec5` runner and its pinned runtime selected Zink, reported OpenGL 4.6 and enumerated the M4 through Venus. The image's `gamer-opengl-driver --test` read back the expected pixel from a second context. The VM shut down. This was a compatibility check, not a benchmark.

## WebDAV read buffers, 2026-12-18

The M4 loaded the same Eden station save in fresh VMs with the `57ff2d7` disk and `5ee65b7` renderer. The 6,656 MiB runs compared two read buffer settings over the same sampling interval. The 3,584 MiB retry also extended the observation period beyond the earlier failure. Full disk caching stayed on. The table reports the largest observed anonymous resident memory for rclone, not the size of the disk cache.

| Guest RAM | Default read buffer | `--buffer-size 0` |
|---|---|---|
| 6,656 MiB | 1,958,820 KiB | 60,780 KiB |
| 3,584 MiB | The kernel killed rclone at 703,188 KiB. | 60,716 KiB |

Each completed load provided 98 samples at two-second intervals. With 6,656 MiB, the lowest available guest memory rose from 492,872 to 1,179,632 KiB. With 3,584 MiB and no read buffer, rclone stayed present through the last sample. All three completed loads reached dialogue over a black scene, preserved the restored save digest and shut down. These checks do not establish gameplay or remote read performance.

The Windows 5800H booted the amd64 `57ff2d7` disk and ran the generated mount from `8173c23`. Two open handles sought to different offsets in a 384,256-byte fixture. Both ranges and a full reread matched. The guest uploaded a copy, flushed and unmounted. The SHA-256 digest matched on the server and through a new mount. The VM shut down cleanly. A second Windows VM used a local mock with a 100 ms delay on WebDAV reads. The mock rejected the first two uploads with HTTP 500 and accepted the third with HTTP 201. Both digest checks passed again. This does not measure performance on a remote server.

Six storage and 32 matrix unit tests passed locally. The generated mount test failed before the change and passed afterward. The frozen `21-storage2` runner passed Windows preflight at `6d8b33e`. Its digest check rejected the new mount as intended. The [new runner](test-matrix.md) pins a separate procedure digest and result prefix. At `ffaf176`, `21-storage3` passed Eden preflight on the M4 and Windows. Windows also passed `steam-libs` preflight. At `6c7dec5`, both hosts verified the native and guest Dolphin builds for Vulkan and OpenGL. Each lane reported two ready cases and none blocked. These preflights did not launch an application or measure performance.

## Shared Mesa provider, 2026-12-17

The #50 candidate builds a private library and data directory from the files owned by `mesa` and `vulkan-virtio`. The launch procedure offers that directory to sharun only when the VM selected Zink. The six local storage tests and seven image tests passed. The generated launch test covers native and virgl selections, missing or unreadable selections, a missing provider and an explicit application setting. These tests do not load graphics libraries.

The M4 and Windows 5800H each booted a fresh `a943c8f` VM with the provider step and generated launch procedure from `57ff2d7`. The launcher text matched on both hosts after line-ending normalization. These tests used the existing Mesa packages, not `g10`. Both guests passed the Zink texel-view check. Both streamed `glxgears` and `vkcube` with the system drivers. Each control produced three distinct frame samples.

For both requested graphics APIs on each host, Azahar kept its own EGL and GLX loaders but mapped the system EGL Mesa driver, Gallium 26.3.2 and Venus. The three frame samples changed in all four launches. Neither host logged a refused Vulkan command. This checks driver selection and visible changes, not gameplay, the active rendering API or performance. Eden still needs separate OpenGL verification.

## Windows draw under Vulkan tracing, 2026-12-18

The unchanged `query_results.py` still returned zero for 15 passes on the `57ff2d7` guest with renderer `52fe127`. Separate one-point tests used the LunarG API dump layer from the session mount. Both submitted the reset and barrier command buffer before the draw command buffer. Both had a 5×5 render area and scissor, a viewport from (0, 5) with size (5, −5), a precise query around one vertex and one instance, and a color store. The failing pbuffer used `LOAD` with a transition for reading followed by a barrier for writing. The passing pbuffer used `CLEAR` with a transition for writing.

A separate RGBA8 texture test uploaded 25 blue pixels, finished the upload, drew a white point and read back the whole target. The Vulkan trace showed `LOAD`. All 25 pixels stayed blue, even without an occlusion query or with explicit shaders and no vertex buffer input. A fresh texture and an invalidated texture both used `DONT_CARE` and also lost the point. Clearing the target produced one white center pixel and 24 blue pixels. A separate validation run reported `VUID-VkMemoryAllocateInfo-pNext-12539` on both outcomes. The dedicated image requested DMA-BUF export without advertised support. No synchronization hazard was reported. The first attempt to collect these texture controls failed in the guest action and supplied no result.

With explicit shaders, three successive draws with readback all returned zero and left the blue target unchanged. Finishing, switching framebuffers or drawing to another framebuffer first did not help. Clearing a **different** framebuffer first worked with either the default framebuffer or an offscreen renderbuffer. The trace showed `CLEAR` before the target's `LOAD`, even without an intervening submission. After one offscreen clear, three newly allocated blue targets each returned one sample, a white center and 24 blue neighbours. This rules out a query-only failure and a requirement to clear the measured image itself. It does not identify the faulty layer or explain Eden. Keep the no-clear test unchanged.

The failed guest call sequence referenced the same image for upload, view and readback. The one-point draw was present and its command buffer submitted successfully. Across 455 normalized lines the two traces differed only in unused clear values and disabled line-stipple parameters. The guest dump omits shader payloads. Compare the decoded host calls before attributing the failure to the host driver.

## Windows first draw and 32-bit libraries, 2026-12-18

The Windows 5800H booted the amd64 `57ff2d7` disk with renderer `52fe127`. The build used the stable Linux mirror after the kernel server timed out. It checked that the `v7.3.9` commit matched the original checkout before compiling the module. All seven 32-bit library checks passed. The `steam-libs` control linked the 32-bit bootstrap with all three graphics paths present. This does not test a 32-bit draw, Steam startup or Proton.

Four fresh guests passed `texel_views.py` on hardware Zink but failed `query_results.py` at 15 passes with zero samples. Separate diagnostics returned zero even for one pass. Both an EGL surface and a complete RGBA8 framebuffer returned zero without a clear. Clearing the color target once before the first draw produced all eight expected counts on both targets, including 513 and reuse at 1. Changing the viewport, warming up with a point or calling `glFinish` after reading a query did not help. The first pixel read returned black. Later draws returned white and the expected counts. A fifth guest reproduced the failure with each of `ZINK_DEBUG=rploads`, `norp`, `noreorder` and `noopt` tested separately. Keep the original no-clear probe as a failing check. The failure starts below the query pool capacity.

Two fresh 5,120 MiB Windows VMs restored the same 3,093,124-byte save. Vulkan showed the station, movement toward a character and dialogue. OpenGL showed the same prompts and dialogue over black. Screenshots of the guest's virtual output confirm that the scene was missing before encoding. Both sessions preserved the original digest and shut down. Both recorded other GPU users, so neither counts toward performance acceptance.

OpenGL loaded the image Gallium and Venus libraries. The filtered graphics log reported Zink without a shader error. These observations do not connect the missing scene to the synthetic first-draw failure.

## Zink query result storage, 2026-12-17

On the M4, four Eden OpenGL launches ended at the boot animation. Two used the launch procedure from `360ef7e`. The launcher returned zero, but the guest journal recorded an abort inside Venus. In all four host logs the renderer rejected `vkCmdCopyQueryPoolResults` with an eight-byte stride and a destination offset of 128 in a 128-byte buffer. The next pool held 32 queries. This happened with both the bundled driver and image Mesa.

The `g10` candidate grows the result storage without changing host bounds checks. A local sanitizer test of the patched `update_qbo` with simulated buffers checked one, two and four streams, allocation failure, preserved results, growth beyond 512 starts and timestamp reuse. The seven image tests passed. The OpenGL sample-count and texel-view checks passed on local llvmpipe. That verifies the tests, not the new driver.

[Run 50154517701](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50154517701) published both `g9` architectures on its second attempt. [Run 50170570059](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50170570059) published both `g10` architectures from `a536d35`. The local `57ff2d7` image adds the provider from `360ef7e`. The Windows `g9` image installed the multilib packages but failed to resolve the Punktfunk repository host. DNS worked again before the combined build.

Two fresh M4 VMs booted the locally built arm64 `57ff2d7` disk with renderer `5ee65b7`. Both returned the expected counts for 15, 16, 17, 31, 32, 33, 513 and 1 passes on hardware Zink. Both passed the timestamp and texel-view checks. Eden loaded the system drivers and accepted the streamed controller at the title. Neither host log showed the earlier rejected copy.

The 3,584 MiB guest ran out of memory during loading. The kernel killed rclone with 703,188 KiB of anonymous memory. A second boot received 6,656 MiB and used `--buffer-size 0` with full disk caching. The rclone process peaked at 60,780 KiB of anonymous memory across 98 samples. The different guest sizes prevent attributing the change to buffering alone. The stream showed station dialogue and camera prompts over a black scene, as on Windows. Both save digests matched. The post-run log action failed on both attempts, but both VMs shut down. The streaming context imported a Vulkan image through the Metal heap reader. In renderer `5ee65b7`, `vrend_renderer.c:18735` logs the import once. Sampling that texture calls `vrend_resource_heap_refresh` and can upload CPU-visible data with `glTexSubImage2D`. The import log alone does not show the frequency of copies or establish a software encoder.

## Eden on Vulkan, 2026-12-17

The matrix now checks the SHA-256 of the standard GCC AppImages from Eden nightly `3726c5790d`. The original v0.2.1 exports remain separate. Both hosts used the `a943c8f` disks with the `3a1e430` pad rule in fresh guests. No CPU setting or controller mapping was added to the image.

On the M4 with renderer `5ee65b7`, v0.2.1 reached appearance selection with single-core Dynarmic. Single-core native code execution (NCE) stayed on the loading bar. On the nightly the application log confirmed multicore NCE. A test with timed input got stuck selecting hair colours. A second test used guest keyboard events for the confirmation menu and mapped the streamed pad to keys. The unshaded Pokémon Legends Z-A stream showed the train arriving at Lumiose Station. The game wrote a 3,093,124-byte autosave to the guest profile. The copy returned over WebDAV matched its SHA-256.

A new VM and session used a fresh test account and only a copy of the game save. The guest checked the digest before launch. The stream showed the title, a loading tip, then the same character at the station rather than character creation. The character walked past passengers, triggered dialogue and turned towards the wall. The save digest did not change during this run. This verifies a reload, not another save or an automated production restore. Both logs still reported Vulkan feature and format errors. The Mac was shared, so neither trial counts for performance.

A third M4 session restored another copy with no pad-to-key mapping. SDL reported one gamepad. The test profile bound its face buttons directly, using the device identifier from SDL. The streamed pad advanced the title to the station. The probe only alternates two buttons, so this does not verify analog movement or automatic controller setup.

The M4 OpenGL trial ended at the boot animation. The process mapped bundled Mesa 26.3.1. Setting `SHARUN_MESA_PATH` to `/usr` prevented launch. A private directory containing only links to Mesa and Venus files loaded the system 26.3.2 drivers, but the stream still showed the boot animation and the log collector failed. Neither override belongs in the image on this evidence.

On Windows with renderer `52fe127`, v0.2.1 reached appearance selection on Vulkan. The nightly accepted input at the name prompt. A fixed-delay confirmation missed that prompt and no save was collected. The decoder reported a duplicate picture order count. One retry remained in appearance selection and another lost the probe 14 seconds into the sample. Two nightly OpenGL attempts ended in a dialog. The second identified an OpenGL error and loaded `libgallium-26.3.1-arch1.3.so`. The system Zink probe alone does not establish which driver an application uses.

A third Windows OpenGL boot used the same Mesa-only prefix test as on the M4. Eden kept its bundled EGL and GLX loaders. Its process maps showed the system GLX Mesa driver, Gallium 26.3.2 and Venus. The stream reached language selection and accepted text at the name prompt without the OpenGL error. This is not gameplay or evidence that the override is safe for other applications. The 32 local matrix tests passed.

## Windows movie reader retry, 2026-12-17

The [configured Dolphin movie](#local-movie-controls-2026-12-17) ran again with a private reader that collected render and vblank intervals without copying the open native profile. Both Vulkan windows measured 640×480. The local, uncapped 1× test used the `a943c8f` guest disk and `52fe127` renderer, with 30 seconds of warm-up and 60 seconds of sampling. Native reported 281.35 fps (median 3.482 ms, p95 3.998 ms). The guest reported 204.60 fps (4.586 and 6.931 ms). Emulated intervals 10,001–18,000 took 28.637 s and 38.997 s respectively.

Discard this pair for performance comparisons. Desktop composition used the GPU throughout the native sample. The guest observation included WebView2, system copies and a desktop composition peak of 29.4%. A second run reversed the order. The guest reported 199.96 fps (median 4.738 ms, p95 6.764 ms) and native reported 293.14 fps (3.373 and 3.729 ms). The guest had six system-copy samples. Desktop composition ran in 78 native samples and peaked at 8.8%. Discard this pair too. The reader worked, but there are no uncontaminated pairs from which to calculate a ratio or spread.

Two more local pairs used the same configured replay and verified game and movie digests. Both mapped Vulkan windows stayed at 640×480. The 3× request ran native first. The 1× request ran the guest first. Each pair used a fresh guest without streaming.

| Requested internal scale | Native time for emulated intervals 10,001–18,000 | Guest time for the same intervals | Peak QEMU 3D engine use |
|---|---:|---:|---:|
| 1× | 27.407 s | 39.386 s | 29.0% |
| 3× | 29.519 s | 39.366 s | 66.2% |

**Exclude both pairs.** Desktop composition ran throughout the native samples. Each guest had five system-copy samples. The higher scale increased peak guest GPU use without a corresponding increase in elapsed time. Check CPU scheduling and graphics waits before changing render settings. The internal render target size and matching scene contents still need independent confirmation.

In another 1× replay, the guest scheduler recorded 16.06 seconds of execution and 10 ms of runnable wait for Dolphin's CPU thread over 16.34 seconds. The video thread ran for 5.09 seconds and was waiting on a futex in 251 of 350 samples. The busiest native thread used approximately one core over 16.92 seconds. The native observer did not identify the thread by name or align its samples to the guest interval. The complete logs put emulated intervals 10,001–18,000 at 27.974 seconds native and 38.713 seconds in the guest. Both runs had competing GPU activity and are excluded. Check CPU feature exposure and JIT configuration next. Guest scheduling data cannot show how long Windows kept a virtual CPU off the processor.

## Windows in-game save and restore, 2026-12-17

Pokémon Blue on RetroArch with Gambatte completed the [Mac save exercise](#streamed-save-and-restore-2026-12-17) on Windows with a separate new game. Both fresh boots used the `a7c477f` disk, `52fe127` renderer and the image's own broker rule. The unshaded launch requested Vulkan. Streamed input moved the player from the console to the plant and selected Save. The received video showed the game saving. The first session uploaded a 32,768-byte battery save through mock WebDAV.

The next session used a new ID, a fresh profile and a copy of the upload. The guest verified the full SHA-256 of that copy through the mount before launch. The received video showed Continue and the player beside the plant. The original upload retained its digest after play. Only the first 8 KiB of the working copy changed, with 346 differing bytes. No emulator snapshot was used. Both runs had desktop GPU activity and are excluded from performance comparisons.

## Windows native picture comparison, 2026-12-17

Two fresh boots of the [shared library build](#shared-application-libraries-2026-12-17) used the Windows renderer from `52fe127`. Both selected virgl. The Rice plugin showed coloured blocks in the first stream, as it had in the [earlier Zink trial](#windows-battle-control-2026-12-17). The second boot supplied a snapshot just before the versus transition.

The native Windows Mupen64Plus 2.6.0 bundle loaded copies of the same cup and pre-transition snapshots with its HLE RSP plugin. The built-in `--testshots` command captured the application at 640×480 without recording the desktop. Rice showed noise instead of four cup previews. Glide64mk2 drew the four previews correctly. Both plugins showed noise in two panels during the versus transition. These snapshots are diagnostic controls, not in-game saves. Check the transition against an independent reference before classifying the effect. No plugin override was added to the platform.

## Windows battle control, 2026-12-17

The pinned amd64 Mupen64Plus 2.6.0 bundle previously stopped at the loader. In fresh Windows guests with the `a943c8f` disk, `52fe127` renderer and PR #46 rule, a diagnostic supplied the [two missing libraries](#application-library-checks-2026-12-17) from Arch archives in temporary storage. The first setup action failed and was discarded. A second boot reached team selection. A third confirmed that the emulator mapped GLU, minizip, the Rice plugin, GLX, Gallium 26.3.2 and the virtio Vulkan driver. The [later image build](#shared-application-libraries-2026-12-17) includes both dependencies.

The upstream probe sent gamepad input through Punktfunk. In the received Pokémon Stadium video, team selection led to a battle. Health dropped on both sides and one combatant fainted. This is gameplay, but patches of coloured noise appeared on menu and versus screens. See the [native comparison](#windows-native-picture-comparison-2026-12-17). These were compatibility tests, not performance samples. The GPU observer also saw desktop composition and system copies. Separate Windows Dolphin movies navigated the menus but did not reach a battle or a story save.

## Streamed save and restore, 2026-12-17

Pokémon Blue on RetroArch with Gambatte completed an in-game save and a fresh-session reload on the M4. Both boots used the `a943c8f` disk, the `5ee65b7` runtime and the verified [gamepad rule](#virtual-gamepads-2026-12-17) from PR #46. The upstream Punktfunk probe sent controller snapshots. The test changed the broker's button mappings during the stream to move the character, open the menu and select Save. The received video showed movement from the console to the plant and the game's save confirmation. No emulator save state or input movie was used.

The runner flushed the mount, unmounted and shut down. The private WebDAV tree contained a 32,768-byte battery save. The next boot used a different mock session ID, a fresh profile and a separate copy of the uploaded save. The guest verified the full SHA-256 over the mount before launch. The received video showed the same player and position beside the plant instead of the new-game introduction. After the reload, 346 bytes differed in the working copy, all in its first 8 KiB. The original upload retained its digest. This checks restoration with the mock backend, not production storage, every core or performance. The Mac was shared.

## Local movie controls, 2026-12-17

Dolphin 2609b used the same verified disc and recorded controller polls on both hosts. The first movie omitted the configuration block. Native macOS reported 426.77 application fps and the Windows guest reported 203.89 fps, but the opposite lanes stopped at a `GetDirectoryForRegion` assertion before writing a render log. A separate region setting did not resolve the startup warning. These are invalid pairs. No warning was dismissed.

The second movie includes the Vulkan configuration and the appropriate JIT for each architecture. The controller data did not change. Each guest verified the movie digest through the mount and mapped a 640×480 Vulkan window. The private runner used the `a943c8f` image, the geometry settings from PR #45 and a fresh profile. The local 1× uncapped sample excludes 30 seconds of warm-up and measures 60 seconds. The input overlay was requested in the Movie section on both lanes.

On the M4 on battery, the guest reported 399.03 fps (median 2.493 ms, p95 2.637 ms). Native Dolphin reported 433.01 fps (2.299 and 2.375 ms). The single observation is 92.2% of native. OmacVM loaded the renderer from `5ee65b7`. Native Dolphin loaded MoltenVK and opened Vulkan shader caches. The native drawable size was not verified.

On Windows, the guest with `52fe127` reported 207.35 fps (4.522 and 6.882 ms). The native window reported 640×480, JIT64 and Vulkan. The native reader failed while collecting the profile. Reading the retained render log separately gave 286.94 fps (3.443 and 3.820 ms). Keep the native row invalid. The desktop compositor and system copy engine also showed activity in both runs.

Dolphin's emulated video intervals offer a second check independent of the render log. After both lanes warmed up, the M4 took 46.11 seconds natively and 50.12 seconds in the guest for intervals 14,001–34,000. Windows took 27.97 and 38.71 seconds for intervals 10,001–18,000. These are not counts of distinct pictures. All four profiles produced the same initial memory-card file size and digest prefix. The scripted presses ended before the measured intervals. These checks do not show active gameplay, a save with progress or a reload. Neither pair qualifies for acceptance.

## Windows input replay, 2026-12-17

Two private Dolphin 2609b input movies used the same verified game file and fresh profiles. The Windows guest verified the movie digest through the session mount before launch. It used the `a943c8f` disk and the `52fe127` renderer, not a rebuilt image. In the first 2400×1504 HEVC Main capture, the sampled title frames still asked for Start. In the second, repeated Start and A inputs reached the memory-card creation message at received frame 1,440 and then the Story Mode menu. The guest identified a Vulkan window on screen 0. The client's 4,517 frames include startup and do not measure unique pictures. The diagnostic input overlay was requested in the wrong configuration section, so its presence is unverified.

The second capture shows that the game responded to replayed inputs. It does not demonstrate live controller delivery through Punktfunk, a playable battle, a saved game or a reload. A separate native replay and matching scene checkpoints are still required. Neither capture is scored.

## Eden progress and compatibility controls, 2026-12-17

The 5800H loaded the same `52fe127` DLL and `a943c8f` disk as the [earlier runs](#plain-g8-streams-2026-12-17). Fresh boots allocated 5,120 MiB each. The guest reported 4,906 MiB usable. A separate guest observer sampled memory, thread waits and application progress roughly once a second. These are diagnostics under load, not throughput measurements.

**Windows Vulkan reached the language menu.** The client received 3,250 HEVC frames in the 118-second probe. The [motion test](#plain-g8-streams-2026-12-17) found 10 changes in 44 pairs. Frame 3,070 showed the game's language question and choices. The guest's available memory fell below 1 MiB at sample 21. The kernel recorded 156,023 additional major page faults and 8.45 seconds of full memory pressure over the observation. No out-of-memory kill occurred. Pipeline creation continued around application second 99 and stop reported `exited`. The earlier dark captures do not establish a permanent Vulkan hang. A menu does not prove input or play.

**Windows OpenGL stayed dark.** Only 2/36 pairs changed in 2,686 received frames. Available memory again fell below 1 MiB. The guest reported zswap enabled and only one 4 KiB page in zram despite over 3 GiB of occupied swap space. The host observer first saw blob 19 fail about 58 seconds after sampling began. By sample 60 the GPU thread was writing to a pipe. Other threads were exiting. Stop eventually reported `exited`. The host and guest clocks were not calibrated for subsecond ordering. An attempted comparison that preloaded image libraries exited before a window opened and did not verify library selection.

**Windows OpenGL failure path:** A private Vulkan layer observed the guest's allocation, binding and mapping calls. Both boots got 5,632 MiB. Eden made seven successful 2 MiB maps on type 1. It then tried to map the full 2 MiB of a type 0 allocation. Type 0 had only `DEVICE_LOCAL`, not `HOST_VISIBLE`. The allocation requested device addresses, not external handles. The layer counted 34 binding observations including four images. The last resource required 64 KiB at offset 256 KiB. Its memory type mask `0xb` allowed types 0, 1 and 3. The counts include repeated observations, not necessarily distinct objects. The map returned `VK_ERROR_MEMORY_MAP_FAILED`. The renderer rejected blob 19, Zink logged the map failure and the GPU thread faulted in Gallium 26.1.1. In the Cemu OpenGL control all eight logged 2 MiB maps succeeded. Stop reported `exited`. The Eden frame observer timed out, so these are not comparable stream scores.

The guest's map explains why the renderer saw a blob request with no sharing flags. Mesa 26.1.1 `vn_MapMemory2` can create a buffer object at map time. `virtgpu_bo_blob_flags` sets the mappable bit for host-visible types and the shareable bit for external handles. Neither applied here. Changing the renderer to export every device-local allocation would not make the original map valid.

Two further library selection trials reproduced the same fault offset in bundled Gallium 26.1.1. The last one loaded both bundled and system Venus. Neither trial exercised a coherent image graphics stack. The 26.3.2 Zink transfer path has an additional staging condition for non-host-visible memory in `zink_resource.c`. Check that path with a reproducer before attributing the failure to a particular release.

**Windows stop:** The same Gallium fault with the default guest settings left the kernel reporting a core dump in progress for at least 85 seconds. Stop missed the deadline but eventually completed. With [PR #44](https://github.com/nyc-design/Gamer-Arcade/pull/44) applied inside a fresh guest, the journal retained the crash without processing a core. The application exited before the probe summary. The traced Eden and Cemu boots verified the committed policy digest and both effective settings in `/etc`. The arm64 image container also read both settings from the same file. A separate Windows container command had stripped the letter `r` from the input and was invalid. No crash was hidden or counted as a pass.

**Mac Eden:** Two fresh runs of the same arm64 build and game confirmed the Null renderer in both the window and the log. The first 63 logged kernel call names agreed. At entry 64 Dynarmic logged `CreateThread` and native execution logged `MapPhysicalMemory`. Thread scheduling can change that order. Dynarmic reported assertions in `a64_interface.cpp` and `reg_alloc.cpp` at 5.65 seconds. Native execution reported the emulated `0xE401` break at 5.55 seconds. Both failures occurred without rendering the game.

**Mac Cemu:** A private copy of `5ee65b7` logged the rejected Vulkan request from the ARM nightly. The mutable 2D image was 480×288×1, one layer, one sample, format 122 (`B10G11R11_UFLOAT_PACK32`), optimal tiling and usage `0x80017`. A full chain from 480 down to 1 has nine levels. The request specified ten. Creation failed before an image view could exist. The application logged signal 6. A native M4 KosmicKrisp control with Metal validation enabled reported a format limit of 15. The same extent, flags and usage worked with nine levels, both as a full view and as a view of level eight alone. The native control did not submit the invalid ten-level request. Do not truncate the guest image.

**Mac mGBA:** A diagnostic interposer with the coherent system GL libraries recorded a successful Qt XCB window surface with visual `0x21`. The official AppImage requested ES 2.0 on EGL config 13. The same thread made a surfaceless ES 3.2 Zink context current on the M4. The fallback dialog appeared without a recorded game context becoming current on a window. This matches the version check in mGBA 0.10.5 `DisplayGL::supportsFormat`. It is distinct from the earlier crash with a forced ES cap. No native Linux comparison or hardware gameplay pass was obtained.

## Windows resource imports, 2026-12-17

The separate `a943c8f` Mesa g8 diagnostic passed the production GBM/EGL boot probe with Zink GL 4.6 over AMD Vulkan 1.3 on the 5800H. VA-API listed HEVC Main and Main10. With the frozen `fec7df5` renderer, Xwayland lost its Venus worker. `glxinfo` and the pixel test hung. The worker logged `import resource missing fd`, then `bad fd count 251 for INIT`. The sender wrote a 24-byte request. The receiver read a four-byte header and a 16-byte body, missing four bytes of alignment before the size. Do not treat this boot as a desktop or application pass.

The original worker failed a full import followed by resource destruction in an isolated C harness. With patch 0019 the same framing check, ownership cases and worker teardown passed under AddressSanitizer and UndefinedBehaviorSanitizer. The workspace's arm64 ThreadSanitizer stopped before the test with `unexpected memory mapping`, including on the original worker. [CI run 50080447431](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50080447431) passed the unchanged ThreadSanitizer check, native Winsock and handle tests and renderer build. The renderer artifact is not a full runtime.

On the Windows 5800H, QEMU loaded the `7fcc8b1` DLL from a private copy of `fec7df5` with the same g8 disk. Xwayland now answered `glxinfo` with Zink GL 4.6 and the texel-view pixel check passed. Eden OpenGL took 35.2 seconds to start, beyond the 35-second probe allowance. Its process loaded bundled Mesa 26.1.1, not the image's 26.3.2. Three early frames were mostly black. Neither changing hashes nor an active video engine proves gameplay.

During the Cemu OpenGL launch, QEMU exited in `vulkan-1.dll` after the loader reported that the driver lacked `GetPhysicalDeviceCalibrateableTimeDomainsKHR`. Native `vulkaninfo` listed `VK_EXT_calibrated_timestamps` but not the KHR extension. The worker had used a non-null instance lookup to choose KHR. Patch 0020 selects the command from each physical device's advertised extensions. The mock lookup test passed locally. [CI run 50084505156](https://github.com/nyc-design/Gamer-Arcade/actions/runs/50084505156) passed the renderer build, alias lookup, handle, Winsock and sanitizer checks at `52fe127`.

## Plain g8 streams, 2026-12-17

The Windows 5800H loaded the verified `52fe127` DLL in a separate copy of `fec7df5`. The same GLX and pixel checks passed. The KHR loader failure did not recur. The renderer reported hardware Media Foundation with GPU input through WGL/D3D11. QEMU used the video engine during streaming. The M4 used the separate `5ee65b7` renderer with VideoToolbox. Both used the `a943c8f` g8 disk for their architecture. These are private diagnostics, not replacements for the frozen results.

The client saved HEVC Main at 2400×1504, requested at 60 Hz. We decoded every 73rd picture to 160×100 and compared the central 128×72 region. A pixel changed if any channel differed by more than 15. The motion column counts adjacent pairs where more than 1% of pixels changed after rounding to whole percentages. At least six of 48 tiles also had to contain eight or more changed pixels. This filters small overlays. It does not identify gameplay or measure unique frames per second.

| Host and plain workload | Received frames including startup | Motion pairs | What the run established |
|---|---:|---:|---|
| Windows Cemu OpenGL | 2,819 in 76 s | 29/38 | The earlier blank capture was not reproduced. The window identified Pokkén Tournament and OpenGL. Cemu loaded bundled Mesa 25.3.4. |
| Windows Cemu Vulkan | 3,763 in 76 s | 47/51 | The window identified Pokkén Tournament and Vulkan. The decoded stream showed the title prompt. |
| Windows DuckStation OpenGL request | 4,355 in 76 s | 33/59 | The Digimon World window opened. The stream showed PlayStation startup and subsequent motion. The process loaded system Gallium and Venus. |
| Windows DuckStation Vulkan request | 4,338 in 76 s | 33/59 | The stream showed the same startup and subsequent motion, not a persistently black picture. The process loaded Venus without Gallium. |
| Mac Cemu OpenGL | 3,814 in 69 s | 46/52 | The window identified Pokkén Tournament and OpenGL. The decoded title prompt appeared repeatedly over a moving picture. |

No run established interactive play, real saves, steady-state latency or a native performance ratio. The two DuckStation library lists support the requested APIs but do not trace presentation. Windows recorded other system copy activity during setup. Do not use these runs for performance scoring.

**Windows Eden:** The earlier OpenGL setup dialog did not recur. The first stream was mostly black and stop timed out. The runner correctly skipped the next case in that session. An isolated Vulkan retry reported the Radeon Venus device at 44.9 seconds but missed the window deadline. Separate diagnostic boots then allowed up to 90 seconds for each window. Both showed the expected game title but ended with only about 1% of the sampled center above 30/255 on any channel. Only 2/33 OpenGL pairs and 2/21 Vulkan pairs met the motion threshold. Neither showed sustained play. Vulkan stop failed. OpenGL timed out again. Both VMs shut down and neither left a running QEMU process.

Both Windows Eden OpenGL runs logged a failed export for blob 19, a 2 MiB device-local allocation with no valid descriptor type. The isolated Vulkan run had no such error. The OpenGL observer saw the error before teardown, but not precisely enough to order it against the first black picture. A GPU counter read also timed out. Trace allocation and binding before changing export policy. Zero blob flags alone do not establish that a handle is unnecessary.

**Mac Cemu:** The isolated `2a7f632d2` nightly contained the AArch64 recompiler. The original 2.6 package and matrix were not changed. Vulkan still failed: the renderer refused ten mip levels for 480 texels and the application logged a texture creation failure and signal 6 despite launcher exit zero. Keep validation enabled.

**Mac Eden:** The Vulkan stream stayed at the Nintendo logo after the emulated program broke with `0xE401`. OpenGL initialized Zink 4.6 from bundled Mesa 26.1.1, logged an unaligned physical address and exited during sampling. A separate Null renderer control in the same 4 KiB-page guest reported `Unmapped InvalidateNCE` at zero and exited before the probe finished. That control is not a Vulkan sample. Graphics alone cannot explain all three failures.

**Mac mGBA:** In one current EGL context, the bundled GLES frontend returned an empty version while the system frontend and EGL lookup reported ES 3.2. Using a coherent system GLVND set in the test profile still produced a software fallback dialog. A diagnostic ES 2.0 cap crashed in the bundled Qt code immediately after `XGetVisualInfo`. Neither change belongs in the image. The official AppImage remains the acceptance case.

A later Windows Vulkan run waited for the name dialog before sending input. The stream showed the station, movement and dialogue. The game wrote a 3,093,124-byte save. A fresh VM and profile restored the save over WebDAV using the launch procedure and Mesa provider from `360ef7e` on `a943c8f`. The stream showed the character back at the station. The save digest matched before and after the reload. Neither run was a matched performance test.

With the same save on Windows OpenGL, the shorter probe showed a loading tip. The 322-second probe reached station dialogue and camera prompts, but the 3D scene was black. The save digest was unchanged. The host `vkr.log` contained no refused commands or fatal errors. This is not a successful gameplay result.

## Shared application libraries, 2026-12-17

Neither `a943c8f` image listed `glu` or `minizip` as installed. Loading `libGLU.so.1` as `gamer` failed on arm64. The [amd64 loader check](#application-library-checks-2026-12-17) had already found both missing libraries. The shared build now installs the distribution packages and loads both versioned libraries as `gamer` before it can succeed. The seven local image tests passed.

Both local builds of `a7c477f` passed the load check with `glu 9.0.3-3` and `minizip 1:1.4-1`. The M4 also loaded both in an arm64 container without network access. No arm64 game was tested in that container. On Windows the exported amd64 disk booted with the `52fe127` renderer. The running Mupen64Plus 2.6.0 process mapped both libraries from `/usr/lib` without a library path override. The disk used Mesa g7 and selected virgl, not Zink.

The unshaded Rice OpenGL stream showed team selection, a battle and a critical hit. The cup menu and versus screen had coloured blocks. The native Windows 2.6.0 bundle loaded a copy of a guest emulator snapshot. Its Rice plugin reproduced the cup menu corruption in its own 640×480 screenshots. That symptom does not require guest streaming. A snapshot can carry emulated memory across runs, so this does not isolate the cause or prove an in-game save. Desktop GPU activity and diagnostic snapshots exclude performance scoring.

## Virtual gamepads, 2026-12-17

With one Punktfunk client, RetroArch sometimes opened the source as pad 0 before the broker claimed it. The broker's output then became pad 1. A five-second observer recorded A and B on the output, but the game remained at the title. A separate boot showed that the game user could still read the source's legacy joystick node. Changing permissions in the broker alone was too late.

Both guests used the `a943c8f` disks. The tests loaded the [udev rule](../image/rootfs/etc/udev/rules.d/71-gamer-pad-broker.rules) from `3a1e430` into fresh guests before connecting, not onto the hosts. The M4 failed both early access checks without the rule. With the rule it passed 17/17. The Windows guest with renderer `52fe127` passed 20/20 with a connected client, including button remapping, hotkeys and acceptance of a rumble effect. The tests covered an unrelated virtual input device and reconnection. They did not measure performance.

On two M4 boots with the rule, the game user could not read either source node but could read both broker nodes. RetroArch saw only the broker's pad as player one. The upstream probe sent alternating A and B presses over Punktfunk. The private RetroArch profile bound those buttons to A and Start. In the received video, Pokémon Blue advanced through naming, entered the bedroom and responded to the console interaction. The game did not respond to the subsequent test keyboard as intended. A file reached WebDAV but the game did not confirm a save. These are input checks on a shared Mac, not timing samples.

## Window geometry, 2026-12-17

On Windows, the local Dolphin render log advanced even with no active monitor or mapped window. That trial also failed to return the large raw render log. A separate 640×480 headless output at scale 1 exposed a 598×438 tiled Vulkan window at both 1× and 3× internal resolution. Removing Hyprland's border and gaps gave the window the full 640×480 in both cases. This does not measure fullscreen streaming speed.

The Mac guest exposed another problem when the second output disconnected. Both windows reported screen 0, but a former half-screen window started at x=1440 on a 960-wide logical screen. Changing the gaps alone passed only 14 of 15 checks. Returning floating windows to tiling when bringing back an unseen window let Hyprland place both pictures within the remaining output. The test waits for the watcher to subscribe and orders monitors by the same numeric ID as `gamer-screens` because IDs can be reused.

Both guests passed all 15 checks in `testing/screens/run.sh` with `3bc9d24` on their `a943c8f` disks. The Mac loaded renderer `5ee65b7` and Windows loaded `52fe127`. The test used two temporary headless outputs and two Wayland `vkcube` windows. It covered fullscreen, half-screen, disconnect, reconnect and stop. It did not use two physical clients, play a game or measure Mac performance.

## Windows local Vulkan control, 2026-12-17

The 5800H used Dolphin 2609b, the same game file, fresh profiles, no input, uncapped speed and no stream. The native client area and mapped guest window both measured 640×480. Both identified Vulkan. Each row used one 60-second application sample after 30 seconds of warm-up. Both guest boots allocated 5,120 MiB. The second pair reversed the launch order.

| Requested internal scale | Native fps | Guest fps | Native p95 frame time | Guest p95 frame time |
|---|---:|---:|---:|---:|
| 1× | 226.30 | 165.08 | 7.177 ms | 10.624 ms |
| 3× | 161.96 | 128.44 | 8.208 ms | 11.998 ms |

**Unmatched.** The 300-interval groups showed scene transitions at different row numbers, especially at 3×. A row number is not a replay position. The GPU observer also saw Windows desktop composition during native runs and intermittent system copies in the guest runs. WebView activity appeared during the first guest startup. Do not score these observations or attribute the difference to one bottleneck. Verify the internal render targets and repeat with a fixed replay and synchronized capture before scoring.

## Windows Zink control, 2026-12-17

The Radeon 5800H exposed Vulkan 1.3.260 with maintenance4 but not maintenance5, both natively and through Venus. The `35ca60b` guest selected virgl 4.3. Restricting Vulkan to the virtio manifest removed native driver warnings but did not fix Zink's `gbm_bo_create` failure.

In a disposable guest, signed Arch Mesa 26.1.8 and LLVM 22.1.8 libraries with the same 26.3.2 Venus driver produced Zink OpenGL 4.6. GLX worked first. Mixing the older EGL with the image's `dri_gbm.so` crashed `eglInitialize`. Using the matching GBM backend too passed the production two-context pixel check (`gamer-opengl-driver --test`). The guest shut down. This control does not establish desktop, video, game or performance results. Do not ship the library overrides or downgrade Mesa.

For `26.3.2-g8`, all eight patches applied to the upstream 26.3.2 sources without fuzz or offsets. A local C test of the allocation helper checked that the two handles share a memory type and meet both size and alignment requirements. The helper rejected disjoint memory types, mandatory dedicated allocation on either handle and a missing requirements query. All six image selection tests passed. These checks do not execute the patched driver.

## Native Linux image preflight, 2026-12-17

At `35ca60b` both local Docker Desktop builds passed with the same image definition and Gamer Mesa `26.3.2-g7`. The Mac arm64 build needed a retry after a mirror timeout. On Windows amd64 two mirror failures were followed by an interrupted build. On resume, the final kernel check caught a cached 7.3.8 module beside a new 7.3.9 kernel. Rebuilding `build-virtio-gpu` with `--no-cache-filter build-virtio-gpu` restored a match. No pins or checks changed.

Both images had nonempty Vulkan manifests and libraries for virtio, Radeon, Intel and Nouveau. `ldd` found no unresolved dependencies on those libraries. The VA drivers present were `virtio_gpu`, `radeonsi`, `r600`, `nouveau` and `d3d12`. This does not add Intel VA-API or the proprietary NVIDIA stack. The first Mac container check could not create `/run/gamer` as the image user. With a writable temporary `/run/gamer` and no GPU, both images rejected `--native` with `no render node under /dev/dri`, removed a stale selection and cleared the Zink override. The VM probe still selected virgl in this negative control.

All 6 image, 31 matrix and 5 storage unit tests passed in the arm64 workspace. This is an [image prerequisite](../image/README.md#native-linux-graphics-preflight), not a Linux launcher or proof of hardware access. The workspace also refused a private user namespace mapping and lacked `/dev/dri`, `/dev/fuse`, `/dev/uinput` and `/dev/net/tun`. Those are workspace limitations, not results on a Linux arcade. No paid GPU run was repeated.

Both VM disks passed `testing/session/run.py --probe` at 2400×1504 with HEVC requested at 165 Hz for 20 seconds. The M4 used VideoToolbox with the `5ee65b7` test renderer. The Windows 5800H used Media Foundation with `gamer-runtime-windows-fec7df5` after Docker Desktop stopped. The client received 2,404 frames on Mac and 2,185 on Windows with zero mismatches on each. The Windows sample showed QEMU alone using the GPU during streaming. Seven 300-frame encoder batches averaged 9.00–9.64 ms each. Those times cover the encoder, not the whole stream.

On each machine the test application survived an agent restart, the next session found the synthetic save and the VM shut down. Neither test verifies a real game save, a matched native performance score or visual quality.

## Application library checks, 2026-12-17

Disposable containers used the `35ca60b` images, not the frozen guest disks. In arm64, the official mGBA 0.10.5 AppImage resolves its own `libGLESv2.so.2` and the system `libEGL.so.1`. Both bundled and system GLES resolve the same system `libGLdispatch.so.0`. An extracted loader check does not show that the running game has a valid context. No package or launch environment changed.

The pinned amd64 Mupen64Plus 2.6.0 core failed the image loader check on `libminizip.so.1`. Supplying just that library exposed a second missing dependency, `libGLU.so.1`. With `minizip` and `glu` extracted to temporary storage, the loader resolved the whole core. The arm64 package archives contain both library names too. This did not launch a game or add dependencies to the image.

A separate amd64 container downloaded the distribution's `lib32-mesa`, `lib32-vulkan-virtio`, `lib32-vulkan-icd-loader`, `lib32-libglvnd` and dependencies into a fresh cache (56 packages total). The initial check looked for a separate 32-bit manifest. The package supplies only the driver library. The existing virtio manifest names `libvulkan_virtio.so` without an absolute path. The extracted 32-bit loader resolved Vulkan, virtio, GL and Mesa EGL dependencies. These stock packages are not a 32-bit build of Gamer's patched Mesa. No GPU, Steam game or Proton test ran in this container.

## Guest crash recovery, 2026-12-17

Two fresh 5,120 MiB guests on the Windows 5800H used the same diagnostic disk (`a943c8f`), renderer (`52fe127`) and OpenGL workload. Both recorded a failed `vkMapMemory` followed by a segmentation fault at the same offset in bundled Gallium 26.1.1. Neither is a gameplay pass.

With the default systemd policy, the kernel reported `CoreDumping: 1` at 28 checks spanning 85 seconds. The guest accumulated 1,144,191 additional major page faults during the observation. The runner missed its 25-second stop deadline. The command eventually reported `exited`.

With `Storage=none` and `ProcessSizeMax=0` applied in the disposable guest, the journal still reported the crash but confirmed that no core was generated. No sample caught a dump in progress. The observer finished after 51 seconds rather than 156, with 135,394 additional major faults. The application had already exited before the probe finished, so the runner did not need to issue stop. The launcher returned zero despite the crash. These are two observations of different length, not a stop latency benchmark.

The image now installs the [same policy](../image/rootfs/etc/systemd/coredump.conf.d/90-gamer.conf) for all guest processes. All seven image tests passed in the arm64 workspace. The Windows comparison used a runtime drop-in, not a rebuilt disk. A Mac VM crash and native Linux session remain untested with the new policy.

## Mac decode synchronization, 2026-12-17

On the M4, two private copies of the retained OmacVM `e19d865` build used identical compile, archive and link commands. Only the [encode fence patch](research/patches/omacvm-runtime/virgl-gamer-encode-fence-ring.patch) from `7d341ac` differed. The first attempts could not load libepoxy. Both retries used the same runtime libraries and `DYLD_PRINT_LIBRARIES` confirmed each selected renderer.

| Upstream `test-video-decode-async` with `OMACVM_TEST_THREAD_SYNC=1` | Picture copy | Fence signalled | Result |
|---|---|---|---|
| Original ring patch | 10–331 ms | 1 ms | Failed |
| Only that patch removed | 10–337 ms | 337 ms | Passed |

Both pictures measured 57.1 dB. The original patch skipped the decode wait for a context fence even when no encoder job existed. These measurements isolate B2, not the performance cost of removing the ring. On Linux, 11 isolated C assertions exercised an initial routing draft. Two patch hunks in that draft failed to apply on Mac. The revised overlay at `5ee65b7` applied without fuzz and retained GL synchronization on both queues.

The M4 [upstream tests](research/patches/omacvm-runtime/README.md#b2-regression-check) loaded the same signed renderer as the VM (SHA-256 `08c0ab29d93853161bb38c493d4ae1b2fa1446f8d5fdcca7bf12c3f56ec33dc3`). Both async decode modes passed. The threaded fence signalled at 336 ms for a 10–336 ms copy. Polled, threaded and constant-QP encode tests reported zero early fences. Ten more upstream cases passed, covering decode modes, a stalled video service, padding and logical texture size. Both matrix control preflights were ready.

The separate [session test](../testing/session/run.py) passed with image 21 and a private copy of the Mac runtime. The log showed a VideoToolbox HEVC encoder at 2400×1504. The probe received 3,955 frames with zero mismatches over 30 seconds at a requested 165 Hz. The agent restarted, restored a synthetic save and shut down the VM. This is a whole-probe count, not a matched performance score.

A separate [test-only trace](research/patches/test-only/README.md) at `90f2a14` matched all 1,534 queued encodes to later completions by context, fence and sequence. There were no unexpected completions. The 15-second probe received 1,531 frames with zero mismatches. The probe and encoder cover different intervals. Both sessions shut down and released their listeners. The trace is not in the candidate. The full package build, additional machines and cross-host checks remain outstanding. No runtime was promoted.

## Clean Mac package gate, 2026-12-17

The [Mac builder](https://github.com/nyc-design/Gamer-Arcade/blob/76a75387/hosts/macos/build.sh) uses OmacVM `e19d865`, the revised fence patch and KosmicKrisp from `liminavm/mesa` `544c046`. On M4, `--check` passed with LLVM 23.1.7. The first full build at `43623db` passed video but failed the KosmicKrisp image and command suites. The command harness treats any ` refused: ` on stderr as a rejected Venus command. The driver's periodic encoder counters used the same label, even when no command failed.

At `5526dc4` only that counter label changed in the driver. The [patch](https://github.com/nyc-design/Gamer-Arcade/blob/76a75387/hosts/macos/patches/mesa-kosmickrisp-guard-label.patch) passed the manifest check and applied without fuzz. The unmodified command suite passed on KosmicKrisp (507 cases, 4 upstream skips) and with libgmalloc (101 cases, 1 upstream skip). MoltenVK passed image limits and commands. The KosmicKrisp image suite still failed 4 of 128 cases. Both builds exited 1 and produced no package.

`zink-linear`, `zink-query`, `zink-extended-modifier` and `devreq-zink` require refusal on KosmicKrisp. All four succeeded instead. OmacVM's tests protect against Metal aborting on a linear array texture. The pinned driver supports the LINEAR DRM modifier directly and keeps the base texture non-array. Its source still warns about input attachment reads. Ordinary linear tiling and the DRM modifier are distinct cases.

A separate M4 probe used the retained driver (`f354431a104be923039c23b4c69aa72c33d40c0c3e1f4044617c725da0b6af75`) with Metal validation enabled. BGRA8 LINEAR modifier queries, creation, memory binding and 2D views passed for color, input and combined attachment usage, each with and without extended usage plus mutable format. For both combined cases, a second subpass read the first attachment and swapped red and blue. All 4,096 pixels matched in each readback. These were local device allocations, not imports across Venus. They do not establish external-memory safety, conformance on other hardware or permission to change an upstream expectation.

**Review required before changing the gate.** Keep the refusal cases for drivers emulating the modifier. For a driver reporting native support, require the exact query and memory requirements to match creation. Exercise binding, view creation, subpass reads and external sharing through the renderer, including rejection of invalid array layouts. Verify both old and new drivers. No such change is in this builder. Do not promote a runtime while the pinned suite fails.

## Diagnostic closeout, 2026-12-17

The [cross-host review](gaps.md#cross-host-decision-december-17-2026) reconciles the original 520 Mac and Windows observations, the Linux prerequisite checks and the separate retries. The review completed the initial diagnostic round. It did not establish matched native performance.

The final Mac M4 `fast --only dolphin --lane both` check ran at `a55d6ad` with the same tests and procedures as `ad38016` on main. The Mac was on AC power with six consecutive GPU readings of 0% before launch. The run took 292.1 s including teardown. All eight runnable cases recorded 59.86 application fps at normal speed. This is a capped smoke check, not a 95% result.

| Requested API | Native local p95 | Gamer local p95 | Gamer plain stream p95 | Gamer tint stream p95 |
|---|---:|---:|---:|---:|
| Vulkan | 17.638 ms | 17.377 ms | 16.822 ms | 17.077 ms |
| OpenGL | 18.816 ms | 17.423 ms | 16.749 ms | 16.789 ms |

These are Dolphin frame intervals, not network latency. Both tint runs confirmed shader state and measured 76.0% tint candidates above the midpoint and 0% below. The eight observations remained unmatched. All four native streaming cases were blocked. The runner exited 1 and released the VM, probe, session state and listeners. The short run did not retest the earlier 165 Hz failure.

## Focused matrix checks, 2026-12-17

The test harness changed, not the frozen candidate. At `31ef60e` guest preflight found 25 ready and 19 blocked on Mac (1.1 s) and 27 ready and 17 blocked on Windows (4.4 s). Windows lacked permission for the unit test to create symlinks. At `92100f4` the test used hard links for temporary firmware on that host only. The guest still uses symlinks.

Windows at `92100f4` ran these separate `fast` diagnostics. Other GPU processes included Explorer and System, so none of the timings establish performance. The runner returned 1 because the comparisons were incomplete.

| Scope | Host total | Observation |
|---|---:|---|
| RetroArch SameBoy | 139.8 s | The core negotiated XRGB8888 for both requested APIs. |
| RetroArch Gambatte | 136.3 s | The core negotiated RGB565 for both requested APIs with the same game. |
| Dolphin, both lanes | 379.4 s | Both local API requests yielded complete render logs on both lanes. All four guest streams completed and both tint runs confirmed shader state and returned capture paths. Four native stream cases remained blocked. |

At `3940ea6` Windows preflight found 29 ready and 15 blocked (8.7 s). Mac stayed at 25 ready and 19 blocked (1.1 s). The first Windows OpenGL launches ended before a window appeared. Mupen64Plus exited 2 (55.5 s) and DeSmuME exited 1 (62.6 s). A separate 75.0 s diagnostic repeated both exits. DeSmuME rejected the `3d-render` option. Mupen64Plus returned no log tail.

At `a55d6ad` the Windows guest loader reported missing `libminizip.so.1` for the Mupen64Plus core. The audio, input and Rice plugin checks exited 0. This diagnostic shared the boot for `full --only desmume --lane gamer` (142.3 s). With the renderer selected in the GTK profile, the plain DeSmuME stream completed but did not verify gameplay. Both shader launches exited 0 before a window appeared. A separate fresh-boot `--resume` repeated both exits (93.7 s). The Vulkan cases had no validated recipe. The Windows VM, probe and mock listeners stopped.

The Windows Dolphin captures had upper-half tint candidates of 77.7% on Vulkan and 75.2% on OpenGL, with 0% below the midpoint. Neither this placement check nor a complete frame log proves the scene was playable.

The paired Mac core checks at `a55d6ad` started after six GPU readings of 0–1% each. Both requested APIs returned XRGB8888 for SameBoy (89.0 s) and RGB565 for Gambatte (92.0 s). The stream probes completed. The VM, probe and mock listeners stopped. All eight Mac and Windows core observations remained unmatched. Neither game input nor the actual presentation API was verified by these plain runs.

All 31 matrix unit tests passed on Linux. Mac and Windows passed 29 each with two Linux-only tests skipped. The arm64 workspace preflight blocked all 92 rows in under 0.1 s. No further cloud test ran. Neither host had a `.dtm`, `.gci`, `.sav`, `.srm` or `.bsv` fixture in the staged Games tree.

## Headless Linux graphics checks, 2026-12-17

The first T4 test used device nodes alone. The next probe adds only matching NVIDIA graphics libraries and manifests inside the read-only image. In the arm64 workspace the OpenGL test verified the point footprint, alpha, shader writes and both views after buffer replacement. The Vulkan test read back 1,024 correct pixels. Both used software drivers and must not count as GPU passes. The Vulkan executable also cross-compiled for amd64 with a maximum glibc requirement of 2.34. The workspace cannot launch the full namespace because its network namespace setup is denied.

All 11 image and 31 matrix tests passed after correcting a mocked file read. They check package ownership, version and path mismatches, device selection, software-renderer rejection and cleanup after failure. `--prepare` compiled the payload and validated the startup script without launching a VM.

The `a4fa596` T4 request failed before VM creation with `ZONE_RESOURCE_POOL_EXHAUSTED_WITH_DETAILS`. The adapter never ran on hardware. The coordinator checked for the VM and disk after the failed request. An independent inventory at 09:54 UTC found zero instances, disks, addresses, snapshots and forwarding rules. No test resource was left billing. This is not a reconciliation of earlier charges. Both attempt reservations are consumed. Do not repeat the request in another zone under the same authorization.

## Linux graphics prerequisites, 2026-12-17

The [Spot check](test-matrix.md#linux-spot-prerequisites) ran on one amd64 T4 with Ubuntu 24.04, kernel `7.0.0-1021-gcp` and driver `580.196.07`. A Spot `n1-standard-2` started without a quota change. The coordinator took 286.3 s including setup and cleanup. The VM had a two-hour deletion limit. The project had zero VMs and disks after deletion. The original serial log supplied the four private P01 rows through an offline replay of the exporter, not another launch.

| Check | Native Ubuntu | Image 21 amd64 userspace |
|---|---|---|
| Vulkan | `vulkaninfo` exited 0 and identified the Tesla T4. | `vulkaninfo` exited 1 without identifying a device. |
| OpenGL | `eglinfo` listed both the T4 and llvmpipe. | `eglinfo` listed only llvmpipe, a software renderer. |
| VA-API | `vainfo` exited 3. | `vainfo` exited 3. |

Both `eglinfo` calls exited 3. The private matrix marks the two native enumerations `UNMATCHED` and the image checks `BLOCKED` ([B3](gaps.md)). The test mounted the verified root read-only and exposed the GPU devices without adding Ubuntu driver libraries. It did not boot an isolated desktop, start Punktfunk, encode video or run a game. This does not establish a cause or prove that the T4 cannot encode.

The arm64 workspace's `check --lane both` at `4a8000e` blocked all 92 rows in under 0.1 s. The workspace lacks a GPU device, FUSE, user input and a user systemd bus. Separate `cedc4ab` guest preflights on Mac (1.0 s) and Windows (27.2 s) still reported 25/19 and 27/17 ready/blocked respectively. Neither host had the selected Steam title, Proton or a quarantined installer. The Legion Go SSH connection timed out.

## Full diagnostic round, 2026-12-17

Both hosts used `03dd2f7` and `full --lane both` with private agent state. Each first-run export contained all 130 expected cases per lane exactly once. The four runnable native cases are local Dolphin only. A control pass checks a window and stream, not gameplay. An unmatched row may still show a dialog. Keep retries separate from these counts.

| Host | Total time | Controls passed | Unmatched | Invalid | Blocked (native / guest) |
|---|---:|---:|---:|---:|---:|
| Mac M4 | 3,138.7 s | 2 | 66 | 13 | 126 / 53 |
| Windows 5800H | 4,656.8 s | 2 | 68 | 17 | 126 / 47 |

Both runners exited 1 because the matrix was incomplete. Both VMs and their mock listeners stopped. The blocked guest rows cover missing fixtures, unverified backend choices and PC games. Linux remains blocked. See [coverage gaps](gaps.md).

The uncapped local Dolphin samples below are application frame rates, not stream delivery rates. Each is a single run with the requested API. No synchronized replay, independent plain-API verification or matched native stream was available. Do not score these as parity tests.

| Host | Requested API | Native fps | Guest fps |
|---|---|---:|---:|
| Mac | Vulkan | 339.70 | 325.67 |
| Mac | OpenGL | 273.12 | 310.82 |
| Windows | Vulkan | 234.06 | 182.42 |
| Windows | OpenGL | 235.80 | 169.43 |

Windows had 17 emulator/API combinations with both shader observations complete. Invalid rows affected Eden (6), DuckStation (4), Cemu (3), Ryujinx (2), Dolphin (1) and Flycast (1). Four Vulkan tint rows reported an action failure. Cemu and Flycast had already confirmed the shader. The original exports do not identify the failed action.

Mac confirmed both tint and scanline state for 18 emulator/API combinations. Eden exited in six cases. Four DuckStation and two mGBA shader cases lacked a confirmed shader. One Dolphin Vulkan 165 Hz sample had insufficient render data. The VM and mock listeners stopped before system sleep.

A separate 310.0 s Mac diagnostic repeated six cases with identical package hashes. Dolphin returned a complete render log with the longer retry allowance. Eden Vulkan plain survived this sample, so its earlier exit is not consistent. The mGBA OpenGL and DuckStation Vulkan tint failures repeated. The exit codes recorded during cleanup do not establish when an application failed.

The Mac DuckStation captures showed a data directory error, not gameplay. Moving `settings.ini` to the test's `XDG_CONFIG_HOME/duckstation` exposed a desktop-shortcut prompt (263.6 s across six cases). Declining that prompt in the fixture with `NoDesktopFile = true` confirmed both shaders on both APIs (246.4 s across six cases). Tint candidates covered 80.8% of the upper half and 0% of the lower half for each API. No package, runtime or extraction setting changed. All three diagnostic VMs shut down and released their mock listeners.

Windows repeated all six DuckStation cases at `cedc4ab` in 359.8 s with the corrected fixture. Both APIs acknowledged both shaders. The OpenGL tint check measured 80.8% above and 0% below the midpoint. The Vulkan screenshot was entirely black, so shader acknowledgement alone cannot establish a visible picture. The VM exited and released the mock listeners.

A separate Windows diagnostic at `cedc4ab` repeated eight invalid cases in 680.7 s. The binaries matched the original run. With a 53 s startup allowance, Eden Vulkan plain completed after 22.3 s of startup. All four Vulkan tint actions completed. Eden, Cemu and Flycast confirmed shader state and upper-half tint. Ryujinx did not confirm the shader. Eden OpenGL showed an error window and the Cemu OpenGL capture was uniformly off-white. The local Dolphin render log was still incomplete. The VM and mocks stopped, with zero private snapshots remaining.

## Matrix preparation, 2026-12-17

At `ba22fb1`, guest preflight took 1.0 s on Mac (23 ready, 21 blocked) and 4.8 s on Windows (25 ready, 19 blocked). The installed Mac agent differs from the pinned test binary. The installed native Dolphin was 2506a and Windows lacked the expected executable. Both hosts now stage separate native 2609b controls with the same game digest. The Mac disk image and app signature verified. The official Windows archive contained an unsigned executable.

The Windows guest resolved the Steam desktop bootstrap's direct libraries with the session loader after the temporary copy preserved Valve's symlinks. A separate direct `-version` probe without a shared display exited 148. Only the crash reporter identified a missing `libcurl.so`. That does not diagnose full client startup. The diagnostic boot took 48.3 s including teardown. See [C5](gaps.md).

A separate Windows test took 182.3 s across two session IDs and two boots on a disposable disk. The real Azahar executable and 2 GiB Pokémon X ROM matched their digests on both boots. The mock WebDAV storage log recorded 1 emulator and 32 ROM requests initially, then zero for both. A synthetic marker uploaded and was read back through the synced mount. Both VMs exited and mock listeners closed. No game ran. See [S4](gaps.md#host-storage).

At `da95687`, `fast --only steam-libs` passed the Windows dependency check in 46.0 s with the same three missing graphics paths. Mac preflight blocked x86 execution. Both native 2609b smoke runs logged 59.86 application fps for both requested APIs. Windows took 47.8 s. Mac took 42.7 s after six pre-launch GPU readings of 0–1%. The two earlier Mac runs (45.9 s during desktop use and 42.8 s after closing windows with an initial 17% GPU reading) remain archived. The idle-start Mac p95 frame intervals were 16.692 ms for requested Vulkan and 16.964 ms for requested OpenGL. These capped samples are unmatched. They do not verify the active renderer, replay, native shaders or streaming.

The `5e5ee6d` pilot used `full --only retroarch32 --lane gamer` with the same Debian SameBoy 1.0.5 core release on both architectures. Mac took 268.2 s and Windows took 357.4 s for six cases each. All four shaded cases per host confirmed the requested renderer and preset through the launch's shader socket. Both APIs on both hosts reported 65.7% tint candidates above the midpoint and 0% below. All samples remained unmatched. These checks do not verify gameplay or the negotiated core format. Both VMs exited and mock listeners closed. Preflight took 1.0 s on Mac (25 ready, 19 blocked) and 4.3 s on Windows (27 ready, 17 blocked).

## Storage and build consolidation, 2026-12-17

The host recipes remain on `build/consolidate-runtimes`, outside this tested subset. The first Windows release is a verified copy of run `49933978971`, with corresponding source and all 54 patch hashes checked. Both Windows I/O modes reclaimed 16 MiB from an 18 MiB sparse test file. Adjacent data and file length were unchanged. Nonsparse files and disabled discard retained their allocation.

At `a3aaf93`, [three disposable boots](../testing/storage/verify_vm.py) per host verified persistent data, a fresh root and reclamation of about 128 MiB per clean shutdown. Windows took 82.4 s including a forced crash and recovery of a 22,216,704-byte snapshot. Mac took 42.1 s. The initial Mac measurement failed while allocation was still changing, so the test now waits for initial writes to settle without lowering the reclamation threshold. No private VM state remained. These checks do not certify other machines or GPU vendors.

The clean Mac build at `ba22fb1` stopped before packaging. OmacVM 3.7.0's `test-video-decode-async` reported completion at 2 ms for a picture copied from 9 to 326 ms. The same threaded check failed on the hash-verified frozen snapshot (1 ms, copy 9–330 ms) and passed on the original OmacVM renderer (331 ms, copy 9–331 ms). To compare built libraries, run `OMACVM_TEST_THREAD_SYNC=1 DYLD_PRINT_LIBRARIES=1 DYLD_LIBRARY_PATH="$runtime/lib" ./virgl-regressions/test-video-decode-async` from the retained upstream build directory. Check the loaded library path. No new Mac archive or VM validation followed. See [B2](gaps.md).

A workspace check of `cache.py` and the launch path resolver used synthetic emulator and plain ROM files with a mocked transfer. The first session copied both, a new session copied neither, and a changed ROM digest copied only the ROM. This did not exercise backend scheduling, a VM restart or saves. See [S4](gaps.md#host-storage).

## Earlier `21-storage1` harness validation, 2026-12-16

Both hosts used an isolated agent process and separate state, not the live tray installation. At `db34d9b`, both pinned shader presets and the versioned Switch inputs passed preflight. Times are totals for each host. The fast suite used eight streamed cases at 60 Hz.

| Host | Guest preflight | Fast suite | Evidence |
|---|---|---|---|
| Mac M4 | 1.0 s, 23 ready, 21 blocked | 282.8 s | Both controls passed. All six application cases were unmatched. |
| Windows 5800H | 9.3 s, 25 ready, 19 blocked | 433.8 s | Both controls passed. Five application cases were unmatched. Eden outlasted the probe's startup allowance. |

Both hosts released their VMs and mock ports. No Windows snapshot remained. At `fdcfb2f`, a separate Windows Eden run measured 21.2 s of startup against a 20 s allowance. `--resume` completed the sample with 20.0 s of startup and 1,046 whole-probe frames. No gameplay or renderer claim follows from a stream.

At `9dc9376`, `fast --only steamcmd` passed on the Windows guest in 79.1 s including boot and teardown. SteamCMD updated in a private home with session-supplied 32-bit libraries. No VM, snapshot, pending command or mock listener remained. The Mac verified the same archives but blocked execution because x86 translation is unverified. This did not test sign-in, Proton or a game.

An anonymous SteamCMD query inside the Windows guest confirmed app `1042550` and its launch executable for Digimon Story Cyber Sleuth: Complete Edition. The store lists 6 GB of available space. Neither a local installation nor a licensed game launch has been verified.

The earlier Mac Dolphin `fast --only dolphin --lane both` at `b4f98a8` took 254.2 s. Normal-speed local native samples measured 59.69/59.52 application fps versus 59.86/59.86 locally in the guest for requested Vulkan/OpenGL. These are capped, unmatched observations. No native stream, matched replay or unique-frame measurement exists yet. The full cross-host campaign has not started.

## One candidate

The unmodified image and agents come from `c64b8bff4ae483a03eee1d29a6485768eca63aa4` (PR 29). The Mac and Windows test machines each have a separate `~/gamer-build/baseline-21/` containing `image/`, `runtime/` and `source/`. The running installations were not replaced. **Verify the active executable and mock before testing.**

| Component | Pinned build and evidence |
|---|---|
| Guest | [gamer-image-21](https://github.com/nyc-design/Gamer-Arcade/releases/tag/gamer-image-21), Mesa `26.3.2-g7`, Punktfunk `0.49.0`, both built-in shader libraries. Image parts, kernel and initramfs verified on both machines. No injected libraries. |
| Mac VM | Frozen snapshot of `rt-fix` (OmacVM 3.7.0 with [local patches](research/patches/omacvm-runtime/README.md)). The 28 regular files matched the original. This is not a reproducible distribution yet. |
| Windows VM | `gamer-runtime-windows-fec7df5` includes QEMU discard patch `0036` and renderer patch `0018`. Use `~/gamer-build/runtimes/gamer-runtime-windows-fec7df5/` with `bin/` at its root. The original `baseline-21/runtime` is for rollback only. |
| Mac agent | Local locked release build with `tray`. The ad hoc signed app in `source/agent/target/package/dmg/` and disk image in `source/agent/dist/` passed signature and disk verification respectively. Use this build for installed-agent testing, not the older app. |
| Windows and Linux agents | [Agent run 49836985639](https://github.com/nyc-design/Gamer-Arcade/actions/runs/49836985639) produced the three plain binaries below. Windows is staged under `agent/`. Mac uses the local build, independent of CI runner availability. |
| Mock and procedures | The runner builds and verifies the current checkout's procedures with UTF-8 before starting its mocks. The older `baseline-21/source` bundle is for historical comparison only. The default Windows `cp1252` decoder changed the `cache.py` digest. |
| Linux host | The amd64 root was tested read-only on a T4. No isolated Linux desktop has been provisioned. The local boot check does not provision one. |

[Boot manifest](../testing/21-storage2.json) pins the VM downloads. Use `--manifest` with `testing/session/run.py` and add `--runtime-dir` on Mac. For already verified local VM files, use `--image-dir` and `--runtime-dir` instead. Do not mix overrides with a manifest unintentionally. See [release mechanics](release-manifest.md). A manifest does not verify an already running environment or a cached `.complete` directory.

<details><summary>SHA-256 fingerprints for preflight</summary>

The Mac runtime digest hashes the sorted `shasum -a 256` lines for relative regular-file paths starting with `./` in C locale. For procedures, hash the sorted `sha256sum *.py` lines from `procedures/dist/` with LF endings and LF-normalized script contents. Agent hashes are for executables, not CI archives.

```text
5c473a964949873138f4cf521a6bea7749b4c2a2a13a3beda368f73d09c48b10  Mac runtime
f346122e892cb338d46db011c91c95433685b07461736625335c255d1a8f7180  arm64 joined rootfs.qcow2
6e456a28b6f41e19c70b7c27ee9e20c16ca2280811e1c4793daa056bcaefa6da  active 21-storage2 procedures
d94fcc25751236791212ffaec8fc38bfd1b68403e8728fb611dd1d73f93822d3  Windows storage2 QEMU executable
3cae10789ae2a69c1f0aab5fcfccd4c43e929544a8cbb256e0def59813212490  historical 21-storage1 procedures
3666da4b132e73e5767e15337f4bc19d210e6e760979f1c8b14e58b8d80c69bd  historical baseline 21 procedures
c65614c87be03fa14d11f8e6df4fb4ad9ab93793621d1d4382daf9895441a332  macOS arm64 signed app executable
366e734e29cd220f8277b77db405b89cda14bf75b11b82b118d42b4992574ee4  Windows x86-64
451e4f1e9def4b5e7c1946f184cbb147440dc647406d2f3ae7a287f3b63a0670  Linux x86-64
8d6b8ed4ed2365ae31df9cd4f3fe0cab07305424ab8b9ff4fa28921898057a4e  Linux arm64
```
</details>

## Storage tests, 2026-12-16

[The disposable VM test](../testing/storage/verify_vm.py) used image 21 with **different host procedures** (`ed3ffb4` on Mac, `f61e3de` on Windows). These are not baseline performance samples. Three boots on each host retained a persistent marker and discarded a root marker. The Mac reclaimed 128 MiB on each clean shutdown. Windows recovered a 20,905,984-byte snapshot on the boot after a forced exit. The last Windows run also verified automatic mock shutdown. Windows r31-g14 still retained freed blocks in this earlier test. See [storage gaps](gaps.md#host-storage).

## What earlier builds established

Mac and Windows ran mock sessions and streamed gameplay. Image 19 chose Zink on the M4 and virgl on the AMD PC. Disabling the unused Mac display already stopped the scanout errors. The shader tests on image 19 used copied libraries from `ba4ac95`. Their tint placement is evidence for those combinations only, not performance or acceptance of image 21. The new stop timeout and stale socket cleanup still need live tests.

Earlier [measurements and shader table](evidence-through-image-19.md) and [PR 16's test report](https://github.com/nyc-design/Gamer-Arcade/blob/9a10c63057bf776448f13636acc78b7f1b81c09e/docs/research/test-results-2026-12-14.md) are historical. [PR 21](https://github.com/nyc-design/Gamer-Arcade/pull/21) was deferred, not merged. Use the frozen contract's `enrol` spelling with its mock.
