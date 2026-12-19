---
id: TASK-19
title: 'C5: Run Steam and Proton with accelerated graphics'
status: In Progress
assignee:
  - '@task-19-steam-proton'
created_date: '2026-12-19T01:12:18Z'
updated_date: '2026-12-19T10:18:23Z'
labels:
  - compatibility
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L85
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
ordinal: 19000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Working ELF32 controls do not prove that the desktop, translation layer and game can start together. Keep G01, G02 and P03 evidence distinct.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Exercise Steam desktop, Proton and G01 with hardware rendering, streaming and save restoration.
- [ ] #2 Verify ARM execution separately.
- [ ] #3 G02 requires an authorized isolated fixture.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Reuse the Windows hardware ELF32, SteamCMD and bootstrap linkage results. Keep P02 and P03 separate from G01. Confirm exclusive host access, storage, client delivery and the authorized game before a VM trial.
2. Start the unmodified Steam desktop with a private guest profile and the existing session launcher. Have Steam supply Proton and its matching runtime. Keep sign-in and account data outside captures, exports and the shared mount.
3. Verify the installed build and executable for 1042550. Exercise DirectX through Proton and confirm the selected GPU, moving game, controller response, hardware-streamed picture, save and restoration in a fresh session. Fix shared failures with focused regressions and preserve the original evidence.
4. Assess ARM64 execution separately before reserving the Mac. Keep G02 isolated pending an authorized fixture. Defer performance measurements until explicit idle confirmation.

Verify command-secret delivery with a mock, check for a supported desktop token exchange, then test the official client remembering an owner-approved login on a protected profile across guest replacement. Keep private data out of tests, exports and the shared mount.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. Both [g9 images](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#multilib-build-and-graphics-checks) built. Windows [ELF32 OpenGL and Vulkan rendered correctly](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#matched-windows-vulkan-output). No ARM x86 execution or installed Digimon fixture.

[Windows ELF32 hardware OpenGL and Vulkan output passed](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#matched-windows-vulkan-output). The image includes the matched drivers from #48.

At be7a6a4 the matrix blocks G01 even for a valid host manifest. The existing desktop control runs only the loader and the other Steam control runs SteamCMD with +quit. No actual Steam desktop launch is implemented in the matrix. The ARM64 image has no x86 translation. No hardware is reserved.

Windows 5800H: be7a6a4 launcher, 57ff2d7 guest with Layer candidate, 52fe127 renderer and process-only 25.8.1 driver. All four graphics controls passed. The signed launch ran Valve steam.sh in a private writable copy of the cached bootstrap. Steam updated to 1797451042 and displayed its sign-in window. The running 64-bit Steam client and web helper both opened the render node and mapped the verified Gallium and Venus libraries. This is desktop startup, not a game or a performance result. Account authentication is required before exercising the licensed game.

Windows 5800H: The user authenticated and accepted the game license. Steam installed G01 build 23932740, Proton Experimental 27263902 and Steam Linux Runtime 4 build 26572300 in the guest. Digimon used opengl32.dll, Zink and hardware Venus, not DirectX. Two launches loaded the same existing Chapter 18 save. Keyboard worked. A brokered controller added during play was ignored. With the same pad present before the second launch Wine opened the device, A restored the save, Y opened the party menu and D-pad Down selected Items. The seven existing save files remained byte-identical. The unrecorded HEVC session reported only direct DMA-BUF, one VA-API open, no CPU route, an unknown fallback peak and host video activity. No crash reports. Steam exited 0 and the guest and mocks closed. No matched score, decoded game capture, fresh new save, DXVK, ARM or G02 claim.

The user approved testing both token delivery and an encrypted private Steam profile on the Windows test machine. They authorized one new save only in an empty slot. Do not overwrite any existing saves.

Steam desktop 1797451042: the owner authorized the official Linux client once. Steam exited 0, the encrypted volume locked, and QEMU and the mocks stopped. A new VM boot and session with a separate game library unlocked the same protected profile and reached Steam, Friends and the owned Digimon install dialog without another Steam Guard prompt. The new library still requested the game EULA. This verifies one machine and reused data volume only. A synthetic steam_token reached the private guest runtime file and was removed, absent from parameters and environment values. The client launcher scripts have no direct token input. No real desktop token exchange or cross-machine claim.

The same protected sign-in launched G01 build 23932740 with the controller already present. Wine opened the broker output. Loaded Chapter 18, moved, selected the empty middle row and created a new save successfully. The two original slots and all seven original files remained identical. The new save is 843568 bytes with 784 bytes of slot metadata. The 2400×1504 HEVC game-only capture decoded 1165 frames. Six guest references matched in order including party, items and movement. After the recorded stream disconnected the game still had a window, but the next reconnect showed a static black picture. Steam shutdown exited 0 and cloud logs showed upload completion. No performance claim. The clean-disk restore must still prove the new slot loads.

December 19, 2026: The user authorized the one empty-slot save including Steam Cloud sync, resolving comment 1. On Windows at be7a6a4 the encrypted Steam profile signed into a newly enrolled guest on a fresh data disk without another approval. The restored installation had no Proton prefix or active G01 cloud cache. After launch all nine files, including the new slot and all seven prior files, matched the protected copies byte for byte and still matched after Steam exited. The new prefix used Local Settings/Application Data rather than AppData/Local. The game process exited before a playable window was verified. Loading the restored slot in game remains open. The stream used Wayland DMA-BUF and one VA-API session with no CPU path reported. The journal fault check found zero matches. Steam exited 0, the encrypted volume locked and the VM and listeners stopped. This is a private trial, not production token sign-in. No production change or PR.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @task-19-steam-proton
created: 2026-12-19T08:05:03Z

---

An empty-slot save can propagate through Steam Cloud. Awaiting user authorization before adding a cloud save.

---
<!-- COMMENTS:END -->
