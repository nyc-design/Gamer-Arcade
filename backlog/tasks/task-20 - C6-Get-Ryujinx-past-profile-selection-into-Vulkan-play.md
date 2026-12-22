---
id: TASK-20
title: 'C6: Get Ryujinx past profile selection into Vulkan play'
status: In Review
assignee:
  - '@task-20-ryujinx-gameplay'
created_date: '2026-12-19T01:12:19Z'
updated_date: '2026-12-22T10:29:03Z'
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
- [x] #1 Get past profile selection on Windows.
- [x] #2 Verify actual Vulkan gameplay and both presets against the same scene on Mac.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Use the pinned Ryujinx 1.4.0 packages with isolated profiles and the same Pokémon Legends Z-A scene on both hosts. Verify profile selection and actual Vulkan gameplay on Windows, then compare movement, tint, scanlines and shader-off pictures at matched settings on the Mac. Use the normal controls and package configuration. Preserve saves and private inputs. Confirm storage, memory and hardware admission before starting each session. Keep TASK-68 separate until the prerequisite is complete.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Open. Ryujinx acknowledged both presets on Mac but not on Windows.

December 22, 2026. Windows tested the pinned 1.4.0 x64 AppImage on 3284c98 with the existing g11 and 52fe127 hardware candidate. A fresh profile reached the game language selector without an emulator account prompt. Two guest Z presses advanced to character selection. Loading was still visible 36 seconds after window creation. The game appeared by 87 seconds. The older 53-second result does not distinguish a slow launch from a profile blocker. The hardware stream used DMA-BUF and VA-API with no reported fallback or journal fault. This does not establish gameplay, a selected device or shader placement. No production change yet.

Windows now reaches the matched station and walks to the Talk prompt on Ryujinx 1.4.0 Vulkan. At 3284c98 on g11 and 52fe127 the game created both account and device storage. With the app stopped, the clean account slot accepted the manual game save from TASK-67. On relaunch the Vulkan layer tinted the upper half of the 2400 by 1350 game within the 2400 by 1504 output. The 1:1 alternating-row means changed from 121.01/120.85 without the shader to 90.46/120.62 with scanlines. After walking they were 89.07/118.62, then 119.04/118.82 when disabled. The application mapped the expected Venus and Gallium libraries. Hardware first draw passed. DMA-BUF and one VA-API open, no reported fallback or guest faults. The VM stopped cleanly. No driver change or profile fabrication. The matched Mac check remains outstanding.

The user granted Mac access for the matched station, movement and shader comparison. Reuse the Windows evidence. Test the Mac with an isolated profile and verify guest disk cleanup.

December 22, 2026. Mac at 7e51e01 used the official 1.4.0 ARM64 AppImage, 21-scanline1 procedures, a local g11 image and the tested Vulkan layer. Ryujinx selected Venus on Apple M4. The game created account and device storage. Only the empty account slot received a verified copy of the Mac station autosave while Ryujinx was stopped. Walking in Lumiose Station reached the same Talk prompt as on Windows. The starting saves differ, so this is a matched scene, not a frame-identical replay. At 2400 by 1504 the game occupied rows 77 through 1426. Tint covered only rows 77 through 751. At the prompt, alternating row means were 116.00/115.84 with shaders off, 87.29/116.19 with scanlines and 115.99/115.84 off again. The initial launch could not open an SDL3 audio device, switched to Dummy and aborted. The Talk sequence used SDL3 with a process-local PulseAudio selection. Removing that selection and relaunching the same profile also passed movement and both presets with active PipeWire audio. This was a guest-output test, not streaming, performance or save portability certification.

A second fresh profile using default SDL3 with no driver override reached the game language selector on Apple M4 after the guest audio service was ready. The default restored profile also mapped the expected Venus, Mesa and Vulkan shader libraries. The original save hash is unchanged. The guest shut down normally and the storage guard reclaimed its disk. No pending commands, snapshots, trial listeners or VM remain. Final host free space was 105.92 GB. Mac released. The first cold audio failure has not been proven fixed. The runner allowance measures time to a window, not time to gameplay, so changing it would not resolve that failure.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @task-20-ryujinx-gameplay
created: 2026-12-22T07:09:29Z

---

May I use the Mac after the Windows run for the matched Ryujinx gameplay and shader checks? Mac Development is not visible in this chat.

---
<!-- COMMENTS:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Both TASK-20 gameplay criteria passed on the official Ryujinx 1.4.0 packages. Windows reached the game without an emulator profile prompt. Windows and Mac both reached the Lumiose Station Talk prompt on Vulkan. The guest pictures verified upper-half tint, alternating scanlines, movement and return to the unshaded scene. The first Mac audio initialization failed once. Later default launches worked without a permanent override. No repository change or evidence-only PR was needed. Performance and TASK-68 remain separate.
<!-- SECTION:FINAL_SUMMARY:END -->
