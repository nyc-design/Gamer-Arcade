---
id: TASK-6
title: 'R2: Prove GPU-only capture through hardware encode'
status: In Progress
assignee:
  - '@task-6-windows-frame-transfer'
created_date: '2026-12-19T01:12:07Z'
updated_date: '2026-12-20T18:24:23Z'
labels:
  - release
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L49
  - https://github.com/nyc-design/Gamer-Arcade/pull/85
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 6000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Moving HEVC alone does not exclude a CPU upload between the application and the encoder.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify hardware rendering and vendor-neutral hardware encoding with moving content.
- [ ] #2 Confirm GPU-backed transfers, no CPU frame upload or software fallback, no AMF and unmodified Punktfunk.
- [ ] #3 Reject unsupported configurations with a reason.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Trace Windows capture buffers from guest export through host import, conversion and hardware encoder input. Verify frame transfers independently of encoder selection. Remove redundant transfers where shared backing is supported and reject unsupported paths rather than uploading frames. Use focused controls and a moving game on the Windows host. Do not run benchmarks. Mac work remains with TASK-29.

Windows will match shared allocations by adapter and resource identity. Track the actual submitting queue for each external ownership release, not the device that allocated the buffer. Use a shared timeline fence and carry direct video requests only for targets registered to an encode context. Require completion through the existing VA synchronization call and hold each output until the encoder releases it. Verify the two protocol headers agree before building either component.

For the user’s Windows latency priority, compare the existing adaptive setting on moving gameplay and 60 and 120 Hz Vulkan controls. Reuse video processor setup within the existing tracked surface lifetime. Preserve the source fence, explicit conversion settings and hardware-only checks. Retain only improvements that survive live comparison.

Keep Media Foundation. Remove redundant GL context activations on completion polls while preserving timer, timeout, feedback, and fence ordering. Reuse validated conversion and adapter state without skipping GPU waits. Test the Windows renderer independently and compare the same Eden capture-to-send window when the PC is confirmed idle.

The user approved the QEMU extension and isolated full runtime build on December 20. Wake the Windows main loop on Vulkan timeline, D3D11 conversion and encoder completion. Preserve the timer, GPU checks, feedback ordering and other platforms. Verify registration failure, race handling, reset and teardown. Test the ordered patches, build a full non-publishing candidate and compare the same RAM, game and delivery settings only when idle confirmation is current.

Keep the approved polled renderer event native throughout. Replace the failed CRT descriptor conversion with a Windows-only polling handle accessor for the pinned pair. Exercise a real Windows event in the build regression, keep threaded operation separate, and confirm registration before the next benchmark.

Reduce Windows capture submission overhead inside renderer patch 0023. Batch the same ordered GPU wait, guest submissions and release signal under one queue call with the original fence. Preserve both Vulkan APIs, the native completion event and the VA waits. Test submission contents, unrelated work and failure handling before an idle-approved matched trial. No publication.

Keep the existing direct conversion submission and all waits. Use the video buffer’s resource accessor in Mesa 0012 instead of creating and deleting an unused virgl sampler for each VA import. Exercise the real guest encoder command, missing resources, staging rejection and fence handling. Verify the isolated g11 combination without publishing release assets. Require fresh idle confirmation before measuring.

Add opt-in Windows timing to the existing direct video trace. Correlate conversion, submission, encoder output and polling by frame on the Windows performance counter. Test frame reuse and missing or inconsistent timestamps before any hardware comparison. Keep imports, pacing, synchronization and Media Foundation behavior unchanged until measurements identify the expensive wait. The Windows PC is reserved by another agent.

Use the timed run to separate repeated guest attachments from actual graphics imports. Reconcile the draft with the g11 patch series under a fresh unpublished identifier. Prepare bounded guest buffer reuse for review, with the conversion and encoder completion checks unchanged. Require a new idle confirmation before measuring a candidate.

