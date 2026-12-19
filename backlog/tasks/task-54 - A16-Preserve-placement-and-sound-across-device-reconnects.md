---
id: TASK-54
title: 'A16: Preserve placement and sound across device reconnects'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:48Z'
labels:
  - session
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L171
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 54000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Headless placement checks can miss a window that is off the visible output after a real disconnect.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Use two real devices with multi-window games.
- [ ] #2 Check launch before connect, placement, disconnect, reconnect, sound and clean stop.
<!-- AC:END -->
