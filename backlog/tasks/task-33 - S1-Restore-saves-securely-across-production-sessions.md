---
id: TASK-33
title: 'S1: Restore saves securely across production sessions'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:30Z'
labels:
  - storage
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L112
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 33000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Mock saves do not prove account isolation, reconnect behavior or authorized production recovery.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify production launch, actual input and sound, save flush and a fresh authorized restore.
- [ ] #2 Prove account separation, restart, reconnect and simultaneous session isolation.
<!-- AC:END -->
