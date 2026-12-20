---
id: TASK-57
title: 'A19: Verify the visible Vulkan game region under shaders'
status: In Progress
assignee:
  - '@task-9-game-shaders'
created_date: '2026-12-19T01:12:51Z'
updated_date: '2026-12-20T08:04:07Z'
labels:
  - session
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L174
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 57000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A presentation surface may contain controls or unused borders outside the actual game picture.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Meet R5 on each Vulkan workload and layout.
- [ ] #2 Confirm the shown region rather than just the presentation surface.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Check the visible Vulkan game region through shader changes, not just the control reply. Reuse existing placements. Fix any shared defects and keep coverage limitations explicit.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. Vulkan shader acknowledgements exist, not full picture proof.
<!-- SECTION:NOTES:END -->
