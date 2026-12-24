---
id: TASK-28
title: 'P2: Restore distinct picture delivery on Windows'
status: In Progress
assignee:
  - '@task-28-windows-delivery'
created_date: '2026-12-19T01:12:25Z'
updated_date: '2026-12-24T04:13:07Z'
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

The user approved a new private battle replay and live Windows window-only comparison. Keep the old recordings and native helper intact. Use fresh profiles and only the verified new game process. Require battle evidence and hardware loopback verification before timing. Do not call local UDP equivalent to Punktfunk or certify 165 Hz on a slower host output.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
December 18 handoff: Use gamer-p2-p5-windows-comparison. Do not rerun the unchanged g8 pair.

Imported from c658f10: Open. Earlier Windows GL/Vulkan observations drew 121/123 fps but delivered 84.5/81.4 fps. These were not matched scores.

[Windows virtual CPU samples](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#windows-virtual-cpu-sampling-2026-12-18) show sustained CPU thread execution. Four processors increased video thread queueing. No accepted speedup.

December 23, 2026, at 09108a8: The original 165 Hz figures come from image 19 (docs/evidence-through-image-19.md:127–134), not a native pair. Of 114 retained E04 Windows stream ledger rows, 19 have application fps, all unmatched for 12 or 20 seconds. None has unique receipt fps. Four other streamed Dolphin records have render bins and HEVC but no receipt timestamps. Do not infer a delivery ratio from any of these.

Offline control only: In two previous 60 Hz Eden traces, seconds 30–90 on the renderer clock contained 1,875 and 1,870 captures. All reached encoded output in that window. Only 1,480 and 1,547 were first observations of a producer submission. The probe timing records omit some frames and repeat timestamps. Neither timestamps nor row order identify distinct pictures. Both runs include System GPU activity. These are not clean Dolphin comparisons. Next, correlate presentation and capture on the fixed replay and verify unique client pictures independently. No production changes or new benchmark.

December 23, 2026. The user confirmed Windows idle. On 09108a8 the matrix check passed for both Dolphin APIs. Private trials used guest image 38, 4096 MiB, the 1def25d renderer with verified loaded modules, early video, hardware HEVC 2400×1504, unmodified Punktfunk 0.49.0 and one uncapped 1× Vulkan replay. In seconds 40–100 from launch on the Windows clock, 165 Hz gave 4,412 captures (4,358 first-seen producer submissions), 4,412 outputs and about 4,411 received coded pictures. At 60 Hz the counts were 3,601 (3,601 first-seen), 3,600 and about 3,599. Client file offsets have buffered boundaries. Only QEMU appeared in GPU samples, but sampling gaps reached 3.93 and 3.18 s. No capture started before previous encoder feedback. At 165 Hz capture to feedback took 7.93 ms median and the gap to next capture was 5.76 ms median. This is not a claim that synchronous encoding alone explains the difference.

One temporary 165 Hz adaptive retrieval trial confirmed two escalations and recoveries. It raised first-seen submissions from 72.63 to 81.33/s but capture-to-send median/p95 rose from 12.70/16.84 ms to 16.97/20.53 ms in corresponding probe windows. Rejected. All 14,897 control and 8,791 adaptive frame lifetimes passed the direct video checker. All three streams decoded, but sampled frames showed Story Mode menus, not the required battle. The render log rates (146.38, 156.81 and 156.34 fps respectively) have independent boundaries and are not presentation counts. Neither receipt timestamps nor motion differences prove unique pictures. Need a battle replay, application presentation and compositor counts aligned to receipt, and a comparable native window-only stream. No production or repository changes. All three trial disks and temporary guest image downloads reclaimed, private evidence retained and Windows released.

December 24, 2026. The approved private Windows reference now captures live Dolphin 2609b instead of replaying predecoded pictures. It verifies ownership of the render window, uses the existing D3D11 and hardware HEVC path and checks every encoded packet received on local UDP. At 09108a8 a new configured movie selected Battle Now and a team at Phenac Stadium. Decoded battle text showed Espeon using Psychic and Armaldo fainting. All 4,027 received pictures decoded at 2400×1504. This is one 2× speed functional run, not a unique-picture or performance score. Normal speed and uncapped launch variants compile and reproduce the same movie bytes. Windows reported 59 Hz on the native output. Do not count that as 165 Hz or local UDP as matched Punktfunk transport. No production or repository changes. The next comparison requires the same battle on the guest, per-process GPU evidence, matched settings, timing and distinct pictures. Windows released.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @task-28-windows-delivery
created: 2026-12-23T20:26:03Z

---

Is the Windows PC idle and available for guarded 60 and 165 Hz Dolphin benchmarks? Windows access alone does not confirm an idle test window.

---

author: @task-28-windows-delivery
created: 2026-12-23T21:00:14Z

---

The retained replay does not reach the target battle. May I prepare a new private battle replay and adapt the existing Windows window-only capture test for a live native Dolphin reference? Its current replay and local UDP transport are not a matched native stream.

---
<!-- COMMENTS:END -->
