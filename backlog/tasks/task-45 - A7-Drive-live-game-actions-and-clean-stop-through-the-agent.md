---
id: TASK-45
title: 'A7: Drive live game actions and clean stop through the agent'
status: Done
assignee:
  - '@task-45-session-actions'
created_date: '2026-12-19T01:12:39Z'
updated_date: '2026-12-20T07:59:38Z'
labels:
  - session
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L162
  - https://github.com/nyc-design/Gamer-Arcade/pull/88
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
modified_files:
  - procedures/action.py
  - procedures/stop.py
  - procedures/apply.py
  - procedures/gamer_lib.py
  - image/rootfs/usr/lib/gamer/gamer-replay
  - testing/image/test_replay.py
  - testing/storage/test_session_storage.py
  - docs/session-tooling.md
  - docs/arcade-status.md
  - AGENTS.md
ordinal: 45000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A guest capture alone cannot establish that the agent delivered a requested action to the correct session.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Through the agent change mappings and appearance, deliver a shortcut, upload screenshots and replays, and stop a game with a confirmation dialog.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Exercise signed controls on the shared guest. Route a confirmation to the user through the existing shortcut action without guessing a destructive answer. Verify the launch actually exits. Check live pad and appearance changes and the uploaded native-size screenshot and replay.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. Guest captures exist. Complete agent-driven actions are unverified.

At 3404adb, signed pad changes delivered remapped press and release events. The Vulkan shader changed live. Stop reported a new game window and a player-directed shortcut closed it. Both launch and stop reported exit without cancellation. The original recorder reported success for a two-frame HEVC file. Testing a packet container change in the shared image.

Branch task-45-session-actions is pushed at 991b253. The signed calls used 3404adb with the exact 1425796 replay wrapper temporarily bound in a g10 guest. Both 1600x1000 HEVC uploads decoded to the end. An eight-second setting gave 7.97 and 9.93 seconds. Stop and launch both exited normally with a directed response within the default stop deadline. All 94 local tests and V-NOC passed. The Mac is released. No rebuilt image or live client was tested. Waiting on the shared PR slot with draft #85.

Merged through PR #88 and verified on origin/main at ee90c9c.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
PR #88 adds explicit interaction with quit windows, confirmed shader controls and complete hardware replay uploads. Signed M4 trials at 3404adb with the recorder from 1425796 verified both normal exits, mapping, appearance, screenshots and two full HEVC decodes. Clip durations depend on keyframes.
<!-- SECTION:FINAL_SUMMARY:END -->
