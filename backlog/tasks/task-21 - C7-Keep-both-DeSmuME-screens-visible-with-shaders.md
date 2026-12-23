---
id: TASK-21
title: 'C7: Keep both DeSmuME screens visible with shaders'
status: Done
assignee:
  - '@task-21-desmume'
created_date: '2026-12-19T01:12:20Z'
updated_date: '2026-12-23T18:15:26Z'
labels:
  - compatibility
  - deferred
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L87
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/292e5ff/docs/arcade-status.md#L905-L907
  - https://github.com/nyc-design/Gamer-Arcade/pull/105
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
ordinal: 21000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The Windows plain session reached a stream but shaded launches exited before a window opened.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify the renderer and both DS screens in play.
- [ ] #2 Require a live window and correct preset transitions, not exit status alone.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Check the ARM fixture and supported renderer before attempting the missing dual-screen transitions. Do not run Windows or substitute unrelated DS results.

Resume on an authorized x86-64 host with the pinned package, or after a supported ARM64 package is staged. Start from the GTK profile rather than the rejected command-line option. Verify the actual renderer and a live moving scene first. Resolve the early exit before checking both DS pictures with tint, disabled, scanlines and restoration. No Vulkan recipe is validated. Do not substitute melonDS results.

The user reassigned this task for Windows x86-64. Use the pinned standalone DeSmuME and the existing GTK profile on the prepared VM. Check the actual presentation API, mapped libraries and guest journal. Resolve the first failed step using supported settings or a shared fix. Verify both screens during play and the live tint, off, scanline and restored sequence. Preserve original inputs and reclaim only guarded disposable state. No Mac, benchmark or substitute emulator.

The user approved the official Win64 standalone trial in an isolated Proton prefix. Reuse the existing runtime without touching Steam profiles. Keep all package configuration in test inputs. Require a separate application-independent regression before any shared OpenGL change. No emulator-specific shader or image logic.

User approved the shared OpenGL outline at 1f07753 and prioritized slow emulation first. Isolate the delay without shaders on Windows before implementing the hook. Require changing screen content with a responsive game. Keep package settings in test inputs only and use no emulator-specific shader or image logic.

Use a temporary Linux MinGW toolchain, approved for this test only. Time an independent Win64 WGL picture and overlay through the same guest Proton and hardware graphics stack. Compare reuse, explicit completion and separate textures before deciding whether a shared change is justified.

The user dropped DeSmuME support for now. Remove E07 from active runner selection, staging and workload requirements on a clean branch from main. Keep the standalone experiment at abc706c separate. Preserve historical IDs, the other DS workload and prior evidence. No libretro trial or shader changes.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Open. Windows DeSmuME streamed plain with a GTK profile, but shaded runs exited before a window appeared.

M4 preflight blocked both cases. There is no ARM DeSmuME fixture. The pinned AppImage release publishes x86-64 only, and Vulkan has no validated recipe. Windows is outside this assignment.

Handoff on December 20, 2026. At 3940ea6 the pinned Windows guest DeSmuME package rejected the renderer command-line flag. At a55d6ad the GTK profile with Core3D=2 got a plain stream, not verified gameplay. Both shaded cases exited zero before a window opened, including on a fresh-boot retry. The runner now sets the profile. The M4 has no matching ARM64 fixture. No emulator code was changed. TASK-64 depends on this task.

On Windows x86-64 at f2009ce and 7d07b9f the pinned 0.9.13-2 AppImage opened a changing 1280×960 plain GTK window. This is not proof of both screens in play. Shaded launches failed before a window opened. The kernel logged a segmentation fault despite no coredump entry. A shader socket survived the failed process. The matching GL library directory still left the bundled libGL mapped. Switching to X11 or disabling GDK GL did not restore the window. Both disposable disks were reclaimed. No criteria passed.

In the upstream release_0_9_13 source, desmume/src/frontend/posix/gtk/main.cpp:1316–1369 draws each final picture through Cairo. Core3D at lines 3462–3497 selects the 3D engine only. No alternate desmume CLI binary was found beside the launched binary. The CLI source lists only null and software cores. Do not shade the complete window or count a live 3D context as presentation. The official Win64 build instead uploads the combined picture separately from the HUD in frontend/windows/display.cpp:444–453, using legacy glBegin draws at line 315. The shared hook does not capture these draws today. This is a candidate, not a verified fix.

