---
id: TASK-12
title: 'B3: Run an isolated accelerated Linux session'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:12Z'
labels:
  - platform
  - blocked-at-import
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L70
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 12000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Exposing a device node alone left the image without usable GPU access. The headless adapter is not an isolated desktop session. No paid runs are authorized.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Provision the [isolated environment](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#linux-session-boundary-for-review) on authorized Linux hardware.
- [ ] #2 Demonstrate OpenGL and Vulkan readback, native device access, hardware encode, input, audio, saves, streaming and teardown on both architectures.
- [ ] #3 Do not repeat device-only tests or incur charges.
<!-- AC:END -->
