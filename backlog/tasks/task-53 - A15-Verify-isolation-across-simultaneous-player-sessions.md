---
id: TASK-53
title: 'A15: Verify isolation across simultaneous player sessions'
status: In Review
assignee:
  - '@task-56-53-session-isolation'
created_date: '2026-12-19T01:12:47Z'
updated_date: '2026-12-23T06:04:32Z'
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
- [x] #1 Verify independent user state, displays, sound, pads and teardown.
- [ ] #2 Reuse A3, A5, A11, A14 and A18.
- [x] #3 Resolve any additional design decisions before implementation.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
The user confirmed that simultaneous sessions belong to the same Gamer account. Use the signed session ID for routing. Keep the VM mapping local to the arcade. Isolate displays, sound, controllers, working files, pairing and teardown. Coordinate per-session shutdown and connection reporting with the Arcade API owner. Reuse A3, A5, A11 and A14 where applicable. Verify on Windows at the end. Cross-account support is out of scope.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Open. Separate sessions, runtime delivery, Linux, browser play and advanced input span multiple components.

Draft PR #101 at aff0aed adds signed session routing to agent/src and procedures, separate stream ports, isolated VM disks and targeted shutdown. The contract, matrix, storage tests and session documentation changed together. Local checks passed. Windows validation is pending. Gamer PR 29 at 7f23f1d still needs per-session boot, connection reporting and shutdown.

On Windows at aff0aed the matching CI agent admitted two simultaneous mGBA sessions. Signed environment commands survived agent restart. The guests used independent mock WebDAV save paths, pairing identities and 1280x720 and 1024x768 displays. Only the selected guest saw the streamed pad and buttons 304/305. Each guest audio monitor had non-silent game output and a distinct dominant test tone. Both clients decoded Opus. A repeated shutdown left the other game moving with sound. This is not a two-physical-controller test or a measurement of client-side audio separation. Reused A3 single endpoint behavior, existing image delivery, controller and pairing paths and A18. A5 and A14 are To Do and A11 remains In Progress, so combined acceptance stays open.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
PR #101 is ready for user review. The tested implementation is aff0aed and dc25c85 adds evidence only. Local suites and all four original agent CI jobs passed. Two Windows trials used one account and separate sessions with clean teardown. Gamer PR 29 still needs lifecycle integration. No Linux concurrency, Mac hardware or general OS claim.
<!-- SECTION:FINAL_SUMMARY:END -->
