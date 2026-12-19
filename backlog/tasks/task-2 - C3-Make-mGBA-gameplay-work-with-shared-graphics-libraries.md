---
id: TASK-2
title: 'C3: Make mGBA gameplay work with shared graphics libraries'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:05Z'
labels:
  - compatibility
  - mgba
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L83
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
priority: high
ordinal: 2000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The M4 can display a moving intro with isolated guest GL dispatch, but the official stable package and the development build behave differently. A per-application override is not a platform solution. Coordinate G6 and E02.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify context creation and sustained GBA gameplay using the pinned AppImage.
- [ ] #2 Confirm clean exit, correct rendering and shader placement.
- [ ] #3 Verify mapped Start, controlled play, save and fresh reload on M4 and check Windows x86-64.
- [ ] #4 Any production graphics dispatch works across applications without a global library override or a capability cap.
<!-- AC:END -->
