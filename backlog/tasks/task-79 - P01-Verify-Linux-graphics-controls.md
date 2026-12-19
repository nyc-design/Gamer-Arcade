---
id: TASK-79
title: 'P01: Verify Linux graphics controls'
status: To Do
assignee: []
created_date: '2026-12-19T01:13:13Z'
updated_date: '2026-12-19T01:13:13Z'
labels:
  - control
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L146
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
ordinal: 79000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Check `glxgears` and `vkcube` separately, windowed and fullscreen. Record feature lists, buffer sharing and hardware encode. These are diagnostic, not game scores.

This is a diagnostic control, not a game score.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify windowed and fullscreen sharing and hardware encoding on every target.
- [ ] #2 Never score controls as games.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. GL and Vulkan control streams ran on the VM hosts.
<!-- SECTION:NOTES:END -->
