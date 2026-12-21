---
id: TASK-30
title: 'P4: Measure shader cost on matched moving scenes'
status: In Progress
assignee:
  - '@task-30-vulkan-pacing'
created_date: '2026-12-19T01:12:28Z'
updated_date: '2026-12-21T03:37:22Z'
labels:
  - performance
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L104
  - https://github.com/nyc-design/Gamer-Arcade/pull/94
  - https://github.com/nyc-design/Gamer-Arcade/pull/95
  - https://github.com/nyc-design/Gamer-Arcade/pull/96
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 30000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Unmatched Windows Dolphin measurements cannot establish the cost of a preset on either API.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Compare identical moving scenes with shaders off, disabled and active.
- [ ] #2 Report per-configuration spread and confirm matched throughput and responsiveness for both APIs.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Reuse the verified preset and a repeatable moving scene in the M4 guest. Verify actual API, input sequence, picture, and timing source before scoring. Compare no hook, disabled and enabled with hardware rendering. Report individual results and spread. Separate throughput from responsiveness and native parity. No display stream, Windows or cloud.

The user expanded TASK-30 to fix the M4 host abort first. Verify allocator ownership in the pinned runtime and maintained sources. Test the fix independently, then check the original uncapped launch before resuming the matched comparison. Retain crash data and require fresh idle AC confirmation for timing.

Use the existing restored M4 profile and one unshaded 60 Hz scene to isolate presentation waiting from rendering. Change only presentation synchronization first, not the game speed limit. Check uncapped moving headroom separately with the same scene. Fix the shared cause and verify normal speed, motion and frame pacing without changing Punktfunk or adding emulator exceptions. Wait for fresh idle AC permission before timing. No display stream.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Open. Windows Dolphin GL recorded 59.74 plain and 56.09 with either preset in a diagnostic run.

M4, December 20: The Azahar 2127.1 plain OpenGL launch with the limiter and VSync disabled aborted OmacVM before the first timing sample. The host assertion was in IOGPUMetalDeviceShmemPool dealloc during kk_alloc_pool_acquire. No appearance was requested. This is not evidence of a shader slowdown or proof of what triggered the host failure. Preserve the original crash evidence and exclude the launch from the comparison.

December 20, 2026. Partial M4 local comparison only. The guarded normal-speed run used ee90c9c, the g10 image, e292ed3 runtime, and c1f1265 preset files. Azahar 2127.1 restored the same full save in separate profiles. Zink on Venus rendered 1920×1280 at 60 Hz. After warm-up, the guest repeated two left and two right inputs every four seconds. Paired start and end images confirmed movement and return. Each sample used 60 one-second Azahar status readings. With no hook, mean game FPS was 29.92 in each run and mean speed was 99.85, 99.83 and 99.85 percent. Median reported work times were 1.96, 1.87 and 2.02 ms. The disabled OpenGL hook gave 29.92 FPS twice at 99.82 and 99.83 percent, with median work times 2.14 and 2.12 ms. Exclude the third disabled run because the Mac switched to battery. Do not treat rounded capped readings or emulator work time as latency or uncapped headroom. No active preset cost or Vulkan timing was measured. Stop and cancellation, flush, unmount, shutdown and reclamation completed in the normal-speed trial. The earlier crashed guest disk was retained. Mac released. Resume only after a new idle AC confirmation. Finish one disabled OpenGL sample, three active OpenGL samples and all three Vulkan configurations. Address the host abort separately before uncapped scoring. Neither criterion is complete. There are no production changes.

Crash follow-up: The packaged KosmicKrisp library matched the original hash. The pinned liminavm/mesa revision 544c046482 is still the head of limina-kk. Standalone M4 lifetime checks did not reproduce the abort with discarded recordings, completion feedback or concurrent recording and submission. The existing Vulkan two-subpass control forced allocator turnover and checked 4,096 pixels. Submitted, alternating and mostly discarded cases released 94, 94 and 95 allocators respectively with zero pixel mismatches. The failure therefore remains specific to conditions not isolated in the controls. Do not disable reclamation, reset active heaps or claim a fix. Next, check ownership at retirement on the original guest launch with an idle Mac on AC. No new benchmark was started.

