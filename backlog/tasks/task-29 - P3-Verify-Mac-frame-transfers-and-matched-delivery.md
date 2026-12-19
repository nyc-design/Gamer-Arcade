---
id: TASK-29
title: 'P3: Verify Mac frame transfers and matched delivery'
status: In Progress
assignee:
  - '@task-29-mac-frame-transfer'
created_date: '2026-12-19T01:12:26Z'
updated_date: '2026-12-19T12:27:49Z'
labels:
  - performance
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L103
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 29000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A CPU-visible heap may be used for upload. Separate copy evidence from timing on the shared Mac.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify actual copy path and frequency, GPU-only frame transfer and synchronized display state.
- [ ] #2 Pass R2 and R3 during real play on an explicitly idle Mac.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Inspect the packaged Mac capture, Metal and VideoToolbox path and existing evidence. Verify the selected frame source and display timing on the idle M4 during real play. 2. Identify any CPU frame transfer or avoidable synchronization and fix confirmed shared bottlenecks without changing Punktfunk or adding fallback. 3. Check hardware transfer and compare matched native, guest and distinct received frames under the same conditions. Preserve private evidence and report any unmeasured criteria.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Open. Mac showed a roughly 1.4 ms fence wait on a light workload. The Metal heap reader can upload CPU-visible data.
<!-- SECTION:NOTES:END -->
