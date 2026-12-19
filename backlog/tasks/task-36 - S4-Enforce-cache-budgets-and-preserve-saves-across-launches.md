---
id: TASK-36
title: 'S4: Enforce cache budgets and preserve saves across launches'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:32Z'
labels:
  - storage
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L115
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 36000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A reused active set exceeded the nominal budget. Mutable user data cannot become shared cache data.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify the backend budget, oversize-game behavior, changed hashes, eviction and repeat launch without mutable user data in shared cache.
- [ ] #2 Restore an Azahar save across authorized sessions.
<!-- AC:END -->