The user approved implementing guest buffer reuse on December 20. Extend Mesa 0012 with a bounded hardware reference per encoder slot and return the original memory type on a matching handle. Test repeated and recycled descriptors, failed submissions, wraparound and teardown locally. Keep publication blocked and Windows released until separately authorized.

Check the Windows Venus control sockets before guest capture delivery. The pinned proxy sends commands and completion requests separately. Disable TCP coalescing on the local pair only. Verify both real Winsock endpoints in the worker test and preserve teardown and all fences. Compare the same guest and untimed renderer path after fresh idle confirmation. Reject the change if matched latency and tail results do not support it.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: **Open.** Direct Wayland capture and moving hardware HEVC passed on M4 and Windows. Intermediate CPU copies are not excluded. Linux hardware encoding is unverified.

[Windows game capture](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#windows-game-capture-2026-12-18) and the [M4 package](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#mac-package-and-stream-2026-12-18) showed direct capture and moving hardware HEVC.

Windows capture audit on 4d33805 with the PR 82 renderer: the recorded gameplay used WGL interop on the same adapter, without the optional pitch correction. Patch 0013 lines 568 and 599 copy Y and UV into GL interop textures and draw them again into the D3D11 NV12 texture. The encoder wraps that last texture at line 622. This is not a zero-copy path. Upstream Windows renderer HEAD matches the pinned e80354b. A native Windows control verified direct GPU BGRA-to-NV12 conversion into the exact texture wrapped by Media Foundation at 2400x1504 and 1920x1080 using synthetic black, white and black. A separate readback was used only as the test oracle. The approved GPU reports D3D11 BGRA import support in Vulkan but only sampled NV12 in the tested combinations. Live producer identity, synchronization, color correctness and per-frame transfers are not yet proven. Review the guest and renderer scope before changing the video interface.

Windows handoff at task-6-windows-frame-transfer 4d33805. The user approved guest Mesa and renderer changes. The trace with renderer 8cf7b5b identified eight dedicated BGRA images from the capture producer at 2400x1504 with 9728-byte pitch. OpenGL passed. The Vulkan startup result is invalid at 15.4 seconds against 15 seconds under tracing. The runner exited zero and the test processes and listeners are gone. A separate native Vulkan control using the observed image parameters and D3D11 shared backing matched every luma row at 2400x1504 and 1920x1080 with no validation warnings or errors. The control used an explicit keyed mutex, so it does not establish live guest synchronization. Next prove producer completion and safe reuse without CPU stalls, then negotiate direct video processing into the exact encoder surface. Require per-frame verification and negative tests on the changed path. All three criteria remain open. Production is unchanged. Windows only, no benchmark without explicit idle approval.

The Windows native shared-fence control now passes without a keyed mutex or a per-frame CPU queue wait. Three frames were queued before test readback at each of 2400x1504, 1920x1080 and 1280x720. All luma rows matched. The final GL view matched at each size with its own retained handle. Closing a shared handle early had produced an access violation during the 1080p test. The corrected control exited zero without Vulkan validation warnings or errors. This is not a live guest or encoder submission result. The live trace shows the capture allocator did not submit the ownership releases. Mesa and renderer disagree on the first free command number because only Mesa reserves the GBM query.

Branch task-6-windows-frame-transfer at 1b61439 contains the direct Windows video logic review, renderer drafts 0023 and 0024, Mesa draft 0011 and test-direct-video.py stubs. The drafts are not in either build. Both source trees accepted the outline patches in dry runs. C header checks confirmed command 63 on both sides and the existing Mesa command 64. All 13 note links, V-NOC and the unchanged runtime lock passed validation. Review the shared fence and encoder surface ownership flow before implementation. No production code was activated.

The approved Windows path is on task-6-windows-frame-transfer at 6e4491b. Renderer patches 0023 and 0024 replace the GL plane copies and draw with a shared producer fence, one video processor conversion and a tracked NV12 texture for hardware submission. The guest command is Mesa patch 0012. Protocol checks, five trace tests, lock validation, patch application and V-NOC checks passed. Windows renderer-only run 50503115800 passed. Both archives matched their published hashes. The DLL SHA-256 is 78a1df7ee9c1a41bcb5ea82b1f0031536d6e7bd1379950db655241561c27eae1. This does not establish live gameplay transfer behavior. Mesa run 50499459893 published only arm64. Both amd64 attempts timed out downloading the upstream source before compilation. At origin/main 4d33805, patches 0009 through 0011 are still on the separate TASK-4 branch. Coordinate the combined guest package and Windows Docker build before the moving stream check. Verify the loaded DLL and driver, decoded movement, controls, per-frame trace and rejection paths. Production is unchanged.

The user approved an isolated Windows build of TASK-4’s g11 inputs at 20d9c54 plus guest patch 0012 at 6e4491b. The AMD64 host downloaded and verified Mesa 26.3.2. Both Arch mirrors rejected a stale cached libclc version, so the private Mesa stage now refreshes the Arch packages before compilation. The direct renderer artifact and the DLL in a private runtime copy match the checked hashes. The trial wrapper verified the pinned QEMU and the process-only Vulkan driver before guest launch. This is preparation, not a live transfer result.

The isolated amd64 Docker build passed on Windows. The image ID is sha256:973921b4f2f79ba50420b080071222309cdbd107bc033788dee2818040965311. It contains Mesa and lib32-mesa 1:26.3.2-1 from g11 at 20d9c54 plus 0012 from 6e4491b. The installed VA driver SHA-256 is 4b6c94cee2f6816a30fa5218e8ae1ffc071b20db9beb16d52eb8491304f64074. The renderer DLL in the isolated runtime and the process-only Vulkan driver both matched the expected hashes. Windows tool access disappeared during the disk export. Check export and the full preflight result before starting the guest. No hardware stream or gameplay result is claimed.

The private Windows disk export exited 0. The SHA-256 of the fresh rootfs is 6ac98671600e546365528a8f714906425fab83df5a462db264e03999a125410f. The selected Eden Vulkan plain 60 Hz preflight was ready. The full inventory check returned 1 with other blocked cases, so this does not certify the matrix. The host control connection timed out during the post-build Docker stop and resource check. Confirm host status before starting the functional stream.

Two Windows trials with the combined g11 and 6e4491b inputs verified the loaded renderer, process-only Vulkan driver, save restoration and DMA-BUF capture. Neither produced HEVC. VA VideoProc failed before the first conversion. Mesa treated the initial surface clear fence as an outstanding conversion. Commit edc9eda separates those states and preserves the clear fence on failure. The focused regression passed. Live verification with the new VA driver is pending.

The Windows trial with combined g11, isolated edc9eda VA driver and 6e4491b renderer produced 35 HEVC frames at 2400×1504. The loaded VA driver and both host modules matched. All 35 captures, conversions, source releases, hardware acceptances and retirements reconciled. Nine other requests failed before conversion, and the stream stalled. This is not a moving game pass. Commit debc96a keeps held images readable until Vulkan reacquires them. It preserves the GPU wait on every read. Protocol, six trace cases, patch application, lock and 12 image tests passed. Docker was stopped normally after export. The next trial reuses the same disk.

December 19 Windows functional trial on debc96a with g11 and the edc9eda VA driver: renderer CI 50549303250 passed. All 6,632 direct conversions reached hardware acceptance and retirement with zero conversion rejections. The 322-second probe received 6,630 frames including startup. Capture to receipt was 50.76 ms median and 89.56 ms p95. This unmatched diagnostic is above the user’s 10 ms priority threshold even before display. No input-to-display measurement. The earlier g10 trial reported 39.73 and 88.31 ms. These are not matched benchmarks. The VM stopped and the guard reclaimed its disk. Prioritize latency next, with explicit idle confirmation before benchmarking.

Windows debc96a, g11 with edc9eda VA, idle confirmed. At 2400×1504 HEVC, Eden capture to same-host receipt p50/p95 moved from 43.84/87.85 ms to 17.69/42.60 ms with adaptive retrieval off. Burst was 22.36/38.14. Vulkan control at 60 Hz delivered median 60 new fps on both settings. Default was 22.21/31.21 ms versus 22.81/27.82 ms off. Statistics include startup and exclude input, game rendering, decoding and display. Mesa workflow 50545993615 passed both architectures.

PR 85 is a draft at b5da05f. Renderer 24e4f33 passed build 50554596553 and two 322 s idle Windows 2400×1504 Eden HEVC trials. All 12,724 GPU captures matched conversions, source completions, hardware acceptances and retirements. Both HEVC files decoded with 45 sampled changes. Host p50/p95 was 17.82/47.74 ms on and 17.11/27.55 ms off. Both reported median 14 new fps. With adaptation off, the receiver estimate of 15.13 ms is below host time, so do not use it for acceptance. Input to display remains unmeasured. Boot policy 9368deb passed image tests and unit verification. Trials applied the same value at run time. The g12-r2b CI packages lack the separate g11 graphics series used in the private test. The publication workflow on main would overwrite existing packages. Coordinate integration before merge. Windows is free. Production is unchanged.

Windows capture to send on 24e4f33 with adaptive retrieval off was 17.28 ms median and 37.36 ms p95 over 1,932 timing rows in seconds 30–90. This is not controller to display. PR 85 at bbcf580 removes GL activation for pending encode jobs and empty GL fence lists. It reuses the validated adapter identity during conversion. Renderer patch 0024, sources.lock.json, test-direct-video.py and review links changed. Protocol, six trace tests, patch application, lock, V-NOC, 13 image tests, CI build and worker 50559746207 passed. Both candidate archives and the staged isolated DLL matched. The next matched Eden Vulkan run requires fresh Windows idle confirmation. Check loaded modules, GPU contention, motion and transfer lifetimes before comparing timing. The pinned QEMU uses a 1 ms poll timer while commands or fences remain. It does not directly subscribe to the renderer poll descriptor. The actual delay due to polling is unmeasured. Production and the Mac are unchanged.

Windows December 20: PR 85 at 2618573 records two bbcf580 live trials. Default delivery was 17.53 ms median and 33.12 ms p95 capture to send over 1,889 timed pictures in seconds 30–90. No clear improvement over 24e4f33. RAM differed across renderers and Windows reported system GPU copy activity in the early windows, so do not use these for performance acceptance. The two bbcf580 trials matched save, guest memory, scoped driver and loaded DLL. Burst reduced pacing but worsened the early p95. Leave it off. All 13,197 transfers reconciled with zero conversion rejections, both streams decoded with motion, and the storage guard reclaimed both trial disks. The desktop is released. Production is unchanged. The next scope decision is whether to extend the Windows build to wake the QEMU main loop on GPU and encoder completion while preserving existing fence checks and the timer fallback.

December 20: d066b9b adds Windows renderer 0025 and QEMU 0037, their source lock, runtime build regression, recipe and Logic Review. The Windows wake fixture, worker and full unpublished build 50580393985 passed. Both archives, executable and renderer hashes were verified in the workspace. Local ARM64 ThreadSanitizer failed to start due to its memory mapping; sanitizer CI passed. Compare with the timer-only control on the same binary and guest RAM after Windows staging and fresh idle confirmation. See docs/arcade-status.md. Production and release assets are unchanged.

The d066b9b attempted wake trial logged event creation failure in the renderer. Both sessions used the timer. The Windows native event passed set, wait, reset and timeout, but conversion to a C file descriptor failed with errno 9. The guard reclaimed both disks.

Windows d066b9b: timer control 17.40 ms median / 33.82 p95 for host capture to send, seconds 30–90 with system copy activity. All 13,506 frame lifetimes reconciled across two timer sessions. Both recordings had motion. The timer control lost two guest reports. See docs/arcade-status.md. Revision 75f9522 corrects QEMU 0037 and renderer 0025 to use the native event. Full unpublished CI 50586559454 passed including the real Windows event regression, the worker sanitizer and both archives. The new pair requires a fresh hardware comparison with a registration gate. PR 85 remains a draft.

December 20: 75f9522, full runtime CI 50586559454. Matched 2400×1504 HEVC, normal pacing, 5,540,588 kB guest MemTotal and the same restored save. QEMU registered the event in one session and not the timer control. Seconds 30–90 host capture to send measured 15.29 / 32.38 ms median / p95 vs 17.61 / 40.92 ms. System copies overlapped both. Median also fell in the longest shared QEMU-only interval, but p95 rose slightly. No sub-10 ms or end-to-end claim. Verified both loaded binaries, hardware VA driver, Wayland DMA-BUF and decoded motion. All 13,893 transfers reconciled with no conversion rejections. The guard reclaimed both measured disks and retained one failed setup without a package receipt. Host released. Branch 60bb852 reconciles docs/arcade-status.md with main and keeps the Windows inputs identical. PR 85 stays in draft for the existing release gate.

December 20, PR 85: 3c8eb1d changes renderer patch 0023, lock, runtime README, direct video regression and Logic Review links. The Windows renderer submits the GPU wait, guest work and release signal in one Vulkan driver call. The original fence, native wake and guest VA checks remain. The new regression failed on the prior renderer and passed on the candidate with both Vulkan APIs, including large batches and device loss. Address and undefined behavior sanitizers, six trace cases, wake regression, patch replay, lock and V-NOC passed. CI 50594257205 passed both jobs with publication skipped. Both archives and the source input matched. The only changed runtime file is the renderer DLL. Evidence log at 01dff9b. Await a matched hardware trial with fresh idle confirmation before attributing any latency change. No changes to production, releases or the Mesa merge gate.

December 20: the encrypted build transfer to Windows succeeded. Both 169-file runtime trees verified. The 3c8eb1d renderer on 75f9522 QEMU passed hardware checks, decoded movement and all 6,457 direct transfer lifetimes with no rejections. Host capture to send in seconds 30–90 measured 15.232 ms median and 33.145 ms p95 on 1,941 rows. Two system copy samples in each window and incomplete late timings exclude acceptance. The median difference reversed in the shared QEMU-only seconds. Commit 865e012 removes batching and restores the verified native wake inputs. The 15.29 / 32.38 ms baseline still stands. Controller to display remains unmeasured. One failed setup disk was retained without a receipt. The guard reclaimed the measured disk and the PC is released. See docs/arcade-status.md. AGENTS.md keeps the Windows and shared recovery checks after reconciling main. The source lock, V-NOC and diff checks passed. PR 85 stays in draft. No publication.

At e284085 the direct command reads the imported RGB plane without creating a GL sampler. The old path failed the new regression. Patch replay, direct video checks with and without sanitizers, six trace tests, completion regression, lock, 13 image tests and V-NOC passed. CI 50599225792 passed the Windows build and worker without publication. Windows Docker Desktop built and exported the private g11 guest with the new VA driver. Vulkan, Gallium, kernel and initramfs hashes matched the control. The wrapper verified the 75f9522 runtime without booting. The gameplay comparison awaits idle confirmation. There is no new latency measurement. PR 85 remains a draft because merging would publish Mesa and the image.

Rejected the e284085 sampler change and pushed 1544ffe. The observed median advantage reversed across the 45 shared QEMU-only seconds. The candidate p95 was worse in both comparisons. The retained 75f9522 event baseline measures 15.29 ms median from capture to send in seconds 30–90. This is not controller-to-display latency. The guest loaded the expected VA driver with matched RAM, runtime, scoped Vulkan driver and save. The 2400×1504 HEVC recording changed in 44 of 89 samples. All 6,505 transfers reconciled with no conversion rejection or reported CPU fallback. Three setup attempts ended before timing and their disks remain intact. The successful trial passed guarded cleanup. See docs/arcade-status.md for timing coverage and exclusions. Mesa patch 0012 and the Windows runtime inputs match 865e012 again. The g12-r2d recipe is unpublished. Local direct video, image and V-NOC checks passed. The PC is released. Require fresh idle confirmation for another comparison.

At b5fe6cf, renderer patch 0026 and the direct video checker correlate Vulkan producer release, D3D11 conversion, encoder input, output, polling and feedback on one Windows counter. The trace distinguishes shared image imports from attachments and type requests. CI 50609011826 passed without publication. Both archive checksums and all seven changed renderer sources matched the local replay. The direct protocol, sanitizer build, nine trace tests, wake regression, lock and V-NOC passed. The Windows PC is reserved by another agent and was not accessed. No performance claim follows from the trace build. See ae0f57e for the remaining hardware comparison.

The b5fe6cf trace with the original edc9eda VA driver reconciled all 4,691 transfers. Three sources accounted for 4,688 further attachments and type requests each and no repeated GL imports. On 3,215 fresh producer releases the median wait to the renderer was 3.127 ms. The probe exited before the requested sample finished. This is diagnostic evidence only, not a new performance result. QEMU stopped and the disk was retained. The PC is released.

At a1347bd the draft integrates main 292e5ff without publication. The g11 patch set plus 0012 replayed in order with no fuzz on reconstructed Mesa 26.3.2 files. The compiled direct video checks, 15 image tests, V-NOC and Windows CI build and worker passed. A separate compiled regression using the actual Mesa import function and mocked kernel calls returned memory type 2 on first import and 0 on the same live buffer through a second descriptor. This blocks safe attachment reuse. The Logic Review at d020c64 proposes keeping one hardware resource reference per existing encoder slot and restoring the memory type on lookup. The trace does not prove how much latency that will save. The draft remains blocked from release.

Implemented bounded guest attachment reuse in 70551ed and recorded the evidence at 743512c in draft PR 85. Mesa 0012 now preserves the memory type on a handle match and retains a GPU reference per encoder slot only after successful submission. Both original regressions failed before the corresponding changes. The compiled checks passed with and without sanitizers, alongside nine trace tests, 15 image tests, the source lock and V-NOC. The unpublished g12-r2f patch replay matched the edited sources. The next Windows session needs a fresh idle confirmation for the private VA build and tests. Verify attachment and type counts first, then measure capture to send without timing instrumentation. No change to the 15.29 ms median reference.

Windows private VA trials on December 20 verified the 70551ed build. Repeated attachments and type requests each fell from 4,688 to 58. The separate comparison with the 75f9522 runtime measured 15.57 ms median and 33.39 ms p95 from host capture to send in seconds 30–90. The control was faster, including in the 43 shared QEMU-only seconds. Only 2,328 of 6,503 pictures matched timing records and none matched in seconds 230–300. Do not compare the incomplete whole run. All 6,524 diagnostic and 6,508 performance transfers reconciled with moving hardware HEVC and no CPU path reported. Both trial disks passed the guard. The PC is released. Ask before any further benchmark. Commit dfcfbf2 removes slot retention from Mesa 0012 and its test but keeps the independently tested live-handle correction. The Dockerfile pins unpublished g12-r2g. The Mesa README, Logic Review, AGENTS.md and docs/arcade-status.md record the decision. The direct video checks with and without sanitizers, nine trace tests, 15 image tests, source lock and V-NOC passed. Draft PR 85 stays blocked on publication. The next latency target is capture to submit, with reliable timing coverage and the same Media Foundation and synchronization requirements. Controller to display is unmeasured.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @task-6-windows-frame-transfer
created: 2026-12-19T15:15:28Z

---

May I use the TASK-4 g11 Mesa patches together with 0012 in an isolated Windows Docker Desktop build for the live check? No restart or change to the 12 GB limit.

---
<!-- COMMENTS:END -->
