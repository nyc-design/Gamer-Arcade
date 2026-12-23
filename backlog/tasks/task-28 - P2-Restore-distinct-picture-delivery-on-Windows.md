---
id: TASK-28
title: 'P2: Restore distinct picture delivery on Windows'
status: In Progress
assignee:
  - '@task-28-windows-delivery'
created_date: '2026-12-19T01:12:25Z'
updated_date: '2026-12-23T20:13:11Z'
labels:
  - performance
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L102
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 28000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Previous rendering counts exceeded delivered frames but did not use matched timing intervals. Share the replay and CPU evidence with P5.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Locate losses between presentation and receipt with clean per-process GPU evidence.
- [ ] #2 Restore at least 95% matched delivery without worsening latency, cadence or quality.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Reuse the existing Windows replay, receipt, encoder and GPU records. Compare only matching time windows and distinct source pictures. Identify the first loss and make a shared fix only where the evidence supports one. Keep the accepted latency configuration and unmodified Punktfunk. Require idle approval for new benchmarks. Verify matched delivery, cadence, quality and latency independently before claiming 95%.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
December 18 handoff: Use gamer-p2-p5-windows-comparison. Do not rerun the unchanged g8 pair.

Imported from c658f10: Open. Earlier Windows GL/Vulkan observations drew 121/123 fps but delivered 84.5/81.4 fps. These were not matched scores.

[Windows virtual CPU samples](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#windows-virtual-cpu-sampling-2026-12-18) show sustained CPU thread execution. Four processors increased video thread queueing. No accepted speedup.
<!-- SECTION:NOTES:END -->
