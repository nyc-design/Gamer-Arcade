---
id: TASK-1
title: 'C1: Restore moving Eden OpenGL station gameplay'
status: Done
assignee:
  - '@task-1-eden-opengl'
created_date: '2026-12-19T01:09:31Z'
updated_date: '2026-12-19T04:12:15Z'
labels:
  - compatibility
  - eden
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L81
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
priority: high
ordinal: 1000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The station is playable on Vulkan, but a visible overlay hides black or banded 3D output on OpenGL. Keep official releases and both VM hosts in scope. Windows hardware admission (G2) and the application compositor are different problems. Reuse E10 for workload coverage.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Show the same moving 3D station scene on both APIs on both hosts with automatic pad mapping, analog movement and save recovery.
- [x] #2 Compare with a working OpenGL reference.
- [x] #3 Do not infer an Eden cause from G2.
- [ ] #4 Verify layered pixels, loaded libraries, hardware streaming, intact saves and no Venus refusal without rewriting application shaders or weakening validation.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
I own Mac compatibility work only. I will check how the restored profile and the official shader compiler select texture dimensions, then isolate a supported configuration that changes the faulty composition. If the cache is excluded, I will compare the corresponding Vulkan operation and check maintained release options. I will verify any working path against the saved station, real controls, layered pixels, loaded libraries, stream and fresh recovery. I will stop for host coordination before Windows or if the remaining solution would require application changes. No benchmarks, application changes or validation bypasses.

Reopen the investigation at the user’s request. Check public Eden documentation, issues and related fixes, trace the official OpenGL calls and their guest and host implementations, and distinguish advertised support from observed behavior. Focus on identifying a concrete shared defect before changing any code.

Check whether maintained Mesa queue controls prevent the separate Venus recording refusal under sustained OpenGL work. Verify the actual extension list and function resolution on the same guest.

Privately test early release of stale Zink query references on query reuse. Require a separate regression and the same live station scene. Do not change either host limit or ship a settings override.

The user approved a single private cold build of 3726c5790d. Compare the same executable with and without an OpenGL texture dimensionality check against the same station save on the M4. Keep release assets and production unchanged. Check the loaded driver, query results, output detail, movement, context lifetime and save integrity.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
December 18 handoff: On M4, official 3726c5790d with synchronous OpenGL SPIR-V and the Layer candidate produced color in all 32 layers, not a playable station. Shader 0x8427a75 queries a 1D height of zero before sampling a 2D texture with Y clamped to zero. Varied input rows became identical before encoding. The wrong specialization is a hypothesis, not a proven cache fault. The restored opengl.bin, use_disk_shader_cache=false and the same Vulkan draw are untested. If no supported setting works, report that limit. Do not modify Eden or start a cold build.

Read project memories gamer-eden-zero-height-composite-2026-12-18 and gamer-eden-hardware-gates-2026-12-18 for private evidence. Do not repeat geometry, noreorder, fallback, stock bind, matched camera, long debug, memory sync, macro HLE, handheld or v0.2.1 launch trials. The Windows candidate stopped before Eden. Coordinate exclusive host access with the user before any trial.

