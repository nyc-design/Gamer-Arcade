---
id: TASK-46
title: 'A8: Protect rollback assets during authorized host cleanup'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:40Z'
labels:
  - session
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L163
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 46000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Trial disks and build processes can occupy resources after shutdown. Approval for forced WSL shutdown was used. Do not repeat it or delete retained disks.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Preserve rollback assets.
- [ ] #2 Only tidy confirmed obsolete artifacts with permission.
<!-- AC:END -->