The original abort reproduced with Metal validation enabled after more than 2,500 allocator releases. Exclusive ownership alone reached the Venus host memory limit. A second trial that disabled pacing after one timeout reached 278 committed submissions and also lost its graphics context. Both were rejected. Branch task-30-shader-cost contains daaec07 (Mac package and lifetime patch) and 51b2a80 (independent regression). The clean daaec07 package passed its full pinned build, the eight-recording test with a host-signaled queue wait, and four separate modifier image processes. The original driver shared one allocator for all eight recordings. The new package used eight. The user authorized the M4 window for the remaining guest tests.

December 20, 2026. Pushed task-30-shader-cost at da666f2. The macOS build script now pins the allocator lifetime patch in hosts/macos/patches. The independent test is hosts/macos/test-allocator-lifetime.c. AGENTS.md and the OmacVM patch README describe the regression. The six configurations, individual runs, spreads and limits are in docs/arcade-status.md under M4 allocator lifetime and shader cost. On the M4 the clean daaec07 package survived the uncapped failure case. One OpenGL pool released 12,266 allocators with a peak of six and no ceiling waits. Exclude all uncapped timings because input at higher speed entered a dialogue. At normal speed 18 matched local samples passed motion, API and picture checks. All 72 movement frames matched the expected direction. Median FPS without a hook, disabled and active were 29.917, 29.917 and 29.917 on OpenGL and 28.633, 28.683 and 28.650 on Vulkan. Vulkan was already about 4% below target without the layer. Criterion 2 has throughput, spread and functional input evidence only. The captures do not establish latency parity. No display stream or native comparison was run. Both mounts were removed, the save matched, and shutdown and guarded reclamation succeeded. The Mac is free. No other tests are authorized. Awaiting user approval for a PR and decision on the remaining responsiveness criterion.

PR #95 merged and verified on origin/main at 1dd084d. The crash fix and capped comparison are merged. Keep criterion 2 open for equivalent responsiveness. The 100% game speed limit is not a test of 2–3× headroom. Two preliminary unshaded uncapped OpenGL moving samples averaged about 95 FPS before the sequence diverged. No comparable uncapped Vulkan score exists. No new benchmark is authorized.

December 20 follow-up requested by the user: fix the Vulkan slowdown, not just shader overhead. The earlier wide-layout M4 guest captures with the pre-PR #95 runtime already show 95% at 28 FPS during movement and 97% at 29 FPS without the effect. They are historical observations, not matched benchmarks. The earlier sub-10 ms mGBA result covered capture to send only, not input to display. Do not claim either full-speed Vulkan or end-to-end latency parity.

The user authorized targeted guest tests on the idle M4. Continue the throughput follow-up from 1dd084d on task-30-vulkan-pacing. Do not stream the display.

The M4 private scheduling control restored 99.83% speed, 29.92 FPS and 2.25 ms median reported frame work during a moving unshaded Vulkan minute with VSync still on at 60 Hz. Stock Wayland vkcube FIFO improved from 50.04 to 59.98 FPS. A separate uncapped moving Vulkan minute averaged 82.38 FPS at 275.35% on the original clock. The unified image patch is pushed at be9e748 on task-30-vulkan-pacing. See docs/arcade-status.md. The build recipe and timing regression still need packaged arm64 verification. Linux passed 14 image tests, the patch dry run, shell and simulated pacing checks, V-NOC and diff checks. The original Docker stage hit a stale mirror package. Mac Development disconnected during build validation. Check the guarded guest shutdown before reserving any more time. No stream or end-to-end latency claim.

December 21, 2026 UTC. Verified the earlier M4 guard exited zero, reclaimed the disk and left no VM or test listeners. The refreshed build completed. The exact arm64 package recipe at be9e748 produced Aquamarine 0.16.0-2.1. Commit 80730b8 handles the Arch ARM .xz archive and preserves libdisplay-info.so.3 alongside .so.4 for the pinned Mesa Vulkan drivers. Verified that version 4 alone broke Venus. Both original and refreshed library combinations passed installation and loader checks on disposable copies of g10 and g11, with all 38 files, Hyprland version and actual graphics libraries as gamer. The 14 image tests, shell syntax, patch application, diff and V-NOC checks passed. Mac free. No timing on battery. Remaining: full assembled image build, packaged FIFO and gameplay regression on authorized idle AC, and amd64 execution. No claim of input-to-display parity. No PR opened.

