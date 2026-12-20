---
id: TASK-34
title: 'S2: Recover abandoned VM snapshots without losing active data'
status: In Progress
assignee:
  - '@task-37-session-storage'
created_date: '2026-12-19T01:12:31Z'
updated_date: '2026-12-20T07:07:33Z'
labels:
  - storage
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L113
  - https://github.com/nyc-design/Gamer-Arcade/pull/87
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

At ee39a41 testing/storage/test_lifecycle.py simulates an interruption after process start before publication, a subsequent boot after the first process is gone, retry after publication, and an unreachable live instance. The tests preserve data and pending state. The guest recovery work did not modify host snapshot handling. A real pre-publication cancellation with a detached process still alive and Windows sharing and reclamation behavior remain unproven. Do not infer snapshot safety from the M4 session tests. The user requested shared logic only. No Windows access was used.

PR #87 merged as bae2b78. The interruption tests are simulated, not proof of real cancellation with a detached VM still alive. Actual snapshot safety remains open.
<!-- SECTION:NOTES:END -->
