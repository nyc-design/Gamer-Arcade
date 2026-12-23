---
id: TASK-28
title: 'P2: Restore distinct picture delivery on Windows'
status: In Progress
assignee:
  - '@task-28-windows-delivery'
created_date: '2026-12-19T01:12:25Z'
updated_date: '2026-12-23T20:26:03Z'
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

December 23, 2026, at 09108a8: The original 165 Hz figures come from image 19 (docs/evidence-through-image-19.md:127–134), not a native pair. Of 114 retained E04 Windows stream ledger rows, 19 have application fps, all unmatched for 12 or 20 seconds. None has unique receipt fps. Four other streamed Dolphin records have render bins and HEVC but no receipt timestamps. Do not infer a delivery ratio from any of these.

Offline control only: In two previous 60 Hz Eden traces, seconds 30–90 on the renderer clock contained 1,875 and 1,870 captures. All reached encoded output in that window. Only 1,480 and 1,547 were first observations of a producer submission. The probe timing records omit some frames and repeat timestamps. Neither timestamps nor row order identify distinct pictures. Both runs include System GPU activity. These are not clean Dolphin comparisons. Next, correlate presentation and capture on the fixed replay and verify unique client pictures independently. No production changes or new benchmark.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @task-28-windows-delivery
created: 2026-12-23T20:26:03Z

---

Is the Windows PC idle and available for guarded 60 and 165 Hz Dolphin benchmarks? Windows access alone does not confirm an idle test window.

---
<!-- COMMENTS:END -->