At 18c6761 the official Win64 0.9.13 archive matched SHA-256 cbf710b8e6b29f0904e289a9b9a895548a2d7c7af5a3145c8279b97a69a09276 through two download paths. The Windows guest launched it under Proton Experimental in a fresh prefix without sign-in. The OpenGL hook stayed mapped with the GLX, Gallium and Venus libraries. The game window responded to pause and resume. Initial native captures were white even without the hook. A longer trial with a verified local input and the dynamic recompiler showed both game regions changing beyond the initial white frames. The opening ran very slowly. This is not gameplay acceptance. The preset reply remained unapplied.

The independent testing/opengl-shader/legacy.py check at 18c6761 reused testing/image/texel_views.py and reproduced the missing tint without any emulator on hardware Zink/Venus. Both samples were (55,180,180), but the upper sample should have been (155,90,90). The border and overlay matched. Local image (15), matrix (53) and storage (72) tests passed. At 1f07753 the shared hook outline is comments only in opengl-shader/src/lib.rs. The linked checklist is attached to the regression file. Formatting and V-NOC checks passed. No runtime or image behavior has changed. All temporary disks and transfer archives were reclaimed. Windows released.

At 1f07753 on Windows x86-64 the unshaded Win64 release on Proton Experimental 11.0 advanced from frame 1 to 10 in about 9.5 seconds. DirectDraw had no visible counter or picture. The Wine trace showed 830–877 ms between the overlay glTexImage2D entry and glBegin on successive updates after startup. The main thread repeatedly timed out after about 500 ms during that interval. The normal wait is in frontend/windows/main.cpp:1321 in release_0_9_13, separate from Lua. Disabling audio, the limiter or threaded dispatch, changing the 3D core and changing presentation or submission settings did not restore responsive play. A standalone hardware EGL control and a mapped GLX window both uploaded BGRA twice to texture zero with a blended second draw. The seven GLX second uploads took 1.3–15.2 ms. Neither control reproduces the long delay. This does not yet distinguish Wine from the application. No shared driver change is justified. The approved review is recorded in abc706c. Both criteria remain open.

On the Windows host at 1f07753, the isolated MinGW WGL test used the same Proton 11.0 build, pixel format 165 and hardware Zink/Venus. The test completed 24 frames and 48 BGRA uploads. In the six initial frames the second upload took 1.43–11.56 ms, including startup. The release call with a null device and non-null context failed, yet the next frame still completed. Releasing both correctly, waiting for GL completion and using separate textures also showed no long interval. A direct Proton launch traced all 48 draws with no upload-to-draw interval above 34 ms. These tests do not reproduce the standalone application delay and do not establish its cause. No production code changed. Neither criterion is met.

On December 23, 2026 the owner withdrew DeSmuME support for now. Do not run further C7 or E07 trials, including the libretro alternative. E07 no longer gates package checks or gameplay. TASK-64 and the E07 portion of TASK-18 are outside support. The original shader work is preserved separately at abc706c. The owner should archive the canceled gameplay checks rather than mark them passed.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @task-21-desmume
created: 2026-12-23T08:06:32Z

---

May I test the official standalone DeSmuME 0.9.13 Win64 release in an isolated guest Proton prefix and extend the shared OpenGL hook for legacy draws only if the complete picture reaches that path? The pinned GTK package stays intact.

---

author: @task-21-desmume
created: 2026-12-23T08:48:56Z

---

Please review the shared legacy OpenGL draw flow at 1f07753. It covers context-local texture zero, replay only for measurement, and restoration before overlays. The separate slow startup and the four live preset transitions are still open.

---

author: @task-21-desmume
created: 2026-12-23T10:31:12Z

---

May I evaluate the DeSmuME libretro core with the existing RetroArch frontend, hardware OpenGL and the same two-screen scene? This would be a separate candidate, not a standalone pass.

---
<!-- COMMENTS:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The owner withdrew DeSmuME support. PR #105 merged as 09108a8 on December 23, 2026. Verified that origin/main contains 74c15de and the three merged files match the tested revision. The runner and workload documentation no longer require DeSmuME. E07 remains reserved and melonDS retains E06. All 53 matrix tests passed locally and the CLI rejected --only desmume. This task closes by scope decision, not by a gameplay or shader pass. Leave the original criteria unchecked.
<!-- SECTION:FINAL_SUMMARY:END -->
