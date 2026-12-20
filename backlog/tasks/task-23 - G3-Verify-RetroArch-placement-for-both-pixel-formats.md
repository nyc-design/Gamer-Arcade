---
id: TASK-23
title: 'G3: Verify RetroArch placement for both pixel formats'
status: In Progress
assignee:
  - '@task-9-game-shaders'
created_date: '2026-12-19T01:12:21Z'
updated_date: '2026-12-20T08:32:30Z'
labels:
  - graphics
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L90
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 23000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The two cores negotiate different formats. A format log is not a verified presentation API or a shaded picture.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify format, placement, scaling and motion on real game pictures for both cores and APIs.
- [ ] #2 Confirm resizing, disabling and restoring a preset.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Use the same game with both core formats and both presentation APIs. Exercise the missing resize, disabling, restoration and scanline checks during motion without replaying proven static cases.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. RetroArch negotiated XRGB8888 and RGB565. SameBoy acknowledged both presets on both APIs.

Existing M4 guest with signed 21-recovery3 commands exercised both core formats. XRGB8888 Vulkan showed scanline modulation at 144 cycles before and after resizing and none when disabled. RGB565 OpenGL showed the in-game menu. Keep remaining pictures for comparison and verification without repeating accepted cases.
<!-- SECTION:NOTES:END -->
