---
id: TASK-9
title: 'R5: Verify shader placement and cost across game screens'
status: In Progress
assignee:
  - '@task-9-eden-vulkan'
created_date: '2026-12-19T01:12:09Z'
updated_date: '2026-12-20T18:32:02Z'
labels:
  - release
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L52
  - https://github.com/nyc-design/Gamer-Arcade/pull/89
  - https://github.com/nyc-design/Gamer-Arcade/pull/90
  - https://github.com/nyc-design/Gamer-Arcade/pull/92
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/292e5ff/docs/evidence-through-image-19.md#shader-presets-by-emulator
  - https://github.com/nyc-design/Gamer-Arcade/pull/93
  - https://github.com/nyc-design/Gamer-Arcade/pull/94
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
modified_files:
  - AGENTS.md
  - .gitattributes
  - docs/arcade-status.md
  - docs/test-matrix.md
  - docs/session-tooling.md
  - shader-common/presets/gamer-scanline.slang
  - shader-common/presets/gamer-scanline.slangp
  - testing/matrix/run.py
  - testing/matrix/test_run.py
  - testing/opengl-shader/guest-test.sh
ordinal: 9000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A preset acknowledgement does not show which pixels changed. Combine the GL and Vulkan workload evidence without replacing plain gameplay checks.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After plain play works, verify disabled, tint and real scanline transitions on both APIs across all game screens and layouts.
- [ ] #2 Check motion, borders, scaling, rotation and cost against matched plain and native runs.
- [ ] #3 See G3, G4, P4, A17 and A19.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Reuse the placement matrix and subsequent guest evidence. Check only missing transitions, layouts and scanline behavior on the shared M4 guest. Keep unmatched performance open for TASK-30.

Correct a shared live-control failure reproduced on OpenGL and Vulkan. A missing preset returned success and the next valid one returned failure. Pair replies with the settings used for that frame.

Use the M4 guest and the verified libraries merged in PR 89. Check missing Azahar OpenGL and Vulkan layouts with a restored game, and test melonDS OpenGL in separate windows. Verify pixels per screen before and after changing presets and resizing. Fix shared defects only. Do not stream or benchmark.

December 20 continuation from 292e5ff. Reuse existing shader placement and gameplay evidence by workload. Prioritize shared defects with a reproducible player-visible effect. Reuse PR #92 for the output resize issue. Keep missing fixtures and Windows-only checks separate. Use TASK-30 for matched performance only after correctness and idle authorization. No new streaming or benchmarking without approval.

On the M4, recheck the existing memory and disk guards. Use a fresh guest profile and a verified copy of the station save. Check the actual Vulkan renderer, movement, borders and shader transitions in the guest output. Preserve unmodified originals and run the disk guard at teardown. No Windows, display stream, timing test or Eden OpenGL work.

Fix the approved 1:1 scanline defect in a shared WebDAV preset. Limit stripe frequency to one cycle per two output rows but keep source-row frequency for enlarged low-resolution games. Pin both files under a new matrix candidate. Check failed 1920×1080 Eden Vulkan input, OpenGL, lower resolution, resizing and preset switching without a stream or benchmark. Preserve the original control and arbitrary user presets.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: **Open.** Some previews and shader acknowledgements exist. They do not establish placement or performance.

Reused earlier placement results, including M4 mGBA development build 0.11-9234. A shared preset reply fault appeared on both APIs. Fix 46aae50 passed all 23 Rust tests, formatting, Clippy and both release builds. Mac Development became unavailable during the last baseline case. Verify shutdown and run only changed or missing checks when reconnected.

The Mac connection recovered. The first VM shut down and the disk guard passed. Both arm64 libraries from 46aae50 built in the existing guest builder and matched in the new guest. Vulkan returned failure for a missing preset and success for the restored scanline preset.

Branch task-9-game-shaders is pushed at 7dfda6a. The shared 46aae50 reply fix passed on M4 OpenGL and Vulkan. TASK-23 met both criteria. Both stacked melonDS OpenGL screens regained a native 192-cycle pattern after disabling and restoring at two sizes. The M4 mGBA 0.11-9234 placement evidence is in the December 19 TASK-2 section of docs/arcade-status.md. The three guests shut down and their guards reclaimed the disks. No streams or benchmarks ran. Remaining work includes separate windows, rotation, other workloads, blocked DeSmuME and matched cost. Wait for the user to coordinate the PR slot alongside draft 85.

