---
id: TASK-29
title: 'P3: Verify Mac frame transfers and matched delivery'
status: Done
assignee:
  - '@task-29-mac-frame-transfer'
created_date: '2026-12-19T01:12:26Z'
updated_date: '2026-12-20T05:54:04Z'
labels:
  - performance
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L103
  - https://github.com/nyc-design/Gamer-Arcade/pull/84
  - https://github.com/nyc-design/Gamer-Arcade/pull/86
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 29000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A CPU-visible heap may be used for upload. Separate copy evidence from timing on the shared Mac.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Verify actual copy path and frequency, GPU-only frame transfer and synchronized display state.
- [ ] #2 Pass R2 and R3 during real play on an explicitly idle Mac.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Inspect the packaged Mac capture, Metal and VideoToolbox path and existing evidence. Verify the selected frame source and display timing on the idle M4 during real play. 2. Identify any CPU frame transfer or avoidable synchronization and fix confirmed shared bottlenecks without changing Punktfunk or adding fallback. 3. Check hardware transfer and compare matched native, guest and distinct received frames under the same conditions. Preserve private evidence and report any unmeasured criteria.

The user authorized a focused M4 latency fix. Split the existing probe timings, isolate the slow encode stage, change only the responsible shared path, and verify idle gameplay with the packaged renderer. Do not change Punktfunk or introduce a different benchmark transport.

For criterion 2, correct the private clock readiness check so a timeout cannot start a scored run. Reject unstable measurements and nonzero game exits using the retained examples. Verify supported native capture options without personal desktop capture, a different streaming transport or Punktfunk changes. Do not start a new benchmark without fresh idle confirmation.

The user has explicitly authorized main-display streaming during this idle window. Use an isolated test profile, a fullscreen game and the stock 0.49.0 native host and probe on the Mac. Keep media local and discard the video. Confirm hardware encode and mode before comparing timings. Stop and release the Mac after the session.

Per the user on December 20, eliminate the padded-row GPU pass, run focused correctness checks at the failing geometry and avoid further benchmarking unless it changes the implementation decision. Leave formal release throughput scoring to TASK-7. Merge through GitHub and close TASK-29 once the fix is verified and merged.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Open. Mac showed a roughly 1.4 ms fence wait on a light workload. The Metal heap reader can upload CPU-visible data.

At 4d33805, two private instrumented copies of the retained M4 package ran the same mGBA Ruby restoration and seven controller checkpoints with the 2263524 harness and g10 Layer setup. All seven game pictures matched the stored reference in each run. The second run showed PF-0 focused at 2400x1504 60 Hz, VRR off, in all seven samples. The guest reported Wayland DMA-BUF and a VA-API open without a CPU fallback warning, but the Mac renderer reached 3,180 and 3,240 full-size CPU texture uploads at the last paired encode checkpoints. The three capture resources were dedicated Vulkan image exports, not the window buffers handled by the existing IOSurface switch. Both trial disks passed guarded cleanup and the Mac was released. No production improvement or matched timing is claimed.

The user approved direct GPU sharing. The instrumented IOSurface prototype (renderer 3c7430ce) reached 3,120 encodes without triggering the previous CPU upload counter. All seven mGBA gameplay captures and the restored save matched the control. The display stayed focused at 2400x1504 60 Hz with VRR off. This is functional evidence, not end-to-end zero copy or timing. The Mac renderer still has GPU passes for row layout and encoder delivery. Branch task-29-mac-frame-transfer at 07587d6 adds hosts/macos/patches/virgl-venus-iosurface-images.patch, wires omacvm-build.patch, extends venus-image-content.inc and records test modes in AGENTS.md. On M4, code bde62b4 passed the build prerequisite check. An incremental renderer build passed zink-linear, zink-query, zink-extended-modifier and devreq-zink under both Metal heap and IOSurface sharing. All 16 producer and consumer reads matched 3,904 pixels each. The Mac is released. Both criteria remain open pending the remaining GPU transfer work, a fresh package with loaded-library checks, hardware gameplay and matched native R2/R3 testing on a confirmed idle Mac.

