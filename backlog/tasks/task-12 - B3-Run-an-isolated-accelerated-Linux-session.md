---
id: TASK-12
title: 'B3: Run an isolated accelerated Linux session'
status: In Progress
assignee:
  - '@task-12-linux-session'
created_date: '2026-12-19T01:12:12Z'
updated_date: '2026-12-19T06:03:26Z'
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
December 18 handoff: See the proposed isolation boundary in the [original review](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#linux-session-boundary-for-review). Do not reset the shared spending ledger.

Imported from c658f10: Blocked. Ubuntu saw the T4 but the image with device nodes alone did not. [#40](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#native-linux-image-preflight-2026-12-17) added Mesa drivers and a preflight. #42 has software controls only. The follow-up GPU allocation failed for lack of capacity.

[#54](https://github.com/nyc-design/Gamer-Arcade/pull/54) integrated the Windows renderer source, Linux headless checks and shared graphics probes at `ec53aeb`. All seven original branches are preserved.
<!-- SECTION:NOTES:END -->
