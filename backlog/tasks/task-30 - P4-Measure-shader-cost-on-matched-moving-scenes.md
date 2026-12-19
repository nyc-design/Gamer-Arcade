---
id: TASK-30
title: 'P4: Measure shader cost on matched moving scenes'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:28Z'
labels:
  - performance
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L104
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 30000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Unmatched Windows Dolphin measurements cannot establish the cost of a preset on either API.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Compare identical moving scenes with shaders off, disabled and active.
- [ ] #2 Report per-configuration spread and confirm matched throughput and responsiveness for both APIs.
<!-- AC:END -->
