---
id: TASK-37
title: 'S5: Recover pending saves and relaunch after guest crashes'
status: In Progress
assignee:
  - '@task-37-session-storage'
created_date: '2026-12-19T01:12:33Z'
updated_date: '2026-12-20T06:03:49Z'
labels:
  - storage
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L116
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 37000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
An AppImage launcher may exit successfully while the guest journal records a crash.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 On built images confirm crash reporting, bounded stop, pending-save recovery and clean relaunch.
- [ ] #2 A launcher returning zero must not hide a crash.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Trace the shared launch, stop, flush and unmount procedures. Reproduce a launcher hiding a child crash and distinguish unrelated crashes and normal stops. Preserve unconfirmed uploads, enforce bounded cleanup and verify recovery and a clean relaunch with a disposable session. Test generated procedures and the built image without touching personal saves.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. [#44](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#guest-crash-recovery-2026-12-17) preserved journal reports and avoided core processing in a Windows comparison.
<!-- SECTION:NOTES:END -->
