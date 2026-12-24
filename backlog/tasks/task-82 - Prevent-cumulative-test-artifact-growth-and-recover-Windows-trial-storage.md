---
id: TASK-82
title: Prevent cumulative test artifact growth and recover Windows trial storage
status: In Review
assignee:
  - '@task-82-storage'
created_date: '2026-12-24T04:24:45Z'
updated_date: '2026-12-24T05:33:52Z'
labels:
  - storage
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/pull/106
ordinal: 82000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A per-disk free space check allowed repeated private and shared tests to accumulate disks, recordings and builds across runs. Recover verified obsolete artifacts without losing rollback, identities, saves or necessary evidence. Keep host tests paused during recovery.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Verify actual free space before and after guarded Windows recovery and account for protected exceptions.
- [x] #2 Apply one shared host budget and reserve to shared and private trials, including failure and interruption recovery, recording and build cache limits, and before and after allocation reporting.
- [x] #3 Prove repeated trials cannot silently accumulate disposable artifacts, and preserve protected state in regression tests.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Verify obsolete Windows trial artifacts and preserve protected data with a private recovery ledger. Measure actual gains. Enforce shared admission, cleanup, interrupted-run recovery and bounded evidence and artifact caches in the runners and private wrapper. Verify with disposable regression fixtures and check the final inventory.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
The user approved recovery and prevention. Reviewed offline NTFS trial artifacts and verified the actual increase in host free space. Preserved pending work, identity backups, protected data, rollback assets and necessary evidence. The working tree changes cover testing/host_storage.py, testing/matrix, testing/session, testing/storage, docs/test-matrix.md, AGENTS.md and logic reviews. The host-specific ledgers remain private.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
PR 106, revision 8fe2d1f, adds shared admission and completion limits, interrupted-run recovery, private capture cleanup and digest-addressed inputs. It also fixes locked NTFS replacement on unpadded paths. Linux passed 81 storage tests with one Windows-only skip and 53 matrix tests. Windows passed 27 targeted tests, a synthetic scratch run and a private no-launch check with no retained growth. These are wrapper limits, not live quotas. Older drivers require the wrapper. No new game, Docker or Mac test was run.
<!-- SECTION:FINAL_SUMMARY:END -->
