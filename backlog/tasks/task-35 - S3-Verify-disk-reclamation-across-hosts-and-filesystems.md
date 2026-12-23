---
id: TASK-35
title: 'S3: Verify disk reclamation across hosts and filesystems'
status: Done
assignee:
  - '@task-35-ntfs'
created_date: '2026-12-19T01:12:31Z'
updated_date: '2026-12-23T05:01:27Z'
labels:
  - storage
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L114
  - https://github.com/nyc-design/Gamer-Arcade/pull/99
  - https://github.com/nyc-design/Gamer-Arcade/pull/100
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 35000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A shrinking guest allocation does not guarantee space is returned on each host filesystem.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Check allocated bytes after repeated boots on additional machines and filesystems.
- [x] #2 Preserve identity, cached packages and pending writes.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Implement the five approved safeguards in shared host test tooling. Measure host space and disk allocation around trials and cleanup, including failures. Keep failed and retained sessions intact. Recover offline test disks only by explicit request with full byte verification and atomic replacement. Restrict Docker retention to disposable Gamer builds, and report physical VM memory separately from the configured limit. Exercise local disposable fixtures, failure paths and existing suites. Do not run new guest trials or claim additional machine coverage.

Use the authorized Windows PC for a native NTFS run at 7e51e01. Exercise the prepared mock and repeated VM boots, verify interrupted state and actual free space recovered, and use only fresh disposable fixtures. Preserve the existing disks and stop below 32 GiB.

Correct NTFS atomic replacement under the existing exclusive handle. Add checks of a hashed package and unsent test data across boot and interruption, then verify the final allocation and identity backup.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. `21-storage2` reclaimed a 16 MiB range on Windows and about 128 MiB per clean shutdown on both hosts.

[Private trial cleanup](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#private-trial-storage-2026-12-18) reclaimed 65.71 GiB across 38 test identities. The installed agent was unaffected.

The approved prevention changes are on task-35-storage-accounting at e6a9783. Code revision 8430183 updates testing/host_storage.py, testing/matrix, testing/session and testing/storage. The workflow and results are in AGENTS.md, docs/test-matrix.md, image/README.md and docs/arcade-status.md. Failed runs now retain the disk and mock data. Recovery compares all bytes before atomic replacement. Docker cleanup requires explicit opt-in and reports actual free space separately from capacity and memory. Linux returned 16,760,832 bytes on a disposable disk with identical logical content. All 128 local tests passed along with V-NOC and diff checks. Docker preview was empty and a failed wrapped command returned 7. No live cleanup or guest boots were run. Still needed: native host checks of locks, replacement, memory and actual free space across repeated boots on additional filesystems. Check real identity, cached packages and pending writes there. No new hardware use, Docker restart, paid work or PR without authorization. The branch is pushed and waiting for PR approval.

The user approved opening and merging PR #99. The PR covers the safeguards, not the additional host verification criteria.

PR #99 merged at 7e51e01 and was verified on origin/main. GitHub reported no applicable checks or review threads. The 128 local tests and Linux recovery result apply to this merge. The additional native host and filesystem checks remain outstanding. Resume from origin/main, not the merged feature worktree.

Windows NTFS at 7e51e01 exposed access denied during replacement with an open original. The original was preserved. A path guard test also depended on the temporary directory location.

Windows verification and fixes are pushed to task-35-ntfs at bf9c7ab. The Windows run at e60c4de passed three boots, including interrupted shutdown, on NTFS with the verified g11 image, renderer 52fe127 and a process-local driver. Both image 21 starts failed. Clean shutdown shrank allocation by 134,479,872 and 134,348,800 bytes. Both restarts preserved enrollment, package hash and synthetic pending save with dirty marker. Cleanup returned all 206,962,688 remaining disk bytes, and both identity backups matched. No live test processes remain. At e01f0d3, 16 Windows and 56 Linux tests passed. Both failed 8 GiB disks were compacted without losing logical contents. One replacement did not show an immediate host gain and was correctly flagged. A separate 301-range NTFS fixture passed full SHA-256 and recovered host space. Linux ext4 recovered 33,538,048 bytes offline with matching hashes. See testing/storage/recover.py, test_host_storage.py, verify_vm.py, docs/test-matrix.md, docs/arcade-status.md and AGENTS.md. The Windows assignment is verified. Criterion 1 calls for additional machines and filesystems. Only Windows had new repeated boots, not Linux or a second new machine. Await user decision on coverage and PR approval.

PR #100 merged as ad2862e. The merge and tested branch were verified on origin/main. There were no GitHub checks or unresolved reviews. Closed with user approval of the documented coverage.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
PR #99 introduced host accounting, guarded cleanup and explicit recovery. PR #100 fixes NTFS replacement and sparse copying and checks package, pending write and identity preservation across an interrupted VM boot. All three Windows boots passed with g11 and renderer 52fe127. The Linux ext4 and Windows NTFS fixtures matched by SHA-256. The user accepted current coverage for closure on December 23, 2026. The remaining part of criterion 1, repeated boots on further machines and filesystems, is waived rather than passed. Image 21 startup is not a pass.
<!-- SECTION:FINAL_SUMMARY:END -->
