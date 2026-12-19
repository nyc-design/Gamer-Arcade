---
id: TASK-7
title: 'R3: Verify the separate 95% native throughput gates'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:08Z'
updated_date: '2026-12-19T01:13:16Z'
labels:
  - release
  - blocked-at-import
dependencies:
  - TASK-27
  - TASK-28
  - TASK-29
  - TASK-30
  - TASK-31
  - TASK-32
  - TASK-14
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L50
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 7000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A fast local renderer can still deliver too few unique pictures. Require the full paired evidence before certifying performance.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Follow [protocol and scoring](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/test-matrix.md#protocol) on the same hardware, replay, API, resolution, client, codec, quality and network.
- [ ] #2 Alternate lanes.
- [ ] #3 After 30 seconds of warm-up take three 60-second samples per configuration.
- [ ] #4 Each median ratio must reach 95% for local rendering, streamed rendering and distinct received pictures separately.
- [ ] #5 Check normal and uncapped modes, 60 and 165 Hz and highest mutual mode.
- [ ] #6 No averaging failures away.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: **Blocked by P1–P6 and B5.** No accepted matched pair across all required metrics.
<!-- SECTION:NOTES:END -->
