---
id: TASK-50
title: 'A12: Measure native-size replay recording overhead'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:45Z'
updated_date: '2026-12-19T01:12:45Z'
labels:
  - session
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L167
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 50000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Short recordings do not establish tail latency under repeated saves.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Alternate three ten-minute runs with and without native-size recording per host.
- [ ] #2 Save once a minute.
- [ ] #3 Compare latency percentiles, distinct frames and variability.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Open. [Short replay captures](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/session-tooling.md) worked at stream size. Tail latency remains uncertain.
<!-- SECTION:NOTES:END -->
