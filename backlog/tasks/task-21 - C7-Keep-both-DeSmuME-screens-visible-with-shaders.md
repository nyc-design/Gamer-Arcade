---
id: TASK-21
title: 'C7: Keep both DeSmuME screens visible with shaders'
status: In Progress
assignee:
  - '@task-9-game-shaders'
created_date: '2026-12-19T01:12:20Z'
updated_date: '2026-12-20T08:15:25Z'
labels:
  - compatibility
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L87
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
ordinal: 21000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The Windows plain session reached a stream but shaded launches exited before a window opened.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify the renderer and both DS screens in play.
- [ ] #2 Require a live window and correct preset transitions, not exit status alone.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Check the ARM fixture and supported renderer before attempting the missing dual-screen transitions. Do not run Windows or substitute unrelated DS results.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Open. Windows DeSmuME streamed plain with a GTK profile, but shaded runs exited before a window appeared.

M4 preflight blocked both cases. There is no ARM DeSmuME fixture. The pinned AppImage release publishes x86-64 only, and Vulkan has no validated recipe. Windows is outside this assignment.
<!-- SECTION:NOTES:END -->
