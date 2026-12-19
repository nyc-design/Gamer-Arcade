---
id: TASK-25
title: 'G5: Preserve presentation across concurrent resource imports'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:23Z'
updated_date: '2026-12-19T01:12:23Z'
labels:
  - graphics
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L92
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 25000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Windows lost Xwayland during imports. A single restored station scene does not prove resource cleanup in the packaged runtime.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify resource ownership, malformed requests, concurrent import and cleanup with the packaged runtime.
- [ ] #2 Require both Xwayland and native Wayland presentation without lost resources.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. Windows lost Xwayland during resource imports. Renderer `52fe127` recovered the Vulkan station scene.

[#54](https://github.com/nyc-design/Gamer-Arcade/pull/54) integrated the Windows renderer source, Linux headless checks and shared graphics probes at `ec53aeb`. All seven original branches are preserved.
<!-- SECTION:NOTES:END -->
