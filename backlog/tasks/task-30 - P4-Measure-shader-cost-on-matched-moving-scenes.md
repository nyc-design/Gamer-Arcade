---
id: TASK-30
title: 'P4: Measure shader cost on matched moving scenes'
status: In Progress
assignee:
  - '@task-30-shader-cost'
created_date: '2026-12-19T01:12:28Z'
updated_date: '2026-12-20T18:48:10Z'
labels:
  - performance
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L104
  - https://github.com/nyc-design/Gamer-Arcade/pull/94
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 30000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Unmatched Windows Dolphin measurements cannot establish the cost of a preset on either API.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Compare identical moving scenes with shaders off, disabled and active.
- [ ] #2 Report per-configuration spread and confirm matched throughput and responsiveness for both APIs.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Reuse the verified preset and a repeatable moving scene in the M4 guest. Verify actual API, input sequence, picture, and timing source before scoring. Compare no hook, disabled and enabled with hardware rendering. Report individual results and spread. Separate throughput from responsiveness and native parity. No display stream, Windows or cloud.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Open. Windows Dolphin GL recorded 59.74 plain and 56.09 with either preset in a diagnostic run.

M4, December 20: The Azahar 2127.1 plain OpenGL launch with the limiter and VSync disabled aborted OmacVM before the first timing sample. The host assertion was in IOGPUMetalDeviceShmemPool dealloc during kk_alloc_pool_acquire. No appearance was requested. This is not evidence of a shader slowdown or proof of what triggered the host failure. Preserve the original crash evidence and exclude the launch from the comparison.
<!-- SECTION:NOTES:END -->