The branch is pushed through ede5fca. Code 4735abb adds hosts/macos/patches/virgl-iosurface-sampling.patch, updates omacvm-build.patch and venus-image-content.inc and records results in docs/arcade-status.md and docs/research/patches/omacvm-runtime/README.md. On the M4 the incremental renderer sampled the actual image rows directly during mGBA play. The capture showed no row repack, CPU encoder copy or guest map error. Seven captures and the save matched, and all eight heap/IOSurface pixel cases passed. A separate private encoder prototype rendered both NV12 planes directly into VideoToolbox input. At 2400x1504 and 1920x1080 it reached 3,181 direct submissions per run, with no observed premature reuse and 84 and 72 distinct sampled crops. An early prototype crashed at pool creation. The corrected pool passed a held-buffer rejection and same-surface reuse check. The failed trial disk is preserved. The prototype is not in the branch. The Mac is released. Both criteria remain open for safe encoder ownership, crop correctness, package tests, and explicitly idle matched delivery.

The user approved rejecting writes to encoder-owned storage. Commit 638497d adds virgl-encoder-iosurface-planes.patch to the Mac overlay. In the pinned tests, sending a padded picture to a smaller session scaled the image (23.5 dB). Encoding the full surface and changing only the sequence header restored the correct crop. The three upstream encoder modes and the eight cross-context pixel checks passed. A full pair of inline plane uploads can discard all old content into separate storage. A partial write cannot reuse busy storage. Package validation, ownership controls and the explicitly idle comparison are outstanding.

The clean M4 package at 19c3003 passed the full pinned build, both B2 modes and all six ownership and crop controls at ba6da7b. The window diagnostic again identifies a successful window allocation without mislabelling an image. The renderer logged 3,167 direct NV12 submissions at 2400×1504 and 3,210 at 1920×1080. The streaming context sampled the Vulkan IOSurface directly without a row repack. The two shader conversions render into encoder storage, without a CPU upload or a second plane blit. Each session verified both loaded libraries, moving HEVC, all seven inputs, the restored save and focused PF-0 at 60 Hz with VRR off. The package and harness results are in docs/arcade-status.md at 0815c8b. The 49 matrix tests passed. No matched performance claim or PR yet. The Mac is released. The next step requires explicit idle confirmation for real-play R2 and R3.

On December 19 the user confirmed the M4 was idle and reserved it for TASK-29. Rechecked the 2400×1504 functional evidence at 0815c8b: 3,167 submissions and 75 distinct crops in 245 observations are correct. The separate idle check used the same 19c3003 package, g10 guest and pinned mGBA 0.11-9234. A fresh single 2400×1504 HEVC stream recorded 6,077 direct submissions across five buffers. The client reported 6,075 frames and zero mismatches. The intervals differ. The post-disconnect check recorded Wayland DMA-BUF, one VA-API open, no fallback report and no numeric CPU peak. All three loaded package files and sampled guest drivers matched. Decoding every fifteenth picture showed 80 transitions between the two reference poses. Four scripted game frames matched native RGB exactly in both guest runs. The 60-second core counts were 3,565 local and 3,580 streamed with video sync, not presentation counts. The whole connection including setup measured 38.597 ms p50 and 57.031 ms p95. These are not matched latency deltas. No R3 score is available. The native window geometry changed during lock. Sunshine targets displays. The unmodified macOS Punktfunk host can mirror a physical screen on virtual display failure. Neither established application-only capture, so no native stream was attempted. All trial processes stopped and six fresh disks were reclaimed by their guards. The Mac was released. Criterion 2 remains open.

