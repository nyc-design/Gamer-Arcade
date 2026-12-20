---
id: TASK-54
title: 'A16: Preserve placement and sound across device reconnects'
status: Done
assignee:
  - '@task-54-window-resize'
created_date: '2026-12-19T01:12:48Z'
updated_date: '2026-12-20T10:38:47Z'
labels:
  - session
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L171
  - https://github.com/nyc-design/Gamer-Arcade/pull/92
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
modified_files:
  - AGENTS.md
  - docs/arcade-status.md
  - docs/session-tooling.md
  - docs/test-matrix.md
  - image/rootfs/home/gamer/.config/hypr/hyprland.lua
  - image/rootfs/usr/lib/gamer/gamer-screens
  - testing/screens/run.sh
ordinal: 54000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Headless placement checks can miss a window that is off the visible output after a real disconnect.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Use two real devices with multi-window games.
- [ ] #2 Check launch before connect, placement, disconnect, reconnect, sound and clean stop.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Handle the approved resize issue in the shared guest window watcher. Reproduce clipping when a connected output changes size, preserve explicit left and right placements, and test shrink, growth and unaffected windows. Reuse existing headless checks. Real two-device and audio testing is not part of this resize change.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. [#45](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#window-geometry-2026-12-17) passed all 15 headless display checks on both hosts.

December 20, 2026: The resize change is pushed on task-54-window-resize at feff5fb. The M4 guest ran testing/screens/run.sh with two headless outputs and two vkcube windows. At a498b81, 16 checks passed and five failed because the windows kept their old half-screen geometry. At 07f0836, all 21 passed with the candidate watcher and reloaded Hyprland configuration. Both halves followed shrink and growth. A 500×400 window kept its custom size while the other half followed the output. These three tested files are unchanged at feff5fb. The local image and storage suites passed 14 and 40 tests respectively. No image was rebuilt. Both acceptance criteria remain open for a multi-window game with two real devices, sound and the full connection and stop sequence. The guest is shut down. The branch is waiting for PR coordination.

On December 20, 2026 the owner accepted the shared guest test and requested closure without another physical client trial. The original real-device and gameplay audio criteria are waived for closure, not reported as passed.

PR #92 merged at 292e5ff. Verified the merge and the reviewed head on origin/main. Closed at the owner’s request.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
PR #92 fixes clipping when a display changes resolution. Half-screen windows follow the display and custom sizes are preserved. The M4 guest passed 21/21 headless checks at 07f0836 against 16/21 before the fix. The tested inputs are unchanged at 368e87e. The owner accepted this coverage. Physical two-device gameplay, reconnect audio and a rebuilt image were not tested.
<!-- SECTION:FINAL_SUMMARY:END -->
