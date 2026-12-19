---
id: TASK-28
title: 'P2: Restore distinct picture delivery on Windows'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:25Z'
labels:
  - performance
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L102
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 28000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Previous rendering counts exceeded delivered frames but did not use matched timing intervals. Share the replay and CPU evidence with P5.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Locate losses between presentation and receipt with clean per-process GPU evidence.
- [ ] #2 Restore at least 95% matched delivery without worsening latency, cadence or quality.
<!-- AC:END -->
