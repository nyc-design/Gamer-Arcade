---
id: TASK-31
title: 'P5: Restore matched local and streamed rendering throughput'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:28Z'
updated_date: '2026-12-19T01:12:29Z'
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
December 18 handoff: Reuse gamer-p5-vcpu-observations and gamer-p2-p5-windows-comparison. Host hypervisor runtime and exits on the busy core remain unresolved.

Imported from c658f10: Open. Freeze diagnostics were 77.9% Vulkan and 71.9% GL on Windows, 95.9% and 113.8% on Mac. [Window controls](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#windows-local-vulkan-control-2026-12-17) and later 1×/3× replay tests were unmatched or contaminated.

[Windows virtual CPU samples](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#windows-virtual-cpu-sampling-2026-12-18) show sustained CPU thread execution. Four processors increased video thread queueing. No accepted speedup.
<!-- SECTION:NOTES:END -->
