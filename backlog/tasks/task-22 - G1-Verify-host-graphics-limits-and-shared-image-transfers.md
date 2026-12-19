---
id: TASK-22
title: 'G1: Verify host graphics limits and shared image transfers'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:20Z'
updated_date: '2026-12-19T01:12:21Z'
labels:
  - graphics
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L88
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 22000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A supported heap transfer does not establish dedicated texture export. Do not advertise unsupported rendering features.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Determine which limits originate on the host, including wide lines, non-solid fill and the rejected format.
- [ ] #2 Verify correct external-image usage, cross-context transfers and game pictures without misreporting support.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
December 18 handoff: Read gamer-m4-modifier-transfer-evidence. Retain negative controls for legacy and plain-linear refusals, invalid arrays and pixel contents.

Imported from c658f10: Partial. M4 host queries also lacked five guest features. Direct heap sharing preserved pixels across two Vulkan devices. Dedicated texture export failed. The corrected Venus renderer passed cross-context readback on M4.

[M4 OpenGL SPIR-V](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#local-stream-forwarding-and-eden-opengl-2026-12-18) produced all 32 colored layers and continued drawing in one synchronous run. The station stayed banded. Eden issued invalid range and clear calls. Windows WSL retained 2.2 GiB after the build.
<!-- SECTION:NOTES:END -->
