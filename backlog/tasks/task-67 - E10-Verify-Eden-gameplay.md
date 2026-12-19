---
id: TASK-67
title: 'E10: Verify Eden gameplay'
status: To Do
assignee: []
created_date: '2026-12-19T01:13:01Z'
updated_date: '2026-12-19T01:13:02Z'
labels:
  - workload
dependencies:
  - TASK-1
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L134
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
ordinal: 67000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Use the SHA-256 pinned `3726c5790d` standard GCC AppImage for each guest architecture. Play Pokémon Legends Z-A, save and resume in a fresh session. Keep v0.2.1 measurements separate.

Apply R4 and the applicable API and performance checks to this workload. Share matching evidence with related tasks. Unrecorded cases are not run.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Meet C1 on both APIs without bundled-library workarounds.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
December 18 handoff: See C1 and gamer-eden-zero-height-composite-2026-12-18. Preserve the station save and distinguish shader input from G2 hardware admission.

Imported from c658f10: Partial. Eden Vulkan restored the station on both hosts. [OpenGL SPIR-V still showed bands](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#local-stream-forwarding-and-eden-opengl-2026-12-18) on M4 even when drawing continued.

[M4 OpenGL SPIR-V](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#local-stream-forwarding-and-eden-opengl-2026-12-18) produced all 32 colored layers and continued drawing in one synchronous run. The station stayed banded. Eden issued invalid range and clear calls. Windows WSL retained 2.2 GiB after the build.
<!-- SECTION:NOTES:END -->
