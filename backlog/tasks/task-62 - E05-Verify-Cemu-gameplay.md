---
id: TASK-62
title: 'E05: Verify Cemu gameplay'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:56Z'
updated_date: '2026-12-19T01:12:57Z'
labels:
  - workload
dependencies:
  - TASK-3
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L129
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
ordinal: 62000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Use the SHA-256 pinned `2a7f632d2` nightly for the ARM64 guest and keep x86-64 `2.6-4` results separate. Verify the recompiler and reach moving Wii U gameplay on each API.

Apply R4 and the applicable API and performance checks to this workload. Share matching evidence with related tasks. Unrecorded cases are not run.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Meet C2 on both architectures.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
December 18 handoff: See C2 and gamer-cemu-windows-registration-2026-12-18. Windows reached avatar selection, not battle.

Imported from c658f10: Open. The [M4 OpenGL trial](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#cemu-controller-profile-2026-12-18) passed the title with a player profile where the [unconfigured trial](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#cemu-streamed-input-2026-12-18) did not. Trainer registration blocked battle verification.
<!-- SECTION:NOTES:END -->