The user prioritized fixing Mac latency with minimal overhead. No custom streaming reference was built. The published task branch now includes faefa3d, which changes the VideoToolbox bitrate settings in hosts/macos/patches/virgl-encoder-iosurface-planes.patch. No image or Punktfunk changes were necessary. The full M4 package and B2, ownership and crop tests passed. Matched controller inputs on the two packages at 2400×1504 HEVC 60 Hz gave capture-to-send median/p95 of 21.86/40.48 ms before and 8.58/9.97 ms after over a 60-second interval. The 120 and 165 Hz settings gave 8.80/9.95 and 8.62/10.01 ms during the same workload. All eight game checkpoints matched across all four runs. All four cleanly exited. Clock drift affects receipt data and two separate scripting-window trials exited on signal 11 at shutdown. See docs/arcade-status.md. Commit cb4b0dd updates testing/matrix/run.py and test_run.py to preserve timing breakdowns and sample counts, plus the patch notes and AGENTS.md. All 49 matrix tests passed. The Mac was released and all 15 temporary disks reclaimed by their guards. Native R3 comparison remains blocked, so criterion 2 is unchecked and no PR is open.

The user requested merging the verified Mac capture and latency fixes to main. PR 84 covers the branch through cb4b0dd. Merging the fixes does not certify matched native delivery.

PR 84 merged through GitHub at 30f3b21 on December 19, 2026 at the user’s request. Verified that origin/main contains cb4b0dd and the tree matches it. All 49 matrix tests, V-NOC and diff checks passed locally. No PR checks were configured for these paths. The closest published Apple M4 1440p HEVC standalone test in Sunshine issue 5814 reports 5.0 ms per frame with low-latency rate control disabled. This is comparable only to the observed 5.01 ms VideoToolbox submission-to-callback median, not the 8.58 ms capture-to-send median. No matched native stream has been established. Keep criterion 2 open.

The M4 native local control completed with the display awake at 120 Hz. The signed mGBA 0.11-9234 build used Apple GPU OpenGL and application-only capture. Over seconds 31–91 the core advanced 3,594 frames (59.90 fps). The earlier guest local and streamed controls advanced 3,565 (59.42 fps) and 3,580 (59.67 fps) respectively. All four game RGB checkpoints matched the native run in both guest cases. These are single normal-speed core counters, not presentation or receipt rates, and are not a matched streaming comparison. Criterion 2 stays open. The Mac is released. Do not run another benchmark without fresh confirmation.

The previous private controller continued after the readiness wait expired. A separate private driver now refuses to launch on a readiness timeout, samples guest wall time against its raw clock during play, and rejects missing observations, excursions over 1 ms or unsuccessful application exits. Offline checks passed for stable, unsynchronized and drifting clocks, observation gaps, transient drift and five retained exit cases. Generated observer and runner compiled. No new live measurement has been taken. This excludes suspect samples but does not calibrate cross-machine clocks. The stock v0.49.0 Mac capture path accepts a display, not a window. Its embedded demo host caps video at 1920x1080 at 60 Hz and stamps it after encoding, so that route cannot satisfy the matched comparison.

December 20, 2026: The user allowed main-display streaming for this idle window only. The stock native-only Punktfunk v0.49.0 host built at 1e6fdab and paired locally with the stock probe. Video was discarded on the native path. Both lanes ran mGBA 0.11-9234 with the same restored save and scripted inputs. At 60 Hz, ScreenCaptureKit fitted a 2400×1504 request to 2314×1504 H.265. The same guest encode size used GPU row repacking before 6,104 direct NV12 submissions. It failed the direct-sampling check. Steady host median/p95 at that size: native 10.876/20.749 ms and guest 9.225/10.352 ms. At 2304×1496 verified on both encoders, the guest sampled directly with 6,133 direct NV12 submissions and zero probe mismatches. The seconds 30–90 host capture-to-send median/p95 was 9.956/19.319 ms natively (3,442 timing reports) and 8.440/9.323 ms on Gamer (3,589 reports). Emulator core rates were 59.85 and 59.80 respectively. All four RGB checkpoints matched for each pair. Both guest applications exited zero and both trial disks were reclaimed by their guards. No host changes were made to Punktfunk. The Mac was released. Both guest runs failed the private 1 ms clock stability bound (2.106 and 2.088 ms). Do not score cross-clock latency. One sample per size, different display scaling, no distinct-receipt count and no matched uncapped or high-refresh samples. R3 remains unverified. The original display permission has ended.

