---
id: TASK-82
title: Prevent cumulative test artifact growth and recover Windows trial storage
status: To Do
assignee: []
created_date: '2026-12-24T04:24:45Z'
labels:
  - storage
dependencies: []
ordinal: 82000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A per-disk free space check allowed repeated private and shared tests to accumulate disks, recordings and builds across runs. Recover verified obsolete artifacts without losing rollback, identities, saves or necessary evidence. Keep host tests paused during recovery.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify actual free space before and after guarded Windows recovery and account for protected exceptions.
- [ ] #2 Apply one shared host budget and reserve to shared and private trials, including failure and interruption recovery, recording and build cache limits, and before and after allocation reporting.
- [ ] #3 Prove repeated trials cannot silently accumulate disposable artifacts, and preserve protected state in regression tests.
<!-- AC:END -->
