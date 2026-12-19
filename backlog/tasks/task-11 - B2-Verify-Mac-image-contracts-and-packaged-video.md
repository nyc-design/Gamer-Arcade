---
id: TASK-11
title: 'B2: Verify Mac image contracts and packaged video'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:11Z'
labels:
  - platform
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L69
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 11000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Conflicting image and synchronization results required proof from the loaded package rather than standalone source builds. This result covers M4 only.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Resolve the disputed image contract without skipping checks.
- [ ] #2 A clean packaged build must pass the upstream image, command, threaded decode and encode suites.
- [ ] #3 Verify the loaded renderer and hardware stream together.
<!-- AC:END -->
