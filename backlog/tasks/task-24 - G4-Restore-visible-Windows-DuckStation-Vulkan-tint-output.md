---
id: TASK-24
title: 'G4: Restore visible Windows DuckStation Vulkan tint output'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:22Z'
updated_date: '2026-12-19T01:12:22Z'
labels:
  - graphics
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L91
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 24000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
An acknowledged shader produced a black capture. A transition frame alone cannot establish a persistent fault.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Compare multiple moving streamed frames with a plain control.
- [ ] #2 Verify upper-half placement, including through transitions and resizing.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Open. DuckStation Vulkan on Windows returned a black tint capture despite shader acknowledgement.
<!-- SECTION:NOTES:END -->
