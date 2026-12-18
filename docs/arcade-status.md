# Arcade status · 2026-12-18

**The active test candidate is `21-storage2`, not a performance acceptance build.** Image 21, the original agents and the frozen Mac runtime are unchanged. Use the [Gamer-Arcade Windows release](https://github.com/nyc-design/Gamer-Arcade/releases/tag/gamer-runtime-windows-fec7df5) and the procedures from `1afaf72`. Keep earlier [matrix](test-matrix.md#run-the-harness) rows separate. The [cross-host decision](gaps.md#cross-host-decision-december-17-2026) authorized shared platform fixes. Keep `21-storage2` unchanged as a reference.

## Windows draw under Vulkan tracing, 2026-12-18

The unchanged `query_results.py` still returned zero for 15 passes on the `57ff2d7` guest with renderer `52fe127`. Separate one-point tests used the LunarG API dump layer from the session mount. Both submitted the reset and barrier command buffer before the draw command buffer. Both had a 5×5 render area and scissor, a viewport from (0, 5) with size (5, −5), a precise query around one vertex and one instance, and a color store. The failing pbuffer used `LOAD` with a transition for reading followed by a barrier for writing. The passing pbuffer used `CLEAR` with a transition for writing.

A separate RGBA8 texture test uploaded 25 blue pixels, finished the upload, drew a white point and read back the whole target. The Vulkan trace showed `LOAD`. All 25 pixels stayed blue, even without an occlusion query or with explicit shaders and no vertex buffer input. A fresh texture and an invalidated texture both used `DONT_CARE` and also lost the point. Clearing the target produced one white center pixel and 24 blue pixels. A separate validation run reported `VUID-VkMemoryAllocateInfo-pNext-12539` on both outcomes. The dedicated image requested DMA-BUF export without advertised support. No synchronization hazard was reported. The first attempt to collect these texture controls failed in the guest action and supplied no result.

With explicit shaders, three successive draws with readback all returned zero and left the blue target unchanged. Finishing, switching framebuffers or drawing to another framebuffer first did not help. Clearing a **different** framebuffer first worked with either the default framebuffer or an offscreen renderbuffer. The trace showed `CLEAR` before the target's `LOAD`, even without an intervening submission. After one offscreen clear, three newly allocated blue targets each returned one sample, a white center and 24 blue neighbours. This rules out a query-only failure and a requirement to clear the measured image itself. It does not identify the faulty layer or explain Eden. Keep the no-clear test unchanged.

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

## Native Linux image preflight, 2026-12-17

At `35ca60b` both local Docker Desktop builds passed with the same image definition and Gamer Mesa `26.3.2-g7`. The Mac arm64 build needed a retry after a mirror timeout. On Windows amd64 two mirror failures were followed by an interrupted build. On resume, the final kernel check caught a cached 7.3.8 module beside a new 7.3.9 kernel. Rebuilding `build-virtio-gpu` with `--no-cache-filter build-virtio-gpu` restored a match. No pins or checks changed.

Both images had nonempty Vulkan manifests and libraries for virtio, Radeon, Intel and Nouveau. `ldd` found no unresolved dependencies on those libraries. The VA drivers present were `virtio_gpu`, `radeonsi`, `r600`, `nouveau` and `d3d12`. This does not add Intel VA-API or the proprietary NVIDIA stack. The first Mac container check could not create `/run/gamer` as the image user. With a writable temporary `/run/gamer` and no GPU, both images rejected `--native` with `no render node under /dev/dri`, removed a stale selection and cleared the Zink override. The VM probe still selected virgl in this negative control.

All 6 image, 31 matrix and 5 storage unit tests passed in the arm64 workspace. This is an [image prerequisite](../image/README.md#native-linux-graphics-preflight), not a Linux launcher or proof of hardware access. No paid GPU run was repeated.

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
