---
id: TASK-26
title: 'G6: Select guest graphics libraries without breaking bundled applications'
status: In Progress
assignee:
  - '@task-26-guest-graphics'
created_date: '2026-12-19T01:12:23Z'
updated_date: '2026-12-19T06:19:08Z'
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
December 18 handoff: See gamer-mgba-m4-moving-opengl-2026-12-18 for isolated guest dispatch evidence, not a global override or production approval.

Imported from c658f10: Partial. The private Mesa prefix in #50 loaded image drivers on both hosts. A system-wide prefix broke unrelated libraries.
<!-- SECTION:NOTES:END -->
