---
id: TASK-1
title: 'C1: Restore moving Eden OpenGL station gameplay'
status: To Do
assignee: []
created_date: '2026-12-19T01:09:31Z'
labels:
  - compatibility
  - eden
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L81
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
priority: high
ordinal: 1000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The station is playable on Vulkan, but a visible overlay hides black or banded 3D output on OpenGL. Keep official releases and both VM hosts in scope. Windows hardware admission (G2) and the application compositor are different problems. Reuse E10 for workload coverage.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Show the same moving 3D station scene on both APIs on both hosts with automatic pad mapping, analog movement and save recovery.
- [ ] #2 Compare with a working OpenGL reference.
- [ ] #3 Do not infer an Eden cause from G2.
- [ ] #4 Verify layered pixels, loaded libraries, hardware streaming, intact saves and no Venus refusal without rewriting application shaders or weakening validation.
<!-- AC:END -->
