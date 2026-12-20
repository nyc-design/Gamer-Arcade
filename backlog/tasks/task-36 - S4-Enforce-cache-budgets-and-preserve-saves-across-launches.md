---
id: TASK-36
title: 'S4: Enforce cache budgets and preserve saves across launches'
status: In Progress
assignee:
  - '@task-37-session-storage'
created_date: '2026-12-19T01:12:32Z'
updated_date: '2026-12-20T06:42:52Z'
labels:
  - storage
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L115
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 36000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A reused active set exceeded the nominal budget. Mutable user data cannot become shared cache data.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify the backend budget, oversize-game behavior, changed hashes, eviction and repeat launch without mutable user data in shared cache.
- [ ] #2 Restore an Azahar save across authorized sessions.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Check the Arcade API budget mapping and guest cache inputs. Enforce the retention budget for immutable packages, protect active packages and keep user data separate. Review the oversized working set policy before implementation. Test cold and warm loads, budget changes, eviction, changed hashes and an authorized Azahar save restore. Distinguish mock from actual backend evidence.

Approved: apply one retained cache limit in the shared Linux environment. Permit temporary excess for active games only with sufficient free space for saves. Reclaim excess after play. Never evict saves or pending uploads.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. Two Windows boots reused the emulator and ROM. A 1 GiB budget retained a 2,131 MiB active set.

[Private trial cleanup](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#private-trial-storage-2026-12-18) reclaimed 65.71 GiB across 38 test identities. The installed agent was unaffected.

At fdc0cfa a signed mock command with store_budget_gb=0 admitted 500,000 bytes while active. A second session verified that no packages remained after unmount. The contract in the backend branch maps cache_budget_gb to store_budget_gb and defines null as the default. Production delivery remains unverified. The changes touch procedures/build.py, cache.py, package_store.py, unmount.py and gamer_lib.py, testing/storage/test_session_storage.py and the matrix candidate and tests.
<!-- SECTION:NOTES:END -->
