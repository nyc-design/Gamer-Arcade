---
id: TASK-34
title: 'S2: Recover abandoned VM snapshots without losing active data'
status: In Progress
assignee:
  - '@task-37-session-storage'
created_date: '2026-12-19T01:12:31Z'
updated_date: '2026-12-20T06:01:02Z'
labels:
  - storage
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L113
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 34000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Interrupted boots can leave large snapshots. Only the identity and pending-write guard may reclaim a disk.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Cancel before and after environment publication, reboot and reclaim only abandoned snapshots.
- [ ] #2 Never unlink an active disk.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. Windows recovered an interrupted snapshot in a private state directory after earlier crashes left 12.2 GB.
<!-- SECTION:NOTES:END -->
