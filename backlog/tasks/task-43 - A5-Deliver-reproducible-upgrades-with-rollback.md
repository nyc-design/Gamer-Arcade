---
id: TASK-43
title: 'A5: Deliver reproducible upgrades with rollback'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:38Z'
labels:
  - session
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L160
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 43000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Fetching a hashed artifact does not prove update discovery or recovery after a corrupt download.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Publish reproducible runtimes and images, verify upgrade discovery and clean fetch, reject corrupt files and exercise rollback.
<!-- AC:END -->
