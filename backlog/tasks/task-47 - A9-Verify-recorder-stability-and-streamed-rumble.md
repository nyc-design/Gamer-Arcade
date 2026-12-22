---
id: TASK-47
title: 'A9: Verify recorder stability and streamed rumble'
status: In Progress
assignee:
  - '@task-49-controller-feedback'
created_date: '2026-12-19T01:12:42Z'
updated_date: '2026-12-22T04:12:34Z'
labels:
  - session
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L164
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
<!-- SECTION:NOTES:END -->
