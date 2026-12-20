---
id: TASK-9
title: 'R5: Verify shader placement and cost across game screens'
status: In Progress
assignee:
  - '@task-9-game-shaders'
created_date: '2026-12-19T01:12:09Z'
updated_date: '2026-12-20T08:15:26Z'
labels:
  - release
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L52
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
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
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: **Open.** Some previews and shader acknowledgements exist. They do not establish placement or performance.
<!-- SECTION:NOTES:END -->
