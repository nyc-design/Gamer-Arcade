---
id: TASK-46
title: 'A8: Protect rollback assets during authorized host cleanup'
status: Done
assignee:
  - '@task-46-trial-storage'
created_date: '2026-12-19T01:12:40Z'
updated_date: '2026-12-19T05:06:26Z'
labels:
  - session
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L163
  - https://github.com/nyc-design/Gamer-Arcade/pull/77
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 46000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Trial disks and build processes can occupy resources after shutdown. Approval for forced WSL shutdown was used. Do not repeat it or delete retained disks.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Preserve rollback assets.
- [x] #2 Only tidy confirmed obsolete artifacts with permission.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
The user authorized Windows cleanup and recurrence prevention. Inspect obsolete private trial disks with existing identity, save and cache checks. Remove only verified disposable disks and redundant recordings. Preserve rollback assets, retained trials, evidence, games and persistent state. Inspect Docker use separately. Protect new trial launches with a storage reserve and reclaim only confirmed disposable state after clean shutdown. Validate locally and on Windows without a new game run.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
December 18 handoff: Read gamer-windows-build-recovery-and-firewall and gamer-mac-safe-reclamation-2026-12-18. Preserve private trials. Never suppress firewall notifications or add broad rules.

Imported from c658f10: Partial. Windows Docker builds completed, but [WSL retained memory after export](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#local-stream-forwarding-and-eden-opengl-2026-12-18). [M4 test disks](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#private-trial-storage-2026-12-18) accounted for 65.71 GiB of reclaimed space.

[Private trial cleanup](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#private-trial-storage-2026-12-18) reclaimed 65.71 GiB across 38 test identities. The installed agent was unaffected.

Windows on December 19: With user authorization, removed 58 obsolete mock disks totaling 134.51 GiB. Verified 885 identity and configuration backups and the g9 and g10 image hashes. The original Eden station and both Cemu saves still matched. Kept all 37 other disks and all recordings. Offline inspection found 118.6 GiB allocated to the main Docker disk, which is not a measure of reclaimable cache. Nothing was pruned. Docker, WSL guests and game processes were inactive at handoff. No Mac access.

PR 77 changes testing/matrix/run.py, testing/matrix/test_run.py, AGENTS.md, docs/test-matrix.md and docs/arcade-status.md. At b404d21 all 39 matrix tests passed on Linux. Windows passed 37 and skipped two. Eden preflight was ready with no VM launched. A separate private driver was verified on a synthetic ext4 trial, including negative cases. eb72627 adds the evidence record only.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
PR 77 merged into main at f45f801 on December 19, 2026. Verified the tested branch head is an ancestor of origin/main. Windows reclaimed 134.51 GiB from 58 verified trial disks. The private driver now guards automatic reclamation and the shared matrix requires 32 GiB free. All 39 Linux matrix tests passed. Windows passed 37 and skipped two. Rollback images, saves, recordings and Docker storage were preserved.
<!-- SECTION:FINAL_SUMMARY:END -->
