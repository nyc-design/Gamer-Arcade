---
id: TASK-23
title: 'G3: Verify RetroArch placement for both pixel formats'
status: Done
assignee:
  - '@task-9-game-shaders'
created_date: '2026-12-19T01:12:21Z'
updated_date: '2026-12-20T08:55:55Z'
labels:
  - graphics
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L90
  - https://github.com/nyc-design/Gamer-Arcade/pull/89
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
modified_files:
  - docs/arcade-status.md
ordinal: 23000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The two cores negotiate different formats. A format log is not a verified presentation API or a shaded picture.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Verify format, placement, scaling and motion on real game pictures for both cores and APIs.
- [x] #2 Confirm resizing, disabling and restoring a preset.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Use the same game with both core formats and both presentation APIs. Exercise the missing resize, disabling, restoration and scanline checks during motion without replaying proven static cases.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. RetroArch negotiated XRGB8888 and RGB565. SameBoy acknowledged both presets on both APIs.

Existing M4 guest with signed 21-recovery3 commands exercised both core formats. XRGB8888 Vulkan showed scanline modulation at 144 cycles before and after resizing and none when disabled. RGB565 OpenGL showed the in-game menu. Keep remaining pictures for comparison and verification without repeating accepted cases.

The M4 g10 guest ran both Gambatte RGB565 and SameBoy XRGB8888 on OpenGL and Vulkan. Each case showed movement, an 800×720 game after resizing to 1280×720, tint only in the upper 800×360, and 144 scanlines that disappeared and returned on command. At 46aae50, the Vulkan RGB565 and OpenGL XRGB8888 controls also recovered correctly from a missing preset. See docs/arcade-status.md at 7dfda6a. Both criteria are verified. The PR slot is occupied.

PR 89 merged at 4949e74. The merge and tested head 7dfda6a are both verified on origin/main.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The M4 captured both RetroArch core formats on both APIs with motion, accurate scaling, clean borders and live scanline transitions. The shared reply fix also rejected a missing preset and accepted the next valid replacement on both tested renderers. See PR 89 and the M4 results at 7dfda6a.
<!-- SECTION:FINAL_SUMMARY:END -->
