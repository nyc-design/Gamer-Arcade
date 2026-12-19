---
id: TASK-35
title: 'S3: Verify disk reclamation across hosts and filesystems'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:31Z'
labels:
  - storage
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L114
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 35000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A shrinking guest allocation does not guarantee space is returned on each host filesystem.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Check allocated bytes after repeated boots on additional machines and filesystems.
- [ ] #2 Preserve identity, cached packages and pending writes.
<!-- AC:END -->
