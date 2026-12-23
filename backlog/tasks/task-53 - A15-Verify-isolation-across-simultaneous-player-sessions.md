---
id: TASK-53
title: 'A15: Verify isolation across simultaneous player sessions'
status: In Progress
assignee:
  - '@task-56-53-session-isolation'
created_date: '2026-12-19T01:12:47Z'
updated_date: '2026-12-23T05:47:41Z'
labels:
  - session
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L170
  - https://github.com/nyc-design/Gamer-Arcade/pull/101
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 53000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The environment, delivery path, network and input stack must keep different players separate.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify independent user state, displays, sound, pads and teardown.
- [ ] #2 Reuse A3, A5, A11, A14 and A18.
- [ ] #3 Resolve any additional design decisions before implementation.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
The user confirmed that simultaneous sessions belong to the same Gamer account. Use the signed session ID for routing. Keep the VM mapping local to the arcade. Isolate displays, sound, controllers, working files, pairing and teardown. Coordinate per-session shutdown and connection reporting with the Arcade API owner. Reuse A3, A5, A11 and A14 where applicable. Verify on Windows at the end. Cross-account support is out of scope.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Open. Separate sessions, runtime delivery, Linux, browser play and advanced input span multiple components.

Draft PR #101 at aff0aed adds signed session routing to agent/src and procedures, separate stream ports, isolated VM disks and targeted shutdown. The contract, matrix, storage tests and session documentation changed together. Local checks passed. Windows validation is pending. Gamer PR 29 at 7f23f1d still needs per-session boot, connection reporting and shutdown.
<!-- SECTION:NOTES:END -->
