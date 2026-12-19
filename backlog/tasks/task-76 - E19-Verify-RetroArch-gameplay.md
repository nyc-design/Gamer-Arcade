---
id: TASK-76
title: 'E19: Verify RetroArch gameplay'
status: To Do
assignee: []
created_date: '2026-12-19T01:13:10Z'
updated_date: '2026-12-19T01:13:11Z'
labels:
  - workload
dependencies:
  - TASK-23
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L143
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
ordinal: 76000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Use Gambatte and SameBoy 1.0.5 with the same Game Boy ROM. The second core requests XRGB8888 (32-bit pixels). Extract `sameboy_libretro.so` from Debian `libretro-sameboy_1.0.5+ds-1` for the guest architecture and stage it as `Cores/sameboy-1.0.5_libretro.so`. Verify the negotiated format during play.

Apply R4 and the applicable API and performance checks to this workload. Share matching evidence with related tasks. Unrecorded cases are not run.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify Gambatte and SameBoy separately on the same ROM.
- [ ] #2 Meet G3.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. RetroArch demonstrated Pokémon Blue input and saves.
<!-- SECTION:NOTES:END -->
