---
id: TASK-37
title: 'S5: Recover pending saves and relaunch after guest crashes'
status: Done
assignee:
  - '@task-37-session-storage'
created_date: '2026-12-19T01:12:33Z'
updated_date: '2026-12-20T07:07:32Z'
labels:
  - storage
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L116
  - https://github.com/nyc-design/Gamer-Arcade/pull/87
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
- [x] #1 On built images confirm crash reporting, bounded stop, pending-save recovery and clean relaunch.
- [x] #2 A launcher returning zero must not hide a crash.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Trace the shared launch, stop, flush and unmount procedures. Reproduce a launcher hiding a child crash and distinguish unrelated crashes and normal stops. Preserve unconfirmed uploads, enforce bounded cleanup and verify recovery and a clean relaunch with a disposable session. Test generated procedures and the built image without touching personal saves.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. [#44](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#guest-crash-recovery-2026-12-17) preserved journal reports and avoided core processing in a Windows comparison.

At fdc0cfa, the M4 ran the generated procedures through the agent with signed mock commands on the g10 image. A wrapper exited zero after its child aborted. The launch command failed with signal 6. Offline flush and unmount refused the pending write. After reconnect, the session flushed one file and unmounted. A second session read the exact save bytes, relaunched cleanly and verified zero-budget eviction. The one-second stop request returned running after 1.64 seconds including command delivery. Cancellation succeeded, shutdown completed and the guard reclaimed the private disk. Changes are in procedures/launch.py, stop.py, flush.py, unmount.py and gamer_lib.py. Local checks passed 21 storage, 49 matrix and 12 image tests.

The shared procedure branch task-37-session-storage is pushed at f90092e. No host-specific runtime changes were made. Final checks passed 25 storage, 49 matrix and 12 image tests. Draft PR #85 occupies the shared slot. The full evidence is in docs/arcade-status.md.

PR #87 merged as bae2b78 on December 20, 2026. Verified the tested branch and procedures on origin/main.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The Linux guest checks the launch journal for hidden crashes and preserves pending saves when uploads fail or the mount state cannot be verified. Signed M4 guest commands detected a child abort under a successful wrapper, kept a save offline and restored it after reconnect. The agent cancelled a nonresponsive launch after a bounded stop. The next session launched cleanly. Production budget delivery and VM snapshot cleanup are separate tasks.
<!-- SECTION:FINAL_SUMMARY:END -->
