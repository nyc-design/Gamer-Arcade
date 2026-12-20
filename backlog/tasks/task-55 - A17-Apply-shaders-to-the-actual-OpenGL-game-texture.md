---
id: TASK-55
title: 'A17: Apply shaders to the actual OpenGL game texture'
status: In Progress
assignee:
  - '@task-9-eden-vulkan'
created_date: '2026-12-19T01:12:49Z'
updated_date: '2026-12-20T18:32:03Z'
labels:
  - session
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L172
  - https://github.com/nyc-design/Gamer-Arcade/pull/89
  - https://github.com/nyc-design/Gamer-Arcade/pull/90
  - https://github.com/nyc-design/Gamer-Arcade/pull/92
  - https://github.com/nyc-design/Gamer-Arcade/pull/94
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
modified_files:
  - opengl-shader/src/lib.rs
  - docs/opengl-shader.md
  - docs/arcade-status.md
  - AGENTS.md
  - shader-common/presets/gamer-scanline.slang
  - shader-common/presets/gamer-scanline.slangp
  - testing/opengl-shader/guest-test.sh
ordinal: 55000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The hook can acknowledge a preset while modifying the wrong region of a window.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Meet R5 on each GL workload with the actual game texture, correct screen placement and measured cost.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Follow OpenGL picture selection and resize handling through the real texture. Reuse successful tint checks, including the mGBA development build. Fix shared defects and verify changed paths.

Use the M4 guest and the verified libraries merged in PR 89. Check missing Azahar OpenGL and Vulkan layouts with a restored game, and test melonDS OpenGL in separate windows. Verify pixels per screen before and after changing presets and resizing. Fix shared defects only. Do not stream or benchmark.

Keep each screen index with its measured region. Skip only regions whose black and white references agree. Keep the last valid measurement if nothing is visible or a visible measurement fails. Exercise both windows, a resize and the combined layout after the change.

December 20 continuation from 292e5ff. Reuse existing shader placement and gameplay evidence by workload. Prioritize shared defects with a reproducible player-visible effect. Reuse PR #92 for the output resize issue. Keep missing fixtures and Windows-only checks separate. Use TASK-30 for matched performance only after correctness and idle authorization. No new streaming or benchmarking without approval.

Fix the approved 1:1 scanline defect in a shared WebDAV preset. Limit stripe frequency to one cycle per two output rows but keep source-row frequency for enlarged low-resolution games. Pin both files under a new matrix candidate. Check failed 1920×1080 Eden Vulkan input, OpenGL, lower resolution, resizing and preset switching without a stream or benchmark. Preserve the original control and arbitrary user presets.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. The OpenGL hook worked in selected cases.

M4 RGB565 gameplay reproduced an incorrect success on a missing preset and failure on a good replacement. At 46aae50 OpenGL now acknowledges the completed frame. The Linux release build, Clippy and tests passed. Hardware confirmation of the change remains open.

The arm64 library from 46aae50 rejected a missing preset on SameBoy and accepted the immediate replacement. In melonDS, both stacked screens showed a 192-cycle pattern at two output sizes. The pattern disappeared on both screens when disabled. See 7dfda6a for the M4 controls. Other layouts, workloads and matched cost remain open.

Two separate OpenGL windows showed live game output but both preset changes failed on 4949e74. The hook rejected the placement because each window showed only one region of a shared texture.

At 8facdf9 the hook keeps the original index when a window shows just one screen of a shared texture. Linux release formatting, Clippy, the added four-case regression and the locked build passed. The M4 guest verified the changed library. Two independent windows at 1024×960 each responded to preset switches. Both showed 192 cycles when active, zero with the shader disabled and 192 again after restoration. These were animated title pictures, not controlled gameplay. The stock profile had no keys. The Mac tool became unavailable before resize and input verification. Azahar on the PR 89 library also showed 240 cycles on both unequal panels and 400/320 after rotation during restored play. Several captures during OpenGL loading showed zero FPS before the field appeared. No timing acceptance.

The resumed M4 trial at 8facdf9 used explicit keys and interactive Pokémon Platinum controls. Both 800×600 pictures showed tint only on rows 111–410 and the 192-cycle peak disappeared and returned in each. A lower-screen click changed both pictures. In one combined window both 757-row pictures retained independent tint and 192-cycle scanlines. Both layouts responded to guide input. The fresh guest journal had no crashes. The original disconnect left a stopped trial disk that failed the guard, so it was preserved. The new guard passed. Other GL workloads and cost are not covered.

PR 90 merged at 7e468f8 on origin/main. Broader matrix and cost criteria remain open.

After #92 the split-window output follows resolution changes without reissuing placement. The placement regression used vkcube, not another shader trial. Preserve #90 split and combined OpenGL evidence. Reuse the corrected E02, E08, E12 and E19 results and image 19 tint positions. No confirmed new OpenGL regression from those inputs. Windows Cemu had an off-white capture before the later playable build; gameplay alone does not verify shader transitions. The ARM64 Eden OpenGL exception and plain black ARMSX2 are not evidence of a hook defect.

Rechecked the retained 21-storage2 guest captures rather than running games. E01, E04, E13, E15, E17 and E18 OpenGL each showed an upper-half tint band. E18 ares dropped from 121 of 160 tint candidates on row 49 to 9 on row 50 of the 160×100 sample. Red pixels below that are not a continuous tint band. Do not treat one frame or a preset reply as a live transition or cost result.

With the shared c1f1265 preset, M4 Azahar OpenGL retained 240 cycles on both panels during movement and 400/320 cycles after rotation. The peaks disappeared when disabled and returned on restore. The rotated side borders stayed black. Reuse these tests alongside TASK-9. No timing run.

PR #94 merged at 12b9b07 and was verified on origin/main. Reuse the shared preset from c1f1265. TASK-30 owns the separate cost checks.
<!-- SECTION:NOTES:END -->