The M4 package at e292ed3 binds the visible width for matching padded BGRA rows. The change touches hosts/macos/build.sh, hosts/macos/patches/virgl-iosurface-sampling.patch and hosts/macos/patches/test-iosurface-sampling.patch. The signed build passed the padded framebuffer test, 16 modifier content checks, both video modes, six ownership checks and 1080p cropping. At 2314×1504 and 60 Hz, the replay sampled directly with no GPU repack or CPU frame copies. All 3,234 NV12 submissions used encoder storage directly. Seven game checkpoints matched exactly after removing 43 pixels on each side of the wider references. Decoded HEVC yielded 96 distinct crops in 250 observations. The loaded binaries matched the package. The application exited zero and cleanup completed. No further benchmarks are planned for this fix. Criterion 2 remains unchecked because the paired runs are not three-sample R3 evidence for TASK-7. The user requested merge and closure. Branch task-29-mac-frame-transfer is pushed at eb14be4 with AGENTS.md, docs/arcade-status.md and the OmacVM patch README updated. Draft PR #85 holds the single PR slot. Awaiting coordination before opening the Mac PR.

The user approved opening and merging PR #86 while the unrelated Windows draft stays open. The user also approved closure without another benchmark.

GitHub merged PR #86 as b362f6b on December 20, 2026. Verified that origin/main contains eb14be4 and that hosts/macos matches the tested branch. No GitHub checks were registered for this PR.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @task-29-mac-frame-transfer
created: 2026-12-19T12:51:23Z

---

May I extend the Mac host renderer’s existing IOSurface support to compatible dedicated linear Vulkan image exports and their cross-context imports? I will test a private build before packaging. A required GPU transfer that cannot be established must fail explicitly rather than upload pixels on the CPU. No image or Punktfunk source changes are planned.

---

author: @task-29-mac-frame-transfer
created: 2026-12-19T13:54:38Z

---

The current encoder takes a snapshot, so a guest can immediately overwrite its textures. Direct submission removes that isolation. May I make the Arcade encoder reject a write to storage still owned by VideoToolbox rather than copy or block? I will keep the existing upstream video tests and check early reuse and destruction explicitly.

---

author: @task-29-mac-frame-transfer
created: 2026-12-19T15:04:26Z

---

Can you confirm a fresh idle window on the M4 before the matched native and guest R2/R3 runs? The native ARM64 mGBA build has the guest revision. The shared-use functional streams are not timing samples.

---

author: @task-29-mac-frame-transfer
created: 2026-12-19T22:23:40Z

---

May I build a private, test-only native reference that selects only the mGBA window with ScreenCaptureKit, stops on window loss and uses hardware VideoToolbox? I would first verify whether the existing unmodified transport and probe can preserve matched measurement boundaries. I will not substitute display capture or score a different transport as matched. A fresh unlocked idle window will be needed for timing.

---

author: @task-29-mac-frame-transfer
created: 2026-12-20T04:49:44Z

---

Can we use a dedicated, nonpersonal macOS test login for the stock native stream? This would require approval to capture that isolated display rather than only an application window. Do not capture the personal desktop.

---
<!-- COMMENTS:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
PR #84 reduced Mac encoder delay and enabled direct encoder input. PR #86 removes the additional GPU repack seen with padded capture rows. The M4 package at e292ed3 passed the padded-row regression, video, ownership, crop and modifier checks. The 2314×1504 gameplay replay used direct sampling and 3,234 direct encoder submissions with zero CPU frame copies. All seven checkpoints matched exactly. The user accepted closure based on the functional results. Criterion 2 remains unchecked because the single paired runs do not establish formal R3 throughput. TASK-7 tracks the separate three-sample assessment. The replay does not establish a new latency delta.
<!-- SECTION:FINAL_SUMMARY:END -->
