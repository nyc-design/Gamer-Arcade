---
id: TASK-57
title: 'A19: Verify the visible Vulkan game region under shaders'
status: In Progress
assignee:
  - '@task-9-dual-screens'
created_date: '2026-12-19T01:12:51Z'
updated_date: '2026-12-20T08:58:24Z'
labels:
  - session
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L174
  - https://github.com/nyc-design/Gamer-Arcade/pull/89
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
modified_files:
  - vulkan-shader/src/lib.rs
  - shader-common/src/control.rs
  - docs/vulkan-shader.md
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
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. Vulkan shader acknowledgements exist, not full picture proof.

M4 RGB565 Vulkan reproduced the same incorrect preset replies as OpenGL. The shared fix at 46aae50 passed the Linux release build, Clippy and tests. Hardware confirmation and wider picture coverage remain open.

On M4 with the new arm64 pair, the signed Vulkan change failed for the missing file and the first valid replacement succeeded. The game menu also remained visible under preset changes after a resize.

RetroArch Vulkan shaded only x=240–1039, y=0–359 at 1280×720 on both core formats. No border pixels were tinted. With 46aae50 the same region was confirmed on Gambatte after recovering from a failed load. The restored preset produced 144 cycles and the disabled control produced none. This proves the visible region for the tested cases, not all R5 layouts.
<!-- SECTION:NOTES:END -->
