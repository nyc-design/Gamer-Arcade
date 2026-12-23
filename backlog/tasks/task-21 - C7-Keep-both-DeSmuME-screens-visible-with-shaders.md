---
id: TASK-21
title: 'C7: Keep both DeSmuME screens visible with shaders'
status: In Progress
assignee:
  - '@task-21-desmume'
created_date: '2026-12-19T01:12:20Z'
updated_date: '2026-12-23T08:09:48Z'
labels:
  - compatibility
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L87
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/292e5ff/docs/arcade-status.md#L905-L907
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
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Open. Windows DeSmuME streamed plain with a GTK profile, but shaded runs exited before a window appeared.

M4 preflight blocked both cases. There is no ARM DeSmuME fixture. The pinned AppImage release publishes x86-64 only, and Vulkan has no validated recipe. Windows is outside this assignment.

Handoff on December 20, 2026. At 3940ea6 the pinned Windows guest DeSmuME package rejected the renderer command-line flag. At a55d6ad the GTK profile with Core3D=2 got a plain stream, not verified gameplay. Both shaded cases exited zero before a window opened, including on a fresh-boot retry. The runner now sets the profile. The M4 has no matching ARM64 fixture. No emulator code was changed. TASK-64 depends on this task.

On Windows x86-64 at f2009ce and 7d07b9f the pinned 0.9.13-2 AppImage opened a changing 1280×960 plain GTK window. This is not proof of both screens in play. Shaded launches failed before a window opened. The kernel logged a segmentation fault despite no coredump entry. A shader socket survived the failed process. The matching GL library directory still left the bundled libGL mapped. Switching to X11 or disabling GDK GL did not restore the window. Both disposable disks were reclaimed. No criteria passed.

In the upstream release_0_9_13 source, desmume/src/frontend/posix/gtk/main.cpp:1316–1369 draws each final picture through Cairo. Core3D at lines 3462–3497 selects the 3D engine only. No alternate desmume CLI binary was found beside the launched binary. The CLI source lists only null and software cores. Do not shade the complete window or count a live 3D context as presentation. The official Win64 build instead uploads the combined picture separately from the HUD in frontend/windows/display.cpp:444–453, using legacy glBegin draws at line 315. The shared hook does not capture these draws today. This is a candidate, not a verified fix.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @task-21-desmume
created: 2026-12-23T08:06:32Z

---

May I test the official standalone DeSmuME 0.9.13 Win64 release in an isolated guest Proton prefix and extend the shared OpenGL hook for legacy draws only if the complete picture reaches that path? The pinned GTK package stays intact.

---
<!-- COMMENTS:END -->
