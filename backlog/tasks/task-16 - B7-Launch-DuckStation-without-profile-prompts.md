---
id: TASK-16
title: 'B7: Launch DuckStation without profile prompts'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:16Z'
updated_date: '2026-12-19T01:12:17Z'
labels:
  - platform
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L74
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 16000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
First-use prompts interrupt unattended PS1 launch. Shader capture belongs to G4.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Start from a fresh profile without prompts and confirm a moving PS1 scene on each output.
- [ ] #2 Resolve G4 independently.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. Correcting DuckStation's profile removed prompts. Both presets were acknowledged on both APIs and hosts.
<!-- SECTION:NOTES:END -->
