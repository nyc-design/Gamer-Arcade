---
id: TASK-29
title: 'P3: Verify Mac frame transfers and matched delivery'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:26Z'
updated_date: '2026-12-19T01:12:27Z'
labels:
  - performance
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L103
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 29000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A CPU-visible heap may be used for upload. Separate copy evidence from timing on the shared Mac.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify actual copy path and frequency, GPU-only frame transfer and synchronized display state.
- [ ] #2 Pass R2 and R3 during real play on an explicitly idle Mac.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Open. Mac showed a roughly 1.4 ms fence wait on a light workload. The Metal heap reader can upload CPU-visible data.
<!-- SECTION:NOTES:END -->
