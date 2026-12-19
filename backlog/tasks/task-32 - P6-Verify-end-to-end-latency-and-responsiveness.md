---
id: TASK-32
title: 'P6: Verify end-to-end latency and responsiveness'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:29Z'
updated_date: '2026-12-19T01:12:30Z'
labels:
  - performance
  - blocked-at-import
dependencies:
  - TASK-27
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L106
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 32000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Encoder time omits capture, delivery and player response. Use the synchronized endpoints from P1.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Compare p50 and p95 latency at matched endpoints, jitter, drops, repeats, audio sync and picture quality.
- [ ] #2 Check input-to-display response in play with the user.
- [ ] #3 Encoder-only time cannot pass this row.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Blocked by P1. No comparable end-to-end latency or perceptual result.
<!-- SECTION:NOTES:END -->
