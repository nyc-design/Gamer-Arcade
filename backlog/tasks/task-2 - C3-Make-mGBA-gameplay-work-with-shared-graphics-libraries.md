---
id: TASK-2
title: 'C3: Make mGBA gameplay work with shared graphics libraries'
status: Done
assignee:
  - '@task-2-mgba'
created_date: '2026-12-19T01:12:05Z'
updated_date: '2026-12-19T06:15:50Z'
labels:
  - compatibility
  - mgba
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L83
  - https://github.com/nyc-design/Gamer-Arcade/pull/78
  - https://github.com/nyc-design/Gamer-Arcade/pull/78#issuecomment-7862138189
  - https://github.com/nyc-design/Gamer-Arcade/pull/79
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
modified_files:
  - AGENTS.md
  - docs/arcade-status.md
  - docs/test-matrix.md
  - testing/matrix/run.py
  - testing/matrix/test_run.py
priority: high
ordinal: 2000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The M4 can display a moving intro with isolated guest GL dispatch, but the official stable package and the development build behave differently. A per-application override is not a platform solution. Coordinate G6 and E02.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Verify context creation and sustained GBA gameplay using the pinned AppImage.
- [x] #2 Confirm clean exit, correct rendering and shader placement.
- [x] #3 Verify mapped Start, controlled play, save and fresh reload on M4 and check Windows x86-64.
- [ ] #4 Any production graphics dispatch works across applications without a global library override or a capability cap.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Reuse the verified M4 development AppImage and the existing hardware path. Verify the broker mapping with Start, then control Pokémon Ruby, create a game save and restore it in a fresh session. Verify shader placement, library identity, stream output and clean exit. Keep the stable fixture separate. Assess shared graphics library selection against other applications before any promotion. Leave Windows idle for TASK-4 until the user makes it available.

Check the mGBA SDLC input configuration in a new profile against the known save with no keyboard mapping. If verified, stage the supported controller configuration in the matrix recipe and test it without changing the stable fixture or the production library path.

The user approved the official development build on December 19. Add a separately pinned ARM64 development case to testing/matrix/run.py with the demonstrated SDL profile and an isolated guest graphics library selection. Keep the existing stable reference, Windows and native defaults unchanged. Cover staging and pin separation in testing/matrix/test_run.py and update the matrix and evidence log. Do not use Windows until the user makes it available.

After merging PR 78 at user request, verify the matching official x86-64 development AppImage on the authorized Windows desktop with the TASK-4 process-local driver and g10 Layer. Preserve stable pins. Verify hardware output and controller actions, a native save and restoration in a fresh session. Record Windows results on 78 and the board without opening another PR.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
December 18 handoff: On M4 the official d1ffd5840 development build with isolated guest GLVND dispatch and displayDriver=1 showed a moving Pokémon Ruby intro through hardware HEVC. All 20 samples used guest libraries. One input handle does not prove button response. The bundled GLES build aborted. Do not repeat the paired trial or replace the stable pin. Read gamer-mgba-m4-moving-opengl-2026-12-18 and gamer-mgba-development-arm-candidate for the private fixture and successful setup.