December 21, 2026. The authorized Docker restart preserved memory allocation. Redis and the installed Arcade agent reconnected. Verified the complete packaged arm64 library in a fresh M4 guest, not a method override. At 80730b8 the stock 60 Hz FIFO regression passed at 59.94 FPS. One warm unshaded Vulkan minute at 1920×1280 with VSync and the 100% limit gave 99.83% speed, 29.92 FPS and median/p95 reported frame work of 1.84/2.11 ms. All 60 readings and both movement pairs passed. No VM stalls. The application needed cancellation, the save matched, and shutdown and guard cleanup passed. The Mac is free. Pushed evidence in 414919a. No new VM, display stream or benchmarks without approval. This is not a full disk build, amd64 test, or latency measurement. Criterion 2 remains open for equivalent responsiveness. Awaiting PR authorization.

December 21, 2026. PR #96 merged at 53a6e2d. Verified that origin/main contains 414919a and has the same tree. The shared image recipe now patches Aquamarine deadlines and retains libdisplay-info.so.3 for Mesa. The changes cover image/Dockerfile, docs/research/patches/aquamarine/0001-headless-frame-deadline.patch, scripts/research/guest-bench/headless-pace.sh, AGENTS.md and docs/arcade-status.md. GitHub reported no checks or review threads. The packaged M4 run was unshaded. Do not apply its result to earlier shader timings. Criterion 2 still needs matched responsiveness on both APIs. TASK-32 tracks input-to-display latency. No new host work is authorized.

December 21, 2026. The authorized M4 guest-only comparison used the packaged Aquamarine fix from PR #96 on 57ff2d7, runtime daaec07, runner ee90c9c and the same restored Azahar 2127.1 scene and scanline preset. The compositor mapped the packaged library and both display libraries throughout. At 1920×1280, 60 Hz with VSync and the normal speed limit, each configuration had one 60-second run after warm-up. Each used 60 timed inputs and 60 speed and FPS readings. The 24 motion checkpoints all matched direction. Both active APIs showed the scanline signal on both game screens. Both controls lacked it. One unrelated frame-work reading was unreadable on disabled Vulkan.

The metric is guest input sync to first observed motion, not physical display latency. Guest evdev sync and Wayland capture presentation timestamps used the same monotonic clock. Compare the last pre-input picture with 32×32 tiles across a 544×128 region of the playing field. Require two consecutive samples above threshold and use the first timestamp. Thresholds 20, 25 and 30 returned the same event for all 360 inputs. Maximum pre-input contrast was 14 and minimum detected signal was 43.5. The screenshot samples may affect timing and can miss the first changed frame.

Each row gives mean FPS, mean speed, p50/p95 milliseconds to first observed change, range of three consecutive 20-second medians in ms, and median gap from last unchanged to first changed picture in ms. These blocks are not independent runs.
OpenGL absent: 29.917, 99.85%, 88.7/101.0, 87.5–89.5, 16.6.
OpenGL disabled: 29.917, 99.83%, 87.1/104.4, 81.3–89.8, 17.2.
OpenGL active: 29.917, 99.85%, 88.4/106.7, 82.0–91.1, 17.0.
Vulkan absent: 29.917, 99.80%, 93.1/110.9, 90.5–95.6, 20.8.
Vulkan disabled: 29.917, 99.83%, 96.9/109.2, 89.4–103.3, 19.6.
Vulkan active: 29.900, 99.82%, 96.5/112.7, 95.8–99.0, 20.0.

No clear scanline-specific loss emerged at this sampling resolution. Absolute response needs attention even with no layer. No native reference, physical display or stream was measured. Do not pool the pre-fix samples with this run. Criterion 2 stays open because the matched response data have only one corrected-clock run per mode and cannot resolve small differences. No new tests are authorized. Each application needed cancellation after the stop timeout. Both temporary shader mounts and the login override were removed. The original and copied saves matched. The VM reported zero stalls. Flush, unmount, shutdown and disk reclamation passed. The Mac is free.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
PR #95 fixed the Mac allocator abort. PR #96 fixed the headless refresh clock. The post-fix M4 comparison observed 29.90–29.92 FPS and 360 responses across six configurations. With no shader hook the first observed guest motion took a median 88.7 ms on OpenGL and 93.1 ms on Vulkan. The active preset did not clearly change response at the available resolution. These are one-minute guest diagnostics per mode, not proof of latency parity. Criterion 2 remains open.
<!-- SECTION:FINAL_SUMMARY:END -->
