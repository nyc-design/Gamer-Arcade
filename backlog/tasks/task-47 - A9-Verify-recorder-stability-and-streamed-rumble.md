---
id: TASK-47
title: 'A9: Verify recorder stability and streamed rumble'
status: In Progress
assignee:
  - '@task-49-controller-feedback'
created_date: '2026-12-19T01:12:42Z'
updated_date: '2026-12-22T07:48:12Z'
labels:
  - session
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L164
  - https://github.com/nyc-design/Gamer-Arcade/pull/97
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 47000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Short checks can miss descriptor growth or failure to deliver rumble to a real client.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify the built images, client rumble and stable recorder and Punktfunk descriptor counts over sustained streams.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Reuse TASK-49 controller verification and existing native-size recorder evidence. With permission, check rumble at the receiving client and count open files in the guest recorder and host over the same sustained stream. Keep untested release and client checks explicit.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. Pad checks and short recorder checks passed.

December 22, 2026. The TASK-49 branch at 1fbb6f7 covers recovery of rumble effects on a new source, including retry and erase in a device-mocked test. This does not demonstrate reception by a real client. Still required: verify the built images, observe client feedback and check open file counts for the native-size recorder and Punktfunk over a sustained guest stream. The M4 preflight found no test Redis. No live stream was started.

December 22, 2026. Branch task-49-controller-feedback at 00b4487 includes the gamer-replay fix and testing/image/test_replay.py at dd55319. A real audio timestamp regression prevented saving. Keeping the original segment clock and marking packet-counter restarts restored signed replay saves. Two native 2400x1504 clips with non-silent AAC decoded through the end on VideoToolbox. Earlier post-reconnect clips were silent, so sound continuity is unproved. Xbox and DualSense probes received rumble, including a repeated Xbox effect after reconnect. In a 206-second sample the recorder held 29–30 descriptors. A separate 660-second guest stream with a game relaunch had 62 samples over 594 seconds plus an end check. Punktfunk held 120–122 descriptors. The recorder stepped from 30 to 56 and stayed there, including 32 DMA buffers. Sync files stayed at seven and render nodes at eight. Do not mark stability complete. Check for accumulation over repeated game launches and verify the built image rather than temporary mounted files. See docs/arcade-status.md for evidence and input revisions. The Mac is released. No PR yet.

PR 97 merged at 9548aaf on December 22, 2026. The shared image workflow 51001039819 started build 38. The merged image suite passed all 15 tests and the matrix suite passed all 50. The release has not yet been tested. Next, verify the published image, compare recorder descriptors before and after repeated game stops and relaunches, and check for non-silent replay audio after reconnect. Storage was reclaimed. The host memory guard still blocked the guest, so no additional stream ran.
<!-- SECTION:NOTES:END -->
