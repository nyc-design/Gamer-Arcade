---
id: TASK-26
title: 'G6: Select guest graphics libraries without breaking bundled applications'
status: Done
assignee:
  - '@task-26-guest-graphics'
created_date: '2026-12-19T01:12:23Z'
updated_date: '2026-12-19T06:58:30Z'
labels:
  - graphics
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L93
  - https://github.com/nyc-design/Gamer-Arcade/pull/80
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 26000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bundled graphics stacks may bypass the boot-selected driver. A broad library override also replaces unrelated dependencies. Coordinate shared dispatch changes with C3 and C1.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Confirm the intended Mesa and Venus mappings on two relevant bundled applications and a non-bundled control.
- [x] #2 Preserve unrelated libraries and native launch behavior.
- [x] #3 Verify real pictures, not process maps alone.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Reuse the Mesa-only directory and supported SHARUN_MESA_PATH mechanism from PR 50. Keep native, virgl, explicit environment settings and older images unchanged. Rebuild the signed launch procedure input and pin a separate matrix candidate. Verify the guest library hashes, bundled application dependencies, guest pictures and decoded video for Azahar, Dolphin and an unbundled control on the Windows desktop. Use the TASK-4 process-local driver and Layer control. Preserve the separate mGBA GL frontend test and re-use prior Mac results where identical. Do not use the Mac.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
December 18 handoff: See gamer-mgba-m4-moving-opengl-2026-12-18 for isolated guest dispatch evidence, not a global override or production approval.

Imported from c658f10: Partial. The private Mesa prefix in #50 loaded image drivers on both hosts. A system-wide prefix broke unrelated libraries.

PR 80 at 62da4fc integrates the provider from PR 50 and adds a new matrix digest. The hardware test at 5bc51b1 verified the existing 57ff2d7 guest provider, 111 package links, TASK-4’s process-local AMD 25.8.1, renderer 52fe127 and the Layer candidate inside disposable guests. Azahar and Dolphin each loaded guest Mesa and Venus in three OpenGL samples while retaining bundled Qt, libpng, C++ and GL dispatch. The unbundled control loaded system GLX Mesa, Gallium and Venus. Decoded HEVC showed the Pokémon X language screen, Colosseum confirmation and Story Mode screens and moving gears. The Dolphin movie originally forced Vulkan. The matching OpenGL movie changed only the backend field. The separate mGBA case restored its save and matched all five reference pictures. All three guest disks passed guarded cleanup. Windows is released. The Mac was not accessed. No performance claim or default g9 rebuild. Linux passed 62 tests. Windows passed 47 with three platform skips.

Modified files: AGENTS.md, docs/arcade-status.md, docs/session-tooling.md, docs/test-matrix.md, image/Dockerfile, procedures/launch.py, testing/matrix/run.py, testing/matrix/test_run.py and testing/storage/test_lifecycle.py.

Merged PR 80 at the user’s request. Verified commit 62da4fc is on origin/main at be7a6a4 and the image definition, launcher and runner match the tested branch.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The launcher now supplies a Mesa-only directory to sharun on VM Zink launches. Generated procedure tests preserve native Linux, virgl, missing selections, explicit choices and unrelated library settings. Two bundled applications and a system control passed mapping and picture checks on Windows. This is not general gameplay certification or a release build. PR 80 is ready for review.
<!-- SECTION:FINAL_SUMMARY:END -->
