---
id: TASK-37
title: 'S5: Recover pending saves and relaunch after guest crashes'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:33Z'
labels:
  - storage
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L116
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 37000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
An AppImage launcher may exit successfully while the guest journal records a crash.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 On built images confirm crash reporting, bounded stop, pending-save recovery and clean relaunch.
- [ ] #2 A launcher returning zero must not hide a crash.
<!-- AC:END -->
