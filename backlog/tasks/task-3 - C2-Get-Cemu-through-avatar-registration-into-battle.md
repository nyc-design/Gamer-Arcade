---
id: TASK-3
title: 'C2: Get Cemu through avatar registration into battle'
status: In Progress
assignee:
  - '@task-3-cemu-registration'
created_date: '2026-12-19T01:12:06Z'
updated_date: '2026-12-19T02:28:49Z'
labels:
  - compatibility
  - cemu
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L82
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
modified_files:
  - testing/matrix/run.py
  - testing/matrix/test_run.py
priority: high
ordinal: 3000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A mapped pad advances the introduction. Windows exits during face selection on both APIs. The M4 Vulkan image request is a separate issue. Coordinate E05 and keep the two architecture pins distinct.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Confirm the appropriate recompiler, texture dimensions, mip and view limits against native.
- [ ] #2 Play the same Wii U scene with correct moving output on each supported API.
- [ ] #3 Pass avatar registration and demonstrate a moving battle with working controls, a real save and fresh reload.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Inspect the retained Windows exit logs and compare the failure with the pinned Cemu source and maintained releases. Reuse the mapped controller and offline keyboard sequence. 2. Apply the smallest supported session or fixture correction supported by the evidence. Keep the ARM64 nightly and Windows 2.6-4 separate. 3. Verify recompiler and texture limits against native, then test registration, controlled battle, save and fresh reload with both APIs on the reserved Windows machine. Record missing evidence separately for E05.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
December 18 handoff: On Windows at 08ee588, Cemu 2.6-4 accepted a mock name with 24 bindings and the held-Tab sequence. Both APIs exited 1 at Choose a Face. Seven files restored in a fresh guest but did not bypass registration. The application log at ~/.local/share/Cemu/log.txt remains unchecked. Reuse the mapped profile and keyboard sequence. Do not repeat unmapped or unchanged selection trials. Read gamer-cemu-windows-registration-2026-12-18 and gamer-cemu-profile-2026-12-18.

Imported from c658f10: Open. The Mac [arm64 nightly requested ten levels](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#cemu-image-request-2026-12-18) before Venus for a 480×288 image that permits nine. The [pinned ARM64 nightly](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#cemu-recompiler-selection-2026-12-18) avoids the old package selection problem. A [configured controller](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#cemu-controller-profile-2026-12-18) advanced the introduction. Recompiler correctness during battle is unverified. Windows Vulkan acknowledged tint. One off-white OpenGL picture cannot establish a gameplay defect.

The [M4 controller profile](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#cemu-controller-profile-2026-12-18) advanced OpenGL through dialogue to trainer registration. Cemu held the broker device in 39 of 39 application samples.

Recovered the actual application log contents from the stopped 08ee588 Windows trials. Both APIs recorded CPU-Mode 3 (the v2.6 multi-core recompiler). Neither recorded a fatal signal or the cause of exit 1. Vulkan selected Venus on Radeon with title update v64. The next test changes the supported CPU profile and retains application stderr independently of the journal. Runner b3963da matches 08ee588 for image, procedures and matrix. Both preflight rows are ready, not gameplay passes.

Windows b3963da, g10 57ff2d7, runtime 52fe127, loopback digest 8b2bcf5, Cemu x86-64 2.6-4, v64, Vulkan. Actual CPU-Mode 3 produced signal 11 in Cemu near the filesystem callback, visible only in application stderr. Upstream 783d88a892 addresses a race there. Numeric cpuMode = 1 in the supported game profile selected the single-core recompiler and passed face selection, partner selection and registration. The game wrote a different save. All seven files matched guest hashes after shutdown. One VAAPI open and direct Wayland DMA-BUF; no CPU report. Broad journal match needs isolation. No gameplay or native pass yet.

Pushed 9939b02. Matrix setup stages the supported numeric CPU profile for the x86-64 E05 fixture only. Both API selections and ARM64 isolation are covered by the new regression. Linux passed 36 tests. Windows passed 34 with two Linux-only skips. No shared image or driver change.

At 9939b02 the Windows OpenGL guest restored all seven post-registration files by digest and loaded the Ferrum map without registration. With the mapped broker and controlled guest keyboard it entered Single Battle at Ferrum Stadium, reached Field Phase, recorded a critical hit and paused and resumed on command. The decoded HEVC center matched the eight guest pictures in order. Direct Wayland DMA-BUF and QEMU video-engine activity were observed. No production image change or native match claimed.
<!-- SECTION:NOTES:END -->
