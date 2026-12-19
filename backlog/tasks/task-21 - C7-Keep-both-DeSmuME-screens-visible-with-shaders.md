---
id: TASK-21
title: 'C7: Keep both DeSmuME screens visible with shaders'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:20Z'
updated_date: '2026-12-19T01:12:20Z'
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Open. Windows DeSmuME streamed plain with a GTK profile, but shaded runs exited before a window appeared.
<!-- SECTION:NOTES:END -->
