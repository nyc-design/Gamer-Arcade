---
id: TASK-10
title: 'B1: Verify release identity and clean agent relaunch'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:10Z'
labels:
  - platform
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L68
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 10000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Mixed installed and injected files can make the wrong release appear to pass.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify the running processes and served scripts against one release.
- [ ] #2 Recover from a stale socket, stop within the configured timeout and relaunch cleanly.
<!-- AC:END -->
