---
id: TASK-33
title: 'S1: Restore saves securely across production sessions'
status: In Progress
assignee:
  - '@task-33-production-saves'
created_date: '2026-12-19T01:12:30Z'
updated_date: '2026-12-23T07:48:43Z'
labels:
  - storage
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L112
  - https://github.com/nyc-design/Gamer/pull/29
  - https://github.com/nyc-design/Gamer/pull/30
  - https://github.com/nyc-design/Gamer-Arcade/pull/101
  - https://github.com/nyc-design/Gamer-Arcade/pull/103
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 33000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Mock saves do not prove account isolation, reconnect behavior or authorized production recovery.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify production launch, actual input and sound, save flush and a fresh authorized restore.
- [ ] #2 Prove account separation, restart, reconnect and simultaneous session isolation.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Trace production launch, save checkout, session-scoped WebDAV, confirmed upload, finalization and fresh restore against the Arcade and Saves APIs. Check agent restart and reconnect and protect the save tree across simultaneous sessions on one account. Verify account separation at the backend boundary, not by sharing an arcade between accounts. Reuse prior mock evidence only for component checks. Keep live production data and other owners’ branches untouched. Stop if a required backend or authorized integration environment is unavailable.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. Mock sessions restored Pokémon Blue and Pokémon Legends Z-A from real saves on both VM hosts.

Production verification is blocked as of December 23, 2026. Gamer main at 81f4dbd declares no session or save endpoints. In Gamer PR #29 at 7f23f1d, start_session calls store_new_session and queue_start_commands, but both and advance_session still raise NotImplementedError in app/services/sessions/session_methods.py. Gamer PR #30 at c829a1d returns HTTP 501 for check_out_save_slot, add_save_version and release_save_slot in app/api/saves_route.py. The backend copy of flush.py also lacks the open-save check from Gamer-Arcade PR #103. The backend owner needs to align the signed procedures with #101 and #103 before finalizing saves. Neither service branch was modified. Use an authorized test environment with both services when available. Prior mock restore, isolation and interruption results at f2009ce are component evidence only. Do not repeat those as production checks. No hardware reserved and no account or save data accessed.
<!-- SECTION:NOTES:END -->
