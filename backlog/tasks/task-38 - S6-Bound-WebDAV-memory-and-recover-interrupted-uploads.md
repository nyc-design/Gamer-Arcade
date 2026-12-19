---
id: TASK-38
title: 'S6: Bound WebDAV memory and recover interrupted uploads'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:34Z'
labels:
  - storage
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L117
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 38000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Local delayed reads and retries do not establish remote performance or save integrity under real network conditions.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Check a large game on real remote WebDAV under cold and warm reads.
- [ ] #2 Record stalls, memory, interrupted uploads and restored digest.
- [ ] #3 The delayed local mock does not prove remote throughput.
<!-- AC:END -->
