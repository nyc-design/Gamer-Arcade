---
id: TASK-6
title: 'R2: Prove GPU-only capture through hardware encode'
status: In Progress
assignee:
  - '@task-6-windows-frame-transfer'
created_date: '2026-12-19T01:12:07Z'
updated_date: '2026-12-19T13:18:28Z'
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

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Trace Windows capture buffers from guest export through host import, conversion and hardware encoder input. Verify frame transfers independently of encoder selection. Remove redundant transfers where shared backing is supported and reject unsupported paths rather than uploading frames. Use focused controls and a moving game on the Windows host. Do not run benchmarks. Mac work remains with TASK-29.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: **Open.** Direct Wayland capture and moving hardware HEVC passed on M4 and Windows. Intermediate CPU copies are not excluded. Linux hardware encoding is unverified.

[Windows game capture](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#windows-game-capture-2026-12-18) and the [M4 package](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#mac-package-and-stream-2026-12-18) showed direct capture and moving hardware HEVC.
<!-- SECTION:NOTES:END -->