Imported from c658f10: Partial. [Eden nightly](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#verification-record-2026-12-18) on Vulkan reached the station, moved, saved and restored on both hosts. [OpenGL remained black behind the overlays](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#station-gameplay-comparison-2026-12-18) across multiple gameplay intervals on both hosts. The composite lost the lit scene before encoding on [Windows](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#windows-station-composite-inputs-2026-12-18) and [M4](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#mac-station-composite-inputs-2026-12-18). On M4, [a failed vertex shader link](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#mac-station-shader-installation-2026-12-18) left the previous program active. Windows also confirmed a failed link and stale stage. The [later OpenGL SPIR-V stall](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#station-submission-and-maintenance-decision-2026-12-18) is a separate failure.

[M4 OpenGL SPIR-V](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#local-stream-forwarding-and-eden-opengl-2026-12-18) produced all 32 colored layers and continued drawing in one synchronous run. The station stayed banded. Eden issued invalid range and clear calls. Windows WSL retained 2.2 GiB after the build.

December 19, 2026: Mac work is blocked. No new playable scene or production change. On 3726c5790d, M4 package ebfee51, image 57ff2d7 and loopback boot 08ee588, both restored OpenGL profiles contained no opengl.bin. With persistent shader caching confirmed off, Eden emitted the identical 1D compositor. High GPU accuracy, Accurate fence behavior and Safe DMA also left it unchanged. For the same guest shader hash, the fresh GL compilation recorded a zero handle at constant buffer 2 offset 0x20 and selected Color1D. The Vulkan shader queries and samples a single 2D texture at that slot and showed moving output. Why the GL handle is zero is not established. No supported fix found. Do not repeat either configuration or modify application shaders.

Both GL sessions lost the Eden context at the 2816 MB Venus recording and object limit, despite clean runner exits. Vulkan peaked at 611 MB. Do not raise the limit. Host and guest libraries, HEVC streams, save integrity and shutdown were verified. The matching earlier hardware controls passed separately. All three new disks were reclaimed by the guard. See project memory gamer-task1-eden-compiled-null-handle-2026-12-19. A working OpenGL reference, movement, fresh playable restore and Windows verification remain outstanding. Windows G2 is separate. No Windows access used.

December 19, 2026: The M4 API audit of 3726c5790d observed 118 of 196 OpenGL commands through pass 108 on GL 4.6 compatibility. Both stages linked. The original program pair stayed bound while the input changed from 1×1 to 1920×1080. The size query still used a separate 1D texture. The Vulkan cache for the same guest shader records three variants. The first also sees a null 1D handle, but two later variants see the real 2D handle. The OpenGL graphics key in gl_shader_cache.cpp:372–407 does not distinguish these inputs. Both GLSL and SPIR-V explicitly generate a zero height for 1D. These results rule out a missing GL entry point as the source of the zero height. The public Eden tracker has separate OpenGL defects but no matching report found. Both short captures passed hardware controls, library checks and save integrity. Peaks were 2078 MB GL and 421 MB Vulkan. Longer GL runs still lose the context. Keep the 2816 MB limit.

The extended M4 capture resolved 196/196 entry points and used 131 across 31,926,197 calls through pass 720. No extension-only call was used. The 303 reported extensions include GL_ARB_gl_spirv, GL_ARB_shader_viewport_layer_array and GL_ARB_multi_bind. The guest requested 32,960 live occlusion slots against 32,768 available when vkCmdBeginQuery lost the Venus context. Synchronous queue submission kept host recordings under 1 GB but did not correct the zero-height compositor. A separate title-only capture failed the controller precondition and is not a gameplay result.

A private change to zink_begin_query released stale occlusion slots when a shorter query reused the same object. With the same Mesa queue setting and trace, the M4 run advanced from 52,983 GL query starts before context loss to at least 119,547 and normal shutdown. Peak requested occlusion slots dropped from 32,960 to 6,656. Host recording memory peaked at 936 MB. All three graphics checks, loaded hashes, saved data and opposite analog inputs passed. The official compositor still produced bands at pass 1,440. No change to production or either host limit.

In a separate M4 test without Eden, eight GL queries each spanned 513 passes. Reusing all eight twice for one pass left 4,592 Vulkan occlusion slots allocated before the change and 512 after it. Counts and timestamps passed in both runs. The private patch applies cleanly after the 57ff2d7 query change. Remove the patch when maintained Mesa releases the unused entries on reuse. The station run used VN_PERF=no_async_queue_submit in both arms and has no default-queue or Windows coverage. The current blocker is the official OpenGL program retaining a one-dimensional size query after the texture changes. A working official OpenGL reference is still required.

The private diagnostic build of Eden 3726c5790d linked successfully. Both cases use the same executable and differ only in whether Eden rechecks the texture type before reusing a pipeline. The saved source clears graphics_key.raw before each lookup (gl_shader_cache.cpp:378), so the diagnostic bit cannot carry over to another draw. The Mac memory check stopped the preflight before either guest launched. No release or production files changed.

On the M4 the private OpenGL SPIR-V diagnostic restored the moving 3D station and the two camera views reached the hardware HEVC stream. The same executable, driver, save and controls reproduced bands with the check disabled. The enabled run rechecked the texture at buffer 2 offset 0x20 when handle 270532890 appeared. Eden then compiled a 2D variant instead of reusing a program that queried 1D height. By pass 12 the linked programs changed from 62/63 to 70/71. At pass 1440 the five sampled output rows changed from 161/162/162/162/161 to 143/104/97/104/94. The camera moved with positive right-stick input and returned near its initial view under negative input. In the center crop at 48 s, 103 features matched the official Vulkan reference with the check on and none with it off. Decoded HEVC frames matched the two guest views with 302 and 327 features. Both runs passed library hashes, driver checks, input writer and save recovery. No Venus refusal or context loss occurred. This is a working private OpenGL reference only. Official Eden still reuses the stale pipeline. No production or release files changed. Windows was not tested.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed by user decision on December 19, 2026. Use Vulkan for Eden for now. Stock OpenGL could not render the moving station correctly with the tested official 3726c5790d build. Eden reused a shader compiled for a 1D texture after the binding became 2D. Only the private M4 diagnostic that rechecked the texture type restored the picture. No stock OpenGL solution was demonstrated, and no fork or production change shipped. The M4 diagnostic passed the graphics, library, streaming, input and save checks without a Venus refusal. This is not a dual-API pass on both hosts. The official nightly previously reached the station, moved, saved and reloaded on Vulkan on both the M4 and Windows desktop. The separate Windows first-draw failure in TASK-4 can block validation before Eden launches. TASK-67 remains separate.
<!-- SECTION:FINAL_SUMMARY:END -->