On branch task-9-dual-screens, 93d851b records restored Azahar gameplay on both APIs and both orientations. No changed Vulkan code was needed. The separate-window OpenGL failure is fixed in 8facdf9 and verified on two title pictures at once, not yet with controlled play. Check the Mac guard before resuming. Remaining checks are the separate-window resize, mapped inputs, and the changed hook with both screens together. No display stream or matched cost test ran.

The Mac is released. Branch task-9-dual-screens at 3cc151b records the interactive split-window and combined-window checks and Azahar results. The output resize exposed a separate placement issue. Reducing output size left both floating windows at their original dimensions until the existing left and right actions were reapplied. Shader placement then matched both resized game regions. No performance claims. Coordinate the PR slot with the user while draft 85 is open.

PR 90 merged at 7e468f8 on origin/main. Broader matrix and cost criteria remain open.

Reconciled at 292e5ff. Reuse the December 16 image 19 tint matrix, December 17 corrected profiles, the E02 development build, E06 and E08 layouts, and E19 core checks in the evidence log. E01 SameBoy, E04 Dolphin, E11 Ryujinx, E13 PCSX2 and ARMSX2, E15 PPSSPP, E17 Flycast and E18 ares have placement evidence, not complete gameplay transition or timing coverage. E12 DuckStation has corrected Mac evidence; the later Windows Vulkan black capture is separate TASK-24. E05 Cemu and E10 Eden have partial Windows Vulkan tint evidence, not matched gameplay transitions. Keep E03 plugin differences, E07 missing ARM package, E09 separate Citra, E14 RPCS3 and E16 Vita3K setup gaps separate from shader failures. TASK-30 owns matched timing. Do not repeat passing combinations.

The retained 21-storage2 Mac export has 18 API and workload combinations with both shader states. The five invalid pairs were mGBA OpenGL, both DuckStation APIs and both Eden APIs. Reuse later mGBA development and corrected DuckStation profile evidence. Eden Vulkan in restored gameplay has no matched Mac transition result in that export. Reuse existing M4 station movement and save controls for the missing live preset test; do not restart stock OpenGL work. The Vulkan packed-screen unit regression in 558dcd5 is not evidence about Azahar speed. No guest, stream or benchmark ran in this block.

PR #93 merged at 2625a39 and was verified on origin/main. The approved next case is a guest-only Eden Vulkan shader transition on the M4, separate from TASK-67 on Windows. The pinned package and presets passed runner ee90c9c preflight and the original M4 save matched. The host failed both memory checks before launch. No guest, display stream or benchmark ran. Resume only after idle confirmation and normal memory pressure.

December 20 M4 guest-only E10 check. Runner ee90c9c, 21-recovery3, g10 image 57ff2d7, runtime e292ed3, stock Eden 3726c5790d and the verified Vulkan shader from 46aae50 (a4119770403a). This single-screen case did not exercise PR #93. A new profile loaded a verified copy of the station save. The live process mapped Venus and the shader library, not the software Vulkan driver. At 1920×1080, the upper tint covered every pixel in rows 0–539 and stopped at the midpoint. After two movement inputs, 38% of lower-half pixels changed by over 15 mean RGB levels. Scanline, disable and re-enable succeeded. Active and restored row gains correlated 0.9994 and 0.9993 with the preset at 1080 source rows. At 1:1 the preset gives a broad brightness change rather than distinct lines. A larger guest output is needed to check visible bands and borders. No stream, latency or throughput measurement. Normal stop returned running. Cancellation, library unmount, flush, session unmount, shutdown and guarded disk reclamation succeeded. The original save was unchanged.

Correction on December 20: the owner requires visible scanlines regardless of resolution. The 1920×1080 source on a 1920×1080 output failed the visual check. Increasing output resolution is not a remedy. Reuse the existing gradient as a negative control. Judge distinct lines on the game picture at the original resolution, not the preset status or brightness change.

The shared WebDAV preset at c1f1265 (branch head d3b86bc) fixes the native-size gradient. The M4 verified alternating rows in restored Eden Vulkan and source-aligned cycles in both wide and rotated Azahar OpenGL panels. Both APIs rejected a missing preset and accepted the next valid load. The prior runner ee90c9c, original application builds and isolated profiles kept the negative control comparable. Both applications needed cancellation after stop. Both guards reclaimed the disks. All 50 local matrix tests passed. The 21-scanline1 runner pins both new files. This is not a native timing or stream score. Broader workload and TASK-30 gates remain.

PR #94 merged at 12b9b07 and was verified on origin/main. Reuse the shared preset from c1f1265. TASK-30 owns the separate cost checks.
<!-- SECTION:NOTES:END -->
