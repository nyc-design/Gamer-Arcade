---
id: TASK-34
title: 'S2: Recover abandoned VM snapshots without losing active data'
status: In Progress
assignee:
  - '@task-37-session-storage'
created_date: '2026-12-19T01:12:31Z'
updated_date: '2026-12-20T06:07:09Z'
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

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Check cancellation around environment publication and protection of active or uncertain state. The current named scratch file cleanup is exclusive to Windows. Restrict this block to shared session safety and portable checks. Do not change platform-specific virtualization or claim Windows snapshot verification without a separate authorized host run.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. Windows recovered an interrupted snapshot in a private state directory after earlier crashes left 12.2 GB.

Keep guest save recovery, crash handling and eviction policy universal. The host scratch snapshot is distinct from persistent session data. Do not delegate this task or mark host cleanup verified from guest results.
<!-- SECTION:NOTES:END -->
