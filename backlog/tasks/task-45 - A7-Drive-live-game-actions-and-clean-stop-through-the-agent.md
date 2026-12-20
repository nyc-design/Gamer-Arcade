---
id: TASK-45
title: 'A7: Drive live game actions and clean stop through the agent'
status: In Progress
assignee:
  - '@task-45-session-actions'
created_date: '2026-12-19T01:12:39Z'
updated_date: '2026-12-20T07:41:44Z'
labels:
  - session
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L162
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 45000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A guest capture alone cannot establish that the agent delivered a requested action to the correct session.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Through the agent change mappings and appearance, deliver a shortcut, upload screenshots and replays, and stop a game with a confirmation dialog.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Exercise signed controls on the shared guest. Route a confirmation to the user through the existing shortcut action without guessing a destructive answer. Verify the launch actually exits. Check live pad and appearance changes and the uploaded native-size screenshot and replay.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. Guest captures exist. Complete agent-driven actions are unverified.

At 3404adb, signed pad changes delivered remapped press and release events. The Vulkan shader changed live. Stop reported a new game window and a player-directed shortcut closed it. Both launch and stop reported exit without cancellation. The original recorder reported success for a two-frame HEVC file. Testing a packet container change in the shared image.
<!-- SECTION:NOTES:END -->
