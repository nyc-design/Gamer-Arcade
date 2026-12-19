---
id: TASK-2
title: 'C3: Make mGBA gameplay work with shared graphics libraries'
status: In Progress
assignee:
  - '@task-2-mgba'
created_date: '2026-12-19T01:12:05Z'
updated_date: '2026-12-19T04:15:24Z'
labels:
  - compatibility
  - mgba
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L83
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
priority: high
ordinal: 2000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The M4 can display a moving intro with isolated guest GL dispatch, but the official stable package and the development build behave differently. A per-application override is not a platform solution. Coordinate G6 and E02.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify context creation and sustained GBA gameplay using the pinned AppImage.
- [ ] #2 Confirm clean exit, correct rendering and shader placement.
- [ ] #3 Verify mapped Start, controlled play, save and fresh reload on M4 and check Windows x86-64.
- [ ] #4 Any production graphics dispatch works across applications without a global library override or a capability cap.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Reuse the verified M4 development AppImage and the existing hardware path. Verify the broker mapping with Start, then control Pokémon Ruby, create a game save and restore it in a fresh session. Verify shader placement, library identity, stream output and clean exit. Keep the stable fixture separate. Assess shared graphics library selection against other applications before any promotion. Leave Windows idle for TASK-4 until the user makes it available.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
December 18 handoff: On M4 the official d1ffd5840 development build with isolated guest GLVND dispatch and displayDriver=1 showed a moving Pokémon Ruby intro through hardware HEVC. All 20 samples used guest libraries. One input handle does not prove button response. The bundled GLES build aborted. Do not repeat the paired trial or replace the stable pin. Read gamer-mgba-m4-moving-opengl-2026-12-18 and gamer-mgba-development-arm-candidate for the private fixture and successful setup.

Imported from c658f10: Open. The [official ARM64 mGBA AppImage](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#mac-mgba-context-selection-2026-12-18) exited after presenting black frames with bundled GLES. The system-library diagnostic rejected ES 3.2 and did not confirm a clean application exit.

[The official M4 AppImage](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#mac-mgba-context-selection-2026-12-18) swapped black frames with bundled GLES. It rejected the valid ES 3.2 context with guest libraries.
<!-- SECTION:NOTES:END -->
