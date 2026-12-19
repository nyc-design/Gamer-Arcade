---
id: TASK-6
title: 'R2: Prove GPU-only capture through hardware encode'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:07Z'
labels:
  - release
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L49
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 6000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Moving HEVC alone does not exclude a CPU upload between the application and the encoder.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify hardware rendering and vendor-neutral hardware encoding with moving content.
- [ ] #2 Confirm GPU-backed transfers, no CPU frame upload or software fallback, no AMF and unmodified Punktfunk.
- [ ] #3 Reject unsupported configurations with a reason.
<!-- AC:END -->
