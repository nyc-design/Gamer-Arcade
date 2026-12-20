---
id: TASK-55
title: 'A17: Apply shaders to the actual OpenGL game texture'
status: In Progress
assignee:
  - '@task-9-game-shaders'
created_date: '2026-12-19T01:12:49Z'
updated_date: '2026-12-20T08:04:07Z'
labels:
  - session
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L172
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 55000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The hook can acknowledge a preset while modifying the wrong region of a window.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Meet R5 on each GL workload with the actual game texture, correct screen placement and measured cost.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Follow OpenGL picture selection and resize handling through the real texture. Reuse successful tint checks, including the mGBA development build. Fix shared defects and verify changed paths.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. The OpenGL hook worked in selected cases.
<!-- SECTION:NOTES:END -->
