---
id: TASK-34
title: 'S2: Recover abandoned VM snapshots without losing active data'
status: In Review
assignee:
  - '@task-34-38-storage-recovery'
created_date: '2026-12-19T01:12:31Z'
updated_date: '2026-12-23T07:14:37Z'
labels:
  - storage
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L113
  - https://github.com/nyc-design/Gamer-Arcade/pull/87
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/292e5ff/testing/storage/test_lifecycle.py#L263-L337
  - https://github.com/nyc-design/Gamer-Arcade/pull/103
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
modified_files:
  - testing/storage/test_lifecycle.py
ordinal: 34000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Interrupted boots can leave large snapshots. Only the identity and pending-write guard may reclaim a disk.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Cancel before and after environment publication, reboot and reclaim only abandoned snapshots.
- [x] #2 Never unlink an active disk.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Check cancellation around environment publication and protection of active or uncertain state. The current named scratch file cleanup is exclusive to Windows. Restrict this block to shared session safety and portable checks. Do not change platform-specific virtualization or claim Windows snapshot verification without a separate authorized host run.

Resume only with an authorized Windows test window in isolated disposable state. Cancel a real boot after QEMU starts but before its environment descriptor is published, then separately after publication. Retry with the detached VM alive and verify no active disk is removed and no duplicate VM starts. After verified exit, reboot and check that only abandoned scratch snapshots are reclaimed, even on repeat. Verify persistent data and pending writes survive. Stop without cleanup if ownership or pending writes are uncertain. Do not repeat the guest save tests as a substitute.

Work from bff25ac in isolated Windows test state. Trace the new session registry through interrupted boot, active retry and shutdown. Fix only demonstrated safety gaps and cover them in the existing storage suite. Keep release artifact handling separate from TASK-43. Check both cancellation points and verify that only abandoned scratch files are reclaimed. Stop on uncertain disk ownership or insufficient space.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. Windows recovered an interrupted snapshot in a private state directory after earlier crashes left 12.2 GB.

Keep guest save recovery, crash handling and eviction policy universal. The host scratch snapshot is distinct from persistent session data. Do not delegate this task or mark host cleanup verified from guest results.

At ee39a41 testing/storage/test_lifecycle.py simulates an interruption after process start before publication, a subsequent boot after the first process is gone, retry after publication, and an unreachable live instance. The tests preserve data and pending state. The guest recovery work did not modify host snapshot handling. A real pre-publication cancellation with a detached process still alive and Windows sharing and reclamation behavior remain unproven. Do not infer snapshot safety from the M4 session tests. The user requested shared logic only. No Windows access was used.

PR #87 merged as bae2b78. The interruption tests are simulated, not proof of real cancellation with a detached VM still alive. Actual snapshot safety remains open.

Handoff on December 20, 2026. The earlier Windows recovery of an interrupted scratch snapshot after 12.2 GB of crash leftovers is real but did not exercise both cancellation points. PR #87 (ee39a41, merged as bae2b78) added portable tests; it did not change host snapshot handling. The simulated retry after the first process was gone preserved the disk and unconfirmed save. A retry after publication reused the descriptor. An unreachable live process prevented a new launch and retained storage. The suite also checks scoped repeatable cleanup and refusal of redirected directories. All 40 storage tests passed on the 292e5ff merge inputs. The later Windows failed-draw shutdown left no snapshot, but that orderly failure is not a cancellation test.

At bff25ac on Windows the signed cancellation immediately before endpoint publication kept QEMU detached. Both boot retry and shutdown refused the PID-only reservation. The private test had to use its own verified guest pin to power off. After publication a retry reused the original VM. Active disks and snapshots survived, an unrelated file stayed in place, and reboot reclaimed a synthetic abandoned scratch file. The test disk was released. Fix the missing recovery path for a guest with an established SSH pin, not by trusting a PID alone.

The change in procedures/boot.py, shutdown.py and vm_slots.py preserves the SSH pin in the pending reservation without exposing it to the agent. Testing covers the signed VM lifecycle and cross-slot rejection. The matrix uses 21-storage4. The contract, guidance, test matrix and evidence log describe the recovery and its limits.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
PR #103 at 10f3744 with evidence at 7190b9d passed 65 storage tests, 52 matrix tests and Windows hardware checks. Signed shutdown after cancellation worked before publication. Retrying either side of publication reused the active guest, disk and snapshot. Reboot preserved the marker and unrelated file. The three-boot test recovered a pending write and package and reclaimed the 22,544,384-byte crash snapshot. Live guests with no SSH pin still block reuse. The board remains In Review pending user merge.
<!-- SECTION:FINAL_SUMMARY:END -->
