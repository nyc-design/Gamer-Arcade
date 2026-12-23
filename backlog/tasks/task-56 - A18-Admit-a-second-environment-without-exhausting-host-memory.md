---
id: TASK-56
title: 'A18: Admit a second environment without exhausting host memory'
status: In Progress
assignee:
  - '@task-56-53-session-isolation'
created_date: '2026-12-19T01:12:50Z'
updated_date: '2026-12-23T05:08:18Z'
labels:
  - session
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L173
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 56000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Host-derived sizing for a single environment does not establish safe admission under load.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify low-memory refusal, second-environment admission and long-session cache use.
- [ ] #2 Compare balloon cost in matched runs without host-specific tuning.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Work with TASK-53 on one branch. Resolve private storage ownership first. Serialize launches, measure live host resources at admission and refuse an unsafe second start without resizing the first VM. Keep one verified image. Test on Windows only after implementation. Record outstanding cache and matched balloon measurements separately.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. Host-derived memory sizing and balloon support exist.
<!-- SECTION:NOTES:END -->
