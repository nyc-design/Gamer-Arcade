---
id: TASK-26
title: 'G6: Select guest graphics libraries without breaking bundled applications'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:23Z'
labels:
  - graphics
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L93
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 26000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bundled graphics stacks may bypass the boot-selected driver. A broad library override also replaces unrelated dependencies. Coordinate shared dispatch changes with C3 and C1.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Confirm the intended Mesa and Venus mappings on two relevant bundled applications and a non-bundled control.
- [ ] #2 Preserve unrelated libraries and native launch behavior.
- [ ] #3 Verify real pictures, not process maps alone.
<!-- AC:END -->
