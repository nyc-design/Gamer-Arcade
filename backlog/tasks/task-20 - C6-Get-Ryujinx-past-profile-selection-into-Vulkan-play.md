---
id: TASK-20
title: 'C6: Get Ryujinx past profile selection into Vulkan play'
status: In Progress
assignee:
  - '@task-20-ryujinx-gameplay'
created_date: '2026-12-19T01:12:19Z'
updated_date: '2026-12-22T07:47:20Z'
labels:
  - compatibility
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L86
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
ordinal: 20000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The Windows profile currently prevents a like-for-like scene comparison with the Mac.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Get past profile selection on Windows.
- [ ] #2 Verify actual Vulkan gameplay and both presets against the same scene on Mac.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Use the pinned Ryujinx 1.4.0 packages with isolated profiles and the same Pokémon Legends Z-A scene on both hosts. Verify profile selection and actual Vulkan gameplay on Windows, then compare movement, tint, scanlines and shader-off pictures at matched settings on the Mac. Use the normal controls and package configuration. Preserve saves and private inputs. Confirm storage, memory and hardware admission before starting each session. Keep TASK-68 separate until the prerequisite is complete.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Open. Ryujinx acknowledged both presets on Mac but not on Windows.

December 22, 2026. Windows tested the pinned 1.4.0 x64 AppImage on 3284c98 with the existing g11 and 52fe127 hardware candidate. A fresh profile reached the game language selector without an emulator account prompt. Two guest Z presses advanced to character selection. Loading was still visible 36 seconds after window creation. The game appeared by 87 seconds. The older 53-second result does not distinguish a slow launch from a profile blocker. The hardware stream used DMA-BUF and VA-API with no reported fallback or journal fault. This does not establish gameplay, a selected device or shader placement. No production change yet.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @task-20-ryujinx-gameplay
created: 2026-12-22T07:09:29Z

---

May I use the Mac after the Windows run for the matched Ryujinx gameplay and shader checks? Mac Development is not visible in this chat.

---
<!-- COMMENTS:END -->
