---
id: TASK-17
title: 'B8: Make Windows tint capture reliable at the existing timeout'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:17Z'
updated_date: '2026-12-19T01:12:17Z'
labels:
  - platform
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L75
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 17000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A missing capture can be a harness failure rather than a black game picture.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Reproduce the affected cases with the established timeout.
- [ ] #2 Require complete captures or identify and correct the failed action.
- [ ] #3 Never score a missing image.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. Four Windows tint cases captured on retry. The runner reports the failing action and probe state.
<!-- SECTION:NOTES:END -->
