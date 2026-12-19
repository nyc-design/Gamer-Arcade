---
id: TASK-70
title: 'E13: Verify PCSX2 / ARMSX2 gameplay'
status: To Do
assignee: []
created_date: '2026-12-19T01:13:05Z'
updated_date: '2026-12-19T01:13:06Z'
labels:
  - workload
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L137
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
ordinal: 70000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Use the same PS2 save. Separate the x86-64 and arm64 implementations.

Apply R4 and the applicable API and performance checks to this workload. Share matching evidence with related tasks. Unrecorded cases are not run.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Play the same save in PCSX2 and ARMSX2.
- [ ] #2 Record each implementation separately.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Open. PS2 smoke observations and Mac shader acknowledgements exist.
<!-- SECTION:NOTES:END -->
