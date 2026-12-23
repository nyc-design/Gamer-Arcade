---
id: TASK-18
title: 'C4: Complete missing emulator packages and firmware checks'
status: In Progress
assignee:
  - '@task-18-packages'
created_date: '2026-12-19T01:12:17Z'
updated_date: '2026-12-23T07:55:59Z'
labels:
  - compatibility
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L84
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
ordinal: 18000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Missing libraries, firmware and incorrect architecture pins can mask real rendering failures. Separate native Rice corruption from guest-specific failures.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify architecture-correct packages and authorized firmware.
- [ ] #2 Compare the corrupted scene from a clean start.
- [ ] #3 Require actual play for E03, E07, E09, E14 and E16, not a substituted emulator.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. [#47](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#shared-application-libraries-2026-12-17) supplied GLU and minizip. Windows Mupen64Plus reached a battle. Rice menu corruption also appeared natively. Citra, PS3 firmware, Vita fonts and ARM fixtures remain incomplete.
<!-- SECTION:NOTES:END -->
