---
id: TASK-1
title: 'C1: Restore moving Eden OpenGL station gameplay'
status: In Progress
assignee:
  - '@task-1-eden-opengl'
created_date: '2026-12-19T01:09:31Z'
updated_date: '2026-12-19T01:35:11Z'
labels:
  - compatibility
  - eden
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L81
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
priority: high
ordinal: 1000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The station is playable on Vulkan, but a visible overlay hides black or banded 3D output on OpenGL. Keep official releases and both VM hosts in scope. Windows hardware admission (G2) and the application compositor are different problems. Reuse E10 for workload coverage.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Show the same moving 3D station scene on both APIs on both hosts with automatic pad mapping, analog movement and save recovery.
- [ ] #2 Compare with a working OpenGL reference.
- [ ] #3 Do not infer an Eden cause from G2.
- [ ] #4 Verify layered pixels, loaded libraries, hardware streaming, intact saves and no Venus refusal without rewriting application shaders or weakening validation.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
I own Mac compatibility work only. I will check how the restored profile and the official shader compiler select texture dimensions, then isolate a supported configuration that changes the faulty composition. If the cache is excluded, I will compare the corresponding Vulkan operation and check maintained release options. I will verify any working path against the saved station, real controls, layered pixels, loaded libraries, stream and fresh recovery. I will stop for host coordination before Windows or if the remaining solution would require application changes. No benchmarks, application changes or validation bypasses.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
December 18 handoff: On M4, official 3726c5790d with synchronous OpenGL SPIR-V and the Layer candidate produced color in all 32 layers, not a playable station. Shader 0x8427a75 queries a 1D height of zero before sampling a 2D texture with Y clamped to zero. Varied input rows became identical before encoding. The wrong specialization is a hypothesis, not a proven cache fault. The restored opengl.bin, use_disk_shader_cache=false and the same Vulkan draw are untested. If no supported setting works, report that limit. Do not modify Eden or start a cold build.

Read project memories gamer-eden-zero-height-composite-2026-12-18 and gamer-eden-hardware-gates-2026-12-18 for private evidence. Do not repeat geometry, noreorder, fallback, stock bind, matched camera, long debug, memory sync, macro HLE, handheld or v0.2.1 launch trials. The Windows candidate stopped before Eden. Coordinate exclusive host access with the user before any trial.

Imported from c658f10: Partial. [Eden nightly](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#verification-record-2026-12-18) on Vulkan reached the station, moved, saved and restored on both hosts. [OpenGL remained black behind the overlays](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#station-gameplay-comparison-2026-12-18) across multiple gameplay intervals on both hosts. The composite lost the lit scene before encoding on [Windows](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#windows-station-composite-inputs-2026-12-18) and [M4](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#mac-station-composite-inputs-2026-12-18). On M4, [a failed vertex shader link](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#mac-station-shader-installation-2026-12-18) left the previous program active. Windows also confirmed a failed link and stale stage. The [later OpenGL SPIR-V stall](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#station-submission-and-maintenance-decision-2026-12-18) is a separate failure.

[M4 OpenGL SPIR-V](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#local-stream-forwarding-and-eden-opengl-2026-12-18) produced all 32 colored layers and continued drawing in one synchronous run. The station stayed banded. Eden issued invalid range and clear calls. Windows WSL retained 2.2 GiB after the build.
<!-- SECTION:NOTES:END -->
