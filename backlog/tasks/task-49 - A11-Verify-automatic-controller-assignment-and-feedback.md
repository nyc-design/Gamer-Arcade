---
id: TASK-49
title: 'A11: Verify automatic controller assignment and feedback'
status: In Progress
assignee:
  - '@task-49-controller-feedback'
created_date: '2026-12-19T01:12:44Z'
updated_date: '2026-12-22T04:12:34Z'
labels:
  - session
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L166
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 49000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Correct broker events do not guarantee that the application opened the intended controller after hotplug.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify automatic assignment, analog movement, remapping, rumble, multiple clients and DualSense.
- [x] #2 Record gyro and touchpad limitations explicitly.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Inspect the shared broker and existing client controls. Reproduce and repair stuck analog state and lost feedback on reconnect. Test two same-model sources, held controls, live remapping, reconnect and rumble in the M4 guest. Distinguish game response from broker events and virtual pads from hardware. Verify the supported DualSense, motion and touch paths without changing Punktfunk.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. [#46](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#virtual-gamepads-2026-12-17) fixed source ownership. M4 passed 17 checks and Windows passed 20.

December 22, 2026. Pushed task-49-controller-feedback at 1fbb6f7. Four device-mocked regressions failed on 53a6e2d: stale analog input, wrong same-model slot after reverse reconnect with unique IDs, losing a shared keyboard key when one pad leaves and lost rumble after reconnect. The shared image broker now resets axes and rereads held positions on remap, tracks button owners, uses the evdev unique identifier when present and restores the game effect only on a fresh play request. The seven controller tests, 14 image tests, 40 storage tests, guest test syntax, V-NOC and diff checks passed on Linux. Updated testing/pad-broker/run.py and added testing/pad-broker/test_broker.py. See docs/session-tooling.md for limitations: no gyro or touchpad remapping, and identical anonymous pads cannot retain player identity if both disconnect. No changes to Punktfunk. Remaining: real uinput, application hotplug, movement, live remapping, multiple clients, DualSense and returning rumble in a guarded guest. The Mac was on battery, Docker and the test Redis were offline, and storage headroom was limited. No VM or stream was started.
<!-- SECTION:NOTES:END -->
