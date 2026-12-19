---
id: TASK-19
title: 'C5: Run Steam and Proton with accelerated graphics'
status: In Progress
assignee:
  - '@task-19-steam-proton'
created_date: '2026-12-19T01:12:18Z'
updated_date: '2026-12-19T13:14:11Z'
labels:
  - compatibility
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L85
  - https://github.com/nyc-design/Gamer-Arcade/pull/82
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
- [x] #1 Exercise Steam desktop, Proton and G01 with hardware rendering, streaming and save restoration.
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

The user approved pursuing the shared Windows Vulkan blockers on December 19. Remove the fixed device registration limit and test the renderer independently before repeating the real workload. Check the actual DXVK requirements against Venus and prefer an official compatible release without masking unsupported features. Test both launch choices. Keep the shared renderer patch only with independent coverage and follow the single PR workflow.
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

December 19, 2026, Windows x64 at be7a6a4: Recovered the failed G01 launch on the fresh disk. The interrupted private library transfer left 1,738 unreadable empty files instead of Proton symlinks. Restored their exact targets from the integrity-checked archive and verified all 1,899 links. No change to Proton, the game or production. Steam signed in without interaction. Proton finished prefix setup and exposed the cloud save under AppData/Local. Correction: the newly created middle row is labeled 02 in the game and uses file index 0001. The game confirmed a successful load. Controller input moved the character, opened Party and selected Items. The game opened the render node with Gallium, Venus and OpenGL. A game-only 2400x1504 HEVC recording decoded 1,158 frames. The ordered scene comparisons matched at frames 135, 255, 390, 510, 630 and 750. The first and fourth field views were similar. Capture used Wayland DMA-BUF with two VA-API opens and no reported CPU path. QEMU video activity appeared in 30 of 34 samples. Both copies of all nine files matched after exit. The journal fault check found no matches. Steam exited 0, the profile locked, and the VM and listeners stopped. ARM, authorized G02, production authentication and matched native performance are separate checks.

Windows x64, be7a6a4: Ran the official desktop through the launch procedure with a mock steam_token in the private agent secret file. The file monitor detected a control read before launch and no opens or reads by Steam across 137 seconds. The console search found the control command but no matching refresh_token, refreshtoken or steam_token command. The encrypted profile signed in. This rules out automatic consumption of that file in this run, not other integrations. No real refresh token was used. The agent removed the file, Steam exited 0, the volume locked and the guest stopped. A separate Windows game with DX9 and DX10/11 launch options is a candidate for DXVK. No new title was installed.

December 19, 2026, Windows x64 at be7a6a4: The owner accepted the Civilization V agreement. Steam installed Windows build 26577625 using Proton Experimental. Both signed client launcher selections (DirectX 10/11 and DirectX 9) reached first-run setup in separate boots. QEMU exited in amdvlk64.dll twice with exception c0000005 at offset 0x1e5e2f. Neither run verified a game frame or the game renderer. Both boots passed the four graphics controls with the same renderer and driver. The Windows Vulkan translation layer reported its eight-device table was full, but a successful earlier run also had the warning. A Proton helper reported that DXVK 3.2.1 could not use the Venus adapter because VK_KHR_load_store_op_none was unavailable. Neither symptom establishes the cause of the crash. The Digimon restore check still passed after the first crash. No production change. The tested branch has no unique commits over main. Keep criterion 1 limited to the separate Digimon result. ARM and the authorized G02 fixture remain open.

PR 82 at 8cf7b5b removes the Windows renderer device registration limit and keeps entries stable during removal. The standalone check failed on the original registry. The patched registry passed the check with 32 live devices. Lock validation, ordered application, shell syntax and queue fence checks passed. Windows trial pending.

PR 82 at 8cf7b5b passed the worker and native Windows CI jobs. The test host loaded the new renderer and passed all four hardware graphics controls. Correction: the renderer appends to its log across boots. The old DirectX 9 trial added six full-table warnings, not thirteen. The new trial added none. With official Proton 10.0-4 the helper created a D3D11 level 11_0 device on Venus. The game setup still crashed at the same driver offset. This is not a DirectX gameplay pass.

Verified PR 82 merge 05ce2eab on origin/main. With Proton 10.0-4 and the same tested renderer, Windows loaded the verified process-only AMD 24.3.1 driver instead of 25.8.1. All four graphics controls passed and the new log segment added no device-limit warnings. At 12:07:17 UTC on December 19, QEMU faulted in amdvlk64.dll (c0000005 at 0x1e5d5f) during Steam DirectX setup, before Civilization V ran. The crash journal was preserved. No test processes or listeners remained.

The user requires playable Civilization V before closure. The PR 82 summary describes the first change only. Trace the setup crash, distinguish renderer and guest behavior from a host defect, then verify a playable turn with hardware rendering, streamed video and real input.

The 25.8.1 and 24.3.1 dumps both contain the same renderer return sites in vkCreateComputePipelines. WineD3D also reached a CivilizationV.exe renderer context before the same fault. The installer was the last observed Steam state, not proof that the installer caused the crash. With host Khronos validation and a single Venus ring, the same fault followed an invalid dynamic index into an array of YCbCr samplers at set 0 binding 4 (VUID-RuntimeSpirv-None-12205). Shader origin still needs isolation. Do not attribute this to the host alone.

December 19: Civilization V build 26577625 is playable in DirectX 9 through official Proton 10.0-4 and DXVK 2.6.2-23. The downloaded Steam pipeline cache contained ten shader records matching the sampler identifier from host validation. Turning off Steam Settings > Downloads > Enable Shader Pre-Caching in the private guest profile let the game run with default Venus ordering. No driver, game or production image changes. The exact fault owner is not established. On Windows, the verified PR 82 renderer and VM-only AMD 25.8.1 passed four hardware controls. CivilizationV.exe selected Venus on the Radeon. Mouse and keyboard founded Washington, queued a Scout, fortified a Warrior, chose Pottery, advanced from 4000 BC to 3960 BC and reloaded the local autosave at turn 1. All five game captures matched the 2400x1504 HEVC stream in order across 2,224 decoded frames. QEMU used 3D in 68/68 samples and video in 66/68. Only Wayland DMA-BUF capture was reported. The game DXVK log and new renderer segment showed zero DXVK errors and zero command stream errors respectively. Separate image, external-buffer, copy and draw validation errors remain. Reconnect needed the normal fullscreen action. Steam and the guest shut down cleanly. Both prior save sets matched. No DirectX 11, performance or cross-host claim.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @task-19-steam-proton
created: 2026-12-19T08:05:03Z

---

An empty-slot save can propagate through Steam Cloud. Awaiting user authorization before adding a cloud save.

---
<!-- COMMENTS:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Both Windows guest tests reached hardware-streamed, controllable gameplay and save reloads. Digimon used OpenGL and a fresh cloud restore. Civilization V played through turn 1 in DirectX 9 and reloaded a local autosave after Steam shader pre-caching was disabled in the private profile. PR 82 fixed the device registry, not the cache crash. The cache setting is not a production change. ARM and the authorized isolated G02 fixture remain unverified.
<!-- SECTION:FINAL_SUMMARY:END -->
