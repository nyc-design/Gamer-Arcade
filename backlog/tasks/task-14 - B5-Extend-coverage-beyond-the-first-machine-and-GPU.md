---
id: TASK-14
title: 'B5: Extend coverage beyond the first machine and GPU'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:15Z'
updated_date: '2026-12-19T01:12:15Z'
labels:
  - platform
  - blocked-at-import
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L72
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 14000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
One host per OS cannot establish portable behavior. Record hardware and access restrictions before reserving machines.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify each supported OS on another machine and GPU vendor where applicable.
- [ ] #2 Include low-memory refusal and the Legion Go.
- [ ] #3 Record any unavailable combination explicitly.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Blocked. Evidence covers one M4 and one Windows Radeon, not a second machine and vendor. No complete Linux lane.
<!-- SECTION:NOTES:END -->