Imported from c658f10: Open. The [official ARM64 mGBA AppImage](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#mac-mgba-context-selection-2026-12-18) exited after presenting black frames with bundled GLES. The system-library diagnostic rejected ES 3.2 and did not confirm a clean application exit.

[The official M4 AppImage](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#mac-mgba-context-selection-2026-12-18) swapped black frames with bundled GLES. It rejected the valid ES 3.2 context with guest libraries.

On December 19 the unmodified official d1ffd5840 ARM64 development AppImage reached controlled Pokémon Ruby gameplay on the M4. The default pad reached the broker but did not reliably advance the title. The existing apply.pad mapping sent Start to Enter, A to X, B to Z and four buttons to the arrow keys. The game wrote a native save. A fresh VM and profile received only a verified copy of that save. Continue restored the identical truck scene. A step up shifted the scene by 150 pixels and moving back restored it. Both positions matched the first session pixel for pixel at 2400 by 1504. Enabling the test shader changed only the upper 2256 by 752 pixels of the game, starting at x=72. The lower half and side borders were unchanged. Re-enabling restored the exact tinted frame. The shader acknowledged the preset. The second session reported a normal application exit with code 0. The first session flushed and shut down but its post-exit journal collector failed. All 60 guest samples showed guest graphics dispatch, Mesa and Venus. Both host libraries were verified, and neither run reported a Venus refusal. The restored session reported DMA-BUF capture and hardware HEVC. The stable 0.10.5 pin was not changed. This isolated development result does not establish a shared production policy or Windows coverage.

The direct controller now works on the M4 development build. With an explicit gba.input.SDLC section and no pad-to-keyboard mapping, Start reached Continue. Direct A loaded the save, D-pad Up and Down reproduced the exact two previously recorded positions, Start opened the exact in-game menu, and B dismissed it. D-pad Right moved the player before a second native save. The new save differed from the original, the guest exited with code 0 and all 21 samples loaded guest graphics libraries. The stable 0.10.5 input driver uses SDLB instead of SDLC. Do not represent the development controller profile as a stable fix.

PR 78 on task-2-mgba (5cda9d4) integrates the approved ARM64 development build as the separate mgba-dev case. I tested the actual runner at 878905b on the M4, with the same 21-loopback1 procedures, 57ff2d7 guest and ebfee51 host. The integrated profile supplied the game copy, controller bindings and guest GL directory. The interactive test supplied the previous native save and raw input. Direct Continue, horizontal motion, menu controls, exact restoration, tint placement, intact save, loaded libraries, 2400 by 1504 hardware HEVC and exit 0 passed. No Venus refusal occurred. All 42 matrix tests passed on Linux. The Mac passed 40 with two Linux-only skips. The Mac is released and all new guest disks were recovered through the guard. Windows remains on hold pending user authorization. No shared production dispatch was enabled. TASK-26 still needs cross-application validation.

PR 78 merged as 2263524 before the Windows check. The follow-up on task-2-mgba at f4a0f79 is not part of that merge. The desktop ran 10761e6 with the .AppImage suffix recorded in f4a0f79. The unmodified official x86-64 build matched the M4 revision d1ffd5840. Both Windows sessions used TASK-4’s process-local AMD 25.8.1 and g10 Layer setup. QEMU and application library checks passed. Controller input produced a native 131,088-byte save. Continue in a fresh guest and profile reproduced the original scene and the position after moving up pixel for pixel. Moving back restored the original. The shader changed only x=72..2327, y=0..751. Decoded HEVC showed Continue, the tinted scene and both positions. Both sessions used hardware capture and encode, and the restored application exited with code zero. Both guest disks passed guarded recovery. The PC is released. Windows passed 40 tests with two skips. Linux passed 42. No performance or installed-driver result is claimed.

The user requested closure after merging the Windows work. Verified both PR 78 (2263524) and PR 79 (e80cfa3) on origin/main. Criterion 4 remains unchecked because neither PR changed production dispatch. TASK-26 covers that cross-application requirement.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @task-2-mgba
created: 2026-12-19T06:11:40Z

---

Should TASK-26 own production graphics selection under criterion 4? The Windows follow-up needs a merge decision because PR 78 already merged.

---
<!-- COMMENTS:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The official mGBA development build has separate ARM64 and x86-64 pins on main. Direct controls, in-game save, fresh reload, shader placement and hardware video passed on the M4 and the Windows desktop with the isolated TASK-4 graphics setup. Linux passed 42 tests and Windows passed 40 with two skips. PRs 78 and 79 are merged. Production library selection remains unchanged and is tracked under TASK-26.
<!-- SECTION:FINAL_SUMMARY:END -->
