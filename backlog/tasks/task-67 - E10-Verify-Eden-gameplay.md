---
id: TASK-67
title: 'E10: Verify Eden gameplay'
status: Done
assignee:
  - '@task-67-eden-windows'
created_date: '2026-12-19T01:13:01Z'
updated_date: '2026-12-22T09:08:12Z'
labels:
  - workload
dependencies:
  - TASK-1
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L134
  - https://github.com/nyc-design/Gamer-Arcade/pull/98
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
modified_files:
  - AGENTS.md
  - docs/test-matrix.md
  - docs/arcade-status.md
  - testing/matrix/run.py
  - testing/matrix/test_run.py
ordinal: 67000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Use the SHA-256 pinned `3726c5790d` standard GCC AppImage for each guest architecture. Play Pokémon Legends Z-A, save and resume in a fresh session. Keep v0.2.1 measurements separate.

Apply R4 and the applicable API and performance checks to this workload. Share matching evidence with related tasks. Unrecorded cases are not run.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Verify movement, a real save and fresh-session reload in the pinned official Eden build on Vulkan on Mac and Windows without bundled-library workarounds. Record OpenGL as blocked under the December 22 exception, not as a pass.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Run the Windows portion of E10 using the official pinned 3726c5790d build. Retain the original station save. Use the newly passing desktop graphics path and verify loaded libraries and hardware gates before playing. Check actual station motion and controls in the guest and decoded stream, a real save and an independent session reload. Reuse the existing Vulkan baseline. Do not resume Mac or private compiler work. The user chose Vulkan for now; the dual-API criterion stays open.

The user resumed Windows Eden after TASK-4. Check the pinned official build with the verified first-draw and Layer fixes. Distinguish Windows OpenGL from the Mac exception. Reuse matching TASK-6 Vulkan evidence and test only missing gameplay, save and fresh reload checks. Retain original saves. No cold build, shader rewrite or unsupported installer.

December 22, 2026: The user extended the Mac exception to Windows and authorized merge and closure. Keep the pinned Eden OpenGL rows visible as blocked without launching them or requiring them for acceptance on those two hosts. Preserve Vulkan checks, Linux and other applications. Test the runner and record the decision in the matrix and evidence log.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
December 18 handoff: See C1 and gamer-eden-zero-height-composite-2026-12-18. Preserve the station save and distinguish shader input from G2 hardware admission.

Imported from c658f10: Partial. Eden Vulkan restored the station on both hosts. [OpenGL SPIR-V still showed bands](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#local-stream-forwarding-and-eden-opengl-2026-12-18) on M4 even when drawing continued.

[M4 OpenGL SPIR-V](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#local-stream-forwarding-and-eden-opengl-2026-12-18) produced all 32 colored layers and continued drawing in one synchronous run. The station stayed banded. Eden issued invalid range and clear calls. Windows WSL retained 2.2 GiB after the build.

December 19, 2026, Windows at f5e1df0: The Eden matrix check reported two ready and none blocked. The official 3726c5790d amd64 GCC package, preserved station save, isolated 25.8.1 Vulkan library and 52fe127 renderer matched the expected hashes on disk. With the GPU idle and no other trial active, the desktop had 6,201 MiB available against the 6,950 MiB minimum. No guest started. Live module verification, Vulkan controls and motion, a changed game save and a fresh reload remain untested on this candidate. The dual-API criterion remains open.

The user put Windows testing on hold for low storage. No new VM was started. The Windows volume has 15.83 GiB free. The project build tree contains 95 guest data images allocating 194.15 GiB and 40.33 GiB of HEVC captures. No artifacts were removed. Resume only after space is recovered and both memory and storage checks pass.

TASK-46 recovered 134.51 GiB on Windows. The last reading was 150.23 GiB free and 7,211 MiB RAM available. The original station save still matches. At b404d21 the Windows Eden inventory reported two ready and none blocked. No guest ran. Repeat the live host checks immediately before gameplay and use the guarded driver with fresh state. Previous disposable Eden data disks are gone, but recordings and exported saves remain intact. The Mac remains off limits.

December 22, 2026. Windows Vulkan passed manual save and fresh reload on pinned 3726c5790d with 3284c98 procedures, g11 guest, 52fe127 renderer and a process-local Vulkan implementation. The player walked down the platform and made a new 3,093,124-byte in-game save. The transferred digest changed and matched on export and restore. A fresh boot and random profile returned to the new position and the player walked farther to a Talk prompt. Decoded HEVC showed movement and the save confirmation in the first session. Both sessions passed first draw, loaded module and Venus checks. Each had one VA-API open, DMA-BUF capture and no reported fallback or journal faults. No new VM disk. These were guest keyboard checks, not performance tests. Windows OpenGL remains required. No production change.

December 22, 2026. Windows OpenGL is still blocked. With the same new save and matched hardware, the default GLSL path was black before and after the forward input. In a separate clean profile Eden logged OpenGL_SPIRV with asynchronous GPU emulation disabled. The Talk prompt responded at the expected location, but the station was replaced by vertical bands. Both trials passed the first-draw test and mapped the expected guest GLX, Gallium and Venus hashes. Both used Zink and a hardware stream with no journal fault. The ten source commits from the pin to 8bc5628 do not change GL shader generation or specialization. The Mac exception does not cover Windows. No custom shader changes or unapproved builds. Windows is released with no trial processes, listeners, snapshots or pending commands.

The December 22 user decision supersedes the earlier Windows OpenGL requirement. At 3c4927f the new Mac and Windows regression passed after failing on the original runner. All 51 matrix tests, V-NOC and diff checks passed locally. The procedure digest is unchanged.

PR #98 merged on December 22, 2026. Verified merge eb0992c on origin/main and confirmed the five changed files match tested revision 3c4927f.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @task-67-eden-windows
created: 2026-12-19T04:33:54Z

---

Can I close the Claude desktop app normally to free memory for the Windows Eden test, or should I wait for you to free memory?

---

author: @task-67-eden-windows
created: 2026-12-22T07:09:29Z

---

May I reserve the Windows desktop for Eden and the Windows portion of TASK-20? I will check available disk and memory first and will not start benchmarks.

---
<!-- COMMENTS:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The pinned official 3726c5790d build passed Vulkan gameplay, save and fresh-profile restoration on the M4 Mac and Windows desktop. The Mac restored a game autosave. Windows restored a changed manual save and reached the Talk prompt after walking. Under the user-approved exception, PR #98 records OpenGL as blocked on both hosts without launching it. GLSL remains black and SPIR-V remains banded. This is not a dual-API or performance pass. No emulator patch or bundled-library workaround shipped.
<!-- SECTION:FINAL_SUMMARY:END -->
