---
id: TASK-57
title: 'A19: Verify the visible Vulkan game region under shaders'
status: In Progress
assignee:
  - '@task-9-eden-vulkan'
created_date: '2026-12-19T01:12:51Z'
updated_date: '2026-12-20T18:32:03Z'
labels:
  - session
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L174
  - https://github.com/nyc-design/Gamer-Arcade/pull/89
  - https://github.com/nyc-design/Gamer-Arcade/pull/90
  - https://github.com/nyc-design/Gamer-Arcade/pull/92
  - https://github.com/nyc-design/Gamer-Arcade/pull/93
  - https://github.com/nyc-design/Gamer-Arcade/pull/94
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
modified_files:
  - vulkan-shader/src/lib.rs
  - shader-common/src/control.rs
  - docs/vulkan-shader.md
  - docs/arcade-status.md
  - vulkan-shader/src/track.rs
  - vulkan-shader/src/probe.rs
  - shader-common/presets/gamer-scanline.slang
  - shader-common/presets/gamer-scanline.slangp
ordinal: 57000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A presentation surface may contain controls or unused borders outside the actual game picture.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Meet R5 on each Vulkan workload and layout.
- [x] #2 Confirm the shown region rather than just the presentation surface.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Check the visible Vulkan game region through shader changes, not just the control reply. Reuse existing placements. Fix any shared defects and keep coverage limitations explicit.

Use the M4 guest and the verified libraries merged in PR 89. Check missing Azahar OpenGL and Vulkan layouts with a restored game, and test melonDS OpenGL in separate windows. Verify pixels per screen before and after changing presets and resizing. Fix shared defects only. Do not stream or benchmark.

December 20 continuation from 292e5ff. Reuse existing shader placement and gameplay evidence by workload. Prioritize shared defects with a reproducible player-visible effect. Reuse PR #92 for the output resize issue. Keep missing fixtures and Windows-only checks separate. Use TASK-30 for matched performance only after correctness and idle authorization. No new streaming or benchmarking without approval.

Reproduce the Vulkan measurement loop with a packed two-screen texture where the first area is hidden. Advance to the next area independently of whether the last measurement yielded pixels. Preserve rotation handling, previously measured regions and the single-screen path. Verify by an isolated Rust regression without retesting separate-texture layouts.

Fix the approved 1:1 scanline defect in a shared WebDAV preset. Limit stripe frequency to one cycle per two output rows but keep source-row frequency for enlarged low-resolution games. Pin both files under a new matrix candidate. Check failed 1920×1080 Eden Vulkan input, OpenGL, lower resolution, resizing and preset switching without a stream or benchmark. Preserve the original control and arbitrary user presets.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. Vulkan shader acknowledgements exist, not full picture proof.

M4 RGB565 Vulkan reproduced the same incorrect preset replies as OpenGL. The shared fix at 46aae50 passed the Linux release build, Clippy and tests. Hardware confirmation and wider picture coverage remain open.

On M4 with the new arm64 pair, the signed Vulkan change failed for the missing file and the first valid replacement succeeded. The game menu also remained visible under preset changes after a resize.

RetroArch Vulkan shaded only x=240–1039, y=0–359 at 1280×720 on both core formats. No border pixels were tinted. With 46aae50 the same region was confirmed on Gambatte after recovering from a failed load. The restored preset produced 144 cycles and the disabled control produced none. This proves the visible region for the tested cases, not all R5 layouts.

M4 4949e74 Azahar Vulkan restored the complete save and responded to movement. In the large-screen layout both panels showed 240 scanline cycles. Rotating the layout gave 400 and 320. Both orientations showed tint only at the top of each panel with black borders, and scanlines disappeared while disabled and returned on restore. The status bar showed some 95–97% speed samples. These captures do not prove performance or responsiveness.

PR 90 merged at 7e468f8 on origin/main. Broader matrix and cost criteria remain open.

TASK-57 at 558dcd5 on task-9-shader-gaps (documentation head 7da96af): a hidden first screen in a packed texture kept the second screen at 256×192 instead of its shown 800×600. The regression failed before the scheduling change. The layer now advances independent of measurement success. All nine release tests, format, release Clippy and build passed in the Linux workspace. This is a tracker regression, not a hardware result. Azahar uses separate Vulkan pictures; melonDS uses OpenGL. Retained 21-storage2 tint captures showed upper-half bands on E04, E11, E13, E15 and E17 Vulkan. Do not repeat these tint checks. Remaining work includes actual gameplay transitions, the distinct Windows DuckStation case and matched cost.

PR #93 merged at 2625a39 and was verified on origin/main. The approved next case is a guest-only Eden Vulkan shader transition on the M4, separate from TASK-67 on Windows. The pinned package and presets passed runner ee90c9c preflight and the original M4 save matched. The host failed both memory checks before launch. No guest, display stream or benchmark ran. Resume only after idle confirmation and normal memory pressure.

December 20 M4 guest-only E10 check. Runner ee90c9c, 21-recovery3, g10 image 57ff2d7, runtime e292ed3, stock Eden 3726c5790d and the verified Vulkan shader from 46aae50 (a4119770403a). This single-screen case did not exercise PR #93. A new profile loaded a verified copy of the station save. The live process mapped Venus and the shader library, not the software Vulkan driver. At 1920×1080, the upper tint covered every pixel in rows 0–539 and stopped at the midpoint. After two movement inputs, 38% of lower-half pixels changed by over 15 mean RGB levels. Scanline, disable and re-enable succeeded. Active and restored row gains correlated 0.9994 and 0.9993 with the preset at 1080 source rows. At 1:1 the preset gives a broad brightness change rather than distinct lines. A larger guest output is needed to check visible bands and borders. No stream, latency or throughput measurement. Normal stop returned running. Cancellation, library unmount, flush, session unmount, shutdown and guarded disk reclamation succeeded. The original save was unchanged.

Correction on December 20: the owner requires visible scanlines regardless of resolution. The 1920×1080 source on a 1920×1080 output failed the visual check. Increasing output resolution is not a remedy. Reuse the existing gradient as a negative control. Judge distinct lines on the game picture at the original resolution, not the preset status or brightness change.

The M4 Eden Vulkan 1:1 regression now passes at c1f1265. All 540 pairs in the 1080p station scene alternated on load, restore and movement. Gains were 1.00 and 0.75, compared to equal means with the effect disabled. At 1280×800 all 360 pairs alternated in the 720-row picture and both 40-row borders stayed black. See TASK-9. No timing or streaming result.

PR #94 merged at 12b9b07 and was verified on origin/main. Reuse the shared preset from c1f1265. TASK-30 owns the separate cost checks.
<!-- SECTION:NOTES:END -->
