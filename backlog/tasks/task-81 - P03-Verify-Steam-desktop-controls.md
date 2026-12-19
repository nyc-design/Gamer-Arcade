---
id: TASK-81
title: 'P03: Verify Steam desktop controls'
status: To Do
assignee: []
created_date: '2026-12-19T01:13:15Z'
labels:
  - control
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L148
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
ordinal: 81000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Use `fast --only steam-libs` for offline 32-bit linkage. Check actual desktop startup and hardware output separately.

This is a diagnostic control, not a game score.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify desktop startup separately from linkage and real 32-bit hardware output under C5.
<!-- AC:END -->
