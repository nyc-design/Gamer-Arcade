---
id: TASK-4
title: 'G2: Restore the first Windows draw and hardware query results'
status: In Progress
assignee:
  - '@task-4-windows-draw'
created_date: '2026-12-19T01:12:06Z'
updated_date: '2026-12-19T03:14:46Z'
labels:
  - graphics
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L89
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
priority: high
ordinal: 4000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A draw can disappear before any query, even outside the VM. Hardware admission fails before Eden. Do not use that result to explain C1 or repeat a failed candidate unchanged.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Pass the original no-clear draw in a fresh process, preserve untouched pixels, pass all query counts through 513 and reuse, and verify VA-API and presentation on both hosts.
- [ ] #2 Never add a warm-up clear to pass.
- [ ] #3 Verify red then green layered output on the hardware path without bypassing texel or query checks.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
December 18 handoff: The 5f84ebf Windows hardware candidate passed texel_views but query_results returned zero for 15 passes. spirv_layer returned eight zero bytes with GL error 0 instead of red then green. No Eden launch occurred. Do not test 05bc5aa. Read gamer-eden-hardware-gates-2026-12-18 and gamer-g2-windows-dual-api-2026-12-18.

Imported from c658f10: Open. Windows Zink reached GL 4.6 and passed the texel probe. A [point disappeared even without a query](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#windows-draw-under-vulkan-tracing-2026-12-18). A [second native implementation](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#windows-native-driver-comparison-2026-12-18) passed a reduced feature comparison. [Correcting the queue fence](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#windows-queue-fence-validation-2026-12-18) left all 25 pixels blue and the first 15 passes at zero samples.

The [same hardware through a second Vulkan implementation](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#windows-native-driver-comparison-2026-12-18) produced one white center and 24 blue neighbours. The default path kept all 25 blue.
<!-- SECTION:NOTES:END -->
