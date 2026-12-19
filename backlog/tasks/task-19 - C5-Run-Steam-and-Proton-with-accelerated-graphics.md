---
id: TASK-19
title: 'C5: Run Steam and Proton with accelerated graphics'
status: In Progress
assignee:
  - '@task-19-steam-proton'
created_date: '2026-12-19T01:12:18Z'
updated_date: '2026-12-19T07:14:29Z'
labels:
  - compatibility
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L85
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
ordinal: 19000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Working ELF32 controls do not prove that the desktop, translation layer and game can start together. Keep G01, G02 and P03 evidence distinct.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Exercise Steam desktop, Proton and G01 with hardware rendering, streaming and save restoration.
- [ ] #2 Verify ARM execution separately.
- [ ] #3 G02 requires an authorized isolated fixture.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. Both [g9 images](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#multilib-build-and-graphics-checks) built. Windows [ELF32 OpenGL and Vulkan rendered correctly](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#matched-windows-vulkan-output). No ARM x86 execution or installed Digimon fixture.

[Windows ELF32 hardware OpenGL and Vulkan output passed](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#matched-windows-vulkan-output). The image includes the matched drivers from #48.
<!-- SECTION:NOTES:END -->
