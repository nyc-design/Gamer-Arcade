---
id: TASK-31
title: 'P5: Restore matched local and streamed rendering throughput'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:28Z'
labels:
  - performance
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L105
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 31000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Replay alignment and host scheduling can change the apparent bottleneck. Four processors increased queueing and did not establish a speedup. Reuse P2 evidence.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Match active output and replay position.
- [ ] #2 Compare host virtual CPU running and ready time with the busy guest thread.
- [ ] #3 Resolve the limiting stage.
- [ ] #4 Meet R3 for local and streamed rendering separately.
<!-- AC:END -->
