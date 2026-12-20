---
id: TASK-4
title: 'G2: Restore the first Windows draw and hardware query results'
status: Done
assignee:
  - '@task-4-windows-draw'
created_date: '2026-12-19T01:12:06Z'
updated_date: '2026-12-20T10:19:47Z'
labels:
  - graphics
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L89
  - https://github.com/nyc-design/Gamer-Arcade/pull/91
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
priority: high
ordinal: 4000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A draw can disappear before any query, even outside the VM. Hardware admission fails before Eden. Do not use that result to explain C1 or repeat a failed candidate unchanged.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Pass the original no-clear draw in a fresh process, preserve untouched pixels, pass all query counts through 513 and reuse, and verify VA-API and presentation on both hosts.
- [x] #2 Never add a warm-up clear to pass.
- [x] #3 Verify red then green layered output on the hardware path without bypassing texel or query checks.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Reuse the native and guest failures, the working second-driver comparison and the original no-clear controls. Test whether explicit Vulkan state, image allocation or submission choices restore the first point without changing its pixels or shaders. 2. Apply only a supported, shared correction that also works on independent operations. Keep TASK-1 changes separate. 3. Verify a fresh draw with 24 untouched neighbours, texel views, all query counts through 513 and reuse, layered red then green, presentation and VA-API. Reuse unchanged Mac evidence or request a Mac window for affected checks. No warm-up clear, installation, fallback or weakened gate.

The user approved a Windows desktop driver comparison. Check official packages for the same GPU model and use an isolated signed Vulkan implementation for the frozen point test before considering system changes. Verify the loaded module and feature support, then run the unchanged guest gates if a native candidate passes. Do not downgrade the desktop system to explore a hypothesis.

The user approved a Windows compatibility preflight and a separately configured, verified Vulkan implementation for the test VM process only. Keep working systems on the default driver. Do not bundle drivers, install packages or change system settings. Verify gameplay, controls, saving and a fresh reload with the shared graphics candidate on the Mac. The user reserved the Windows PC for another chat, so defer all live Windows checks until access is granted. The Eden OpenGL exception covers the Mac only.

Reconcile the two g10 Zink patches separately with Mesa 26.3.2, include the tested Layer change and its regression, and retire the two unused D3D12 patches for a new Mesa build. Verify package publication cannot replace existing assets. Test the launcher on signed procedures and keep the new matrix identity separate.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
December 18 handoff: The 5f84ebf Windows hardware candidate passed texel_views but query_results returned zero for 15 passes. spirv_layer returned eight zero bytes with GL error 0 instead of red then green. No Eden launch occurred. Do not test 05bc5aa. Read gamer-eden-hardware-gates-2026-12-18 and gamer-g2-windows-dual-api-2026-12-18.

Imported from c658f10: Open. Windows Zink reached GL 4.6 and passed the texel probe. A [point disappeared even without a query](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#windows-draw-under-vulkan-tracing-2026-12-18). A [second native implementation](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#windows-native-driver-comparison-2026-12-18) passed a reduced feature comparison. [Correcting the queue fence](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#windows-queue-fence-validation-2026-12-18) left all 25 pixels blue and the first 15 passes at zero samples.

The [same hardware through a second Vulkan implementation](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#windows-native-driver-comparison-2026-12-18) produced one white center and 24 blue neighbours. The default path kept all 25 blue.

On Windows with the existing Radeon Vulkan driver, the captured native draw reported 1 input vertex, 1 primitive, 1 vertex shader invocation, 1 clipping invocation, 1 clipped primitive and 0 fragment shader invocations. Both the point and a scissored full-screen triangle failed. Linear vs optimal tiling, alternate formats, heap, depth attachment and explicit state did not restore the point. A submitted image-to-image copy even between unrelated images before submission restored 1 sample and 24 blue neighbours. Recording the copy without submitting it failed. This is a negative control, not a reason to add a warm-up. No production change or guest pass.

At f5e1df0, fresh Windows native tests with separately compiled and validated shaders, explicit vertex data and swapchain support also returned zero. The copy control succeeded even if the original draw had already been recorded. This rules out an attachment-specific upload fix. No usable second full-featured Vulkan driver was found on the desktop. No warm-up, system change, guest relaunch or production change. All trials stopped. Reuse gamer-g2-rasterization-control-2026-12-19.

The user approved the Legion Go comparison. Connected through the Windows desktop and confirmed a different Radeon driver (32.0.23044.19). The interactive preflight stopped before the first native draw because the Legion settings menu used the GPU throughout both sampling windows. The original test entry point was restored and verified. No driver or system settings changed.

The user authorized closing the Legion settings menu. A matched native comparison with the captured Vulkan 1.3 shader pair and identical test script (SHA-256 a5a71b78…) passed in two fresh Legion processes on driver 32.0.23044.19: one white center, 24 blue neighbours and one precise sample. The desktop on 31.0.21927.6001 left 25 blue with zero samples. Clipping produced one primitive on both, but fragment invocations were 1 vs 0. Only the test process had GPU usage above the gate during the measured submissions. No warm-up or extra copy. Both architecture and driver changed, so this is not proof that a driver update alone fixes the desktop. Native comparison only.

Legion guest preflight returned zero allocatable guest memory. Last reading was 4431 MiB free against a 3072 MiB guest minimum plus 1536 MiB host reserve. No VM started. Restored the original scheduled test script by hash, confirmed Ready, and verified no trial processes on either PC. No production change. The full guest checks and desktop correction remain open. Preserve the clean native pair in project memory gamer-task4-legion-native-comparison.

On the same 5800H host and current Windows kernel driver, the unchanged native replay (a5a71b78…) passed with the signed Vulkan libraries from AMD 24.3.1 and 25.8.1. It failed with 26.1.1, 26.5.2, 26.11.2 and the installed 26.12.1. The 25.8.1 module bcc242da… produced one sample, a white center and 24 blue neighbours. It reports the same DLL version 9.2.10.279 and Vulkan 1.3.260 as the failures, so version strings alone cannot select a working driver. Verified loaded DLL path and hash. Only isolated processes changed. No system install.

Windows f5e1df0 with 21-loopback1, isolated 25.8.1 Vulkan library, g10 57ff2d7 and renderer 52fe127. The first guest passed the original point (one precise sample, white center, 24 untouched blue neighbours), queries and texel views. Stock g10 read red/red. With the tested Layer patch (SHA-256 5f84ebf…, from 950d515), it read red/green. No injected clear, extra image transfer or disabled gate. A second guest with only the manifest selection loaded two host driver DLLs and was rejected. The final guest used the process-local loader selection with the switchable layer disabled. QEMU loaded only bcc242da… and renderer c6d303dc…. The point, 15/16/17/31/32/33/513/1, texel and red/green checks all passed in separate processes. The selected guest libraries matched the candidate in vkcube and glxgears. Both presented and streamed 2400x1504 HEVC over Wayland DMA-BUF with VA-API, QEMU video-engine activity and no reported CPU path. Three decoded samples changed in each stream. No performance score because of other GPU activity. Shutdown and temporary mount cleanup verified. The guest checks and older driver are not production defaults. M4 has existing texel/query/Layer evidence at 6af00c9 but matching VA-API and presentation evidence remains to be confirmed. No Eden gameplay claim or image publication. Reuse private gamer-task4-windows-working-icd-2026-12-19.

On hold at the user’s request until the user grants Mac access. The Windows desktop is released to the Eden tests. The two Windows controls and driver comparison are preserved. No active VM. Resume only the missing Mac evidence.

December 19: The user granted Mac access. Resumed the remaining G2 checks on the M4 only. The shared runner now uses main 2263524. The previous M4 results verify 15/16/17/31/32/33/513/1, texel views and layered pixels. Check the original point readback and presentation with VA-API before accepting the candidate.

December 19, 2026: M4 guest at runner 2263524, 21-loopback1, g10 57ff2d7, host package ebfee51 and matching Layer patch SHA-256 5f84ebf. This completes the hardware comparison with the original Windows no-clear test. A fresh M4 process independently checked the same 5 by 5 RGBA8 point contract, not a byte-identical copy of the private Windows script. One precise sample, white center, all 24 blue neighbours unchanged and no error. Separate original query_results.py returned 15, 16, 17, 31, 32, 33, 513 and 1 on reuse. Texel views and layered red then green passed. Both guest and host library mappings matched during vkcube and glxgears. Both presented moving 2400x1504 HEVC with direct Wayland DMA-BUF, one additional VA-API open each and no reported CPU path. No fallback counters were emitted. Center samples changed in both streams at 980, 1010 and 1040. Clean flush, unmount and shutdown. The identity guard reclaimed only the disposable Mac disk. Test listeners and VM stopped. The Mac is released.

All three checks are proved for the test candidate only. The installed Windows Vulkan library still fails the point control. No production driver, Mesa release, performance claim or gameplay change. The Layer patch still requires both gameplay checks. No code changes or evidence-only PR. Keep the production decision separate from the hardware evidence.

December 19: The M4 gameplay check passed on runner 2263524 with g10 57ff2d7, Layer 5f84ebf and host ebfee51. Official mGBA d1ffd5840 accepted controller input, moved and saved. A fresh guest restored only the new 131088-byte save and exported identical bytes. All seven reload frames matched the TASK-2 reference pixel for pixel. Moving left and returning, opening and closing the menu, and turning off the shader restored the post-save picture. Verified candidate libraries, clean journal, exit 0, DMA-BUF and VA-API, and moving decoded 2400x1504 HEVC in both sessions. Interactive samples are not benchmarks. Both disposable disks were reclaimed after clean shutdown. The Mac is released. The Windows gameplay check is still required before promoting Layer. No release change yet.

Correction: PR #79 merged on main at e80cfa3 while the M4 check finished. The independent Windows TASK-2 mGBA save, fresh reload and moving hardware video used exactly g10 57ff2d7, renderer 52fe127, Layer 5f84ebf and the single process-local 25.8.1 implementation. Reuse that evidence for the second gameplay check. Windows remains reserved by the user, so do not run live Windows validation yet.

Pushed 30f6711 and fa8de71 on task-4-windows-draw. The g11 recipe in image/Dockerfile takes the exact 0009 and 0010 patches from 57ff2d7 and Layer 0011 and testing/image/spirv_layer.py from 950d515. Removed only the two WSL D3D12 patches. Individually checked the new patches and applied all eight in order to Mesa 26.3.2 with zero fuzz. Updated the Mesa workflow to avoid overwriting packages. Both package jobs started in run 50454443043. The boot procedure now checks one point in a fresh guest, 24 preserved neighbours and one sample. A local compatibility package is hash checked and selected only for QEMU. Version strings are not used. The matrix runner and tests use 21-draw1. Updated the contract, release instructions, evidence and test matrix. Passed 12 image tests, 15 lifecycle tests, 42 matrix tests and V-NOC checks. Signed and verified the 13 generated scripts with the mock key. Host checks for the new launcher were simulated. Still need the completed g11 packages, local images and live admission on Windows. No Windows use until the user grants it.

At 55d5d79 the Windows guest probe reuses the launch procedure’s display socket discovery because a systemd unit may not inherit DISPLAY. The runner now uses 21-draw2, distinct from 21-draw1. All 13 procedure signatures were verified with the mock key. The 15 lifecycle tests and 42 matrix tests passed again.

December 19 checkpoint: Both arm64 and amd64 g11 packages published successfully from 30f6711 in run 50454443043. The M4 built the arm64 image and disk at 55d5d79. The VM guard stopped before allocating a disk because memory headroom stayed at 34 with elevated pressure. No trial VM or mock remains. Docker held a 12 GB physical footprint. The shared Redis and Docker settings are untouched. After PR 80 merged, pushed 8ce97c2 with the shared provider and the new combined 21-draw3 digest. The provider only changes the later image stage. Package inputs match the published tag. Passed 12 image, 16 lifecycle and 42 matrix tests, the 13 mock signatures and V-NOC checks. The Mac preflight reported two control rows ready, not run. Rebuild the final image with provider links and verify the packaged checks when memory permits. Live Windows admission and final image checks await user access. No PR or merge yet. Private build details are in gamer-task4-g11-private-build-2026-12-19.

December 19: The provider-enabled M4 image at 8ce97c2 passed with the published arm64 g11 package and 21-draw3. All 112 provider links matched the package. EGL, GLX and Venus loaded as gamer. The guest part of the production point check passed over SSH. Independent hardware controls passed with one white point, 24 unchanged blue neighbours, texel views, 15/16/17/31/32/33/513/1 samples and red then green. Both vkcube and glxgears mapped the expected guest and host libraries and delivered moving 2400x1504 HEVC via DMA-BUF and VA-API without a reported CPU path. No performance claim. The user approved one Docker restart. The memory limit was unchanged and the shared Redis connection recovered. The VM stopped cleanly, the guard reclaimed 1616437248 bytes, and the Mac is released. The evidence update in docs/arcade-status.md is pushed at 20d9c54. Private recovery details are in gamer-task4-g11-mac-final-2026-12-19. The user has not released the Windows PC. The amd64 build, live Windows default rejection, isolated driver admission, graphics and gameplay checks remain before the single PR. The Windows Eden OpenGL requirement is unchanged.

The user released the Windows PC for TASK-4. Integrated main 4949e74 through PR 89 and pushed 1b09fd1. The 21-draw4 procedures combine the Windows checks with the Linux endpoint and 21-recovery3. Preserved the new recovery tests and older trial identities. Passed 39 storage, 49 matrix and 14 image tests, V-NOC and all 13 signed mock scripts. The TASK-6 private image has different video patches and is not the packaged g11 image. PR 85 is still a draft. Keep the single PR slot free for its owner.

The amd64 Docker build at 1b09fd1 encountered stale Arch package metadata. A rebuild of the image and kernel module stages was running when the Windows Development connection disappeared. Check the existing build result before starting anything else. No test VM was launched. The live default and compatibility launcher checks, packaged graphics and gameplay still need verification. Private recovery: gamer-task4-windows-build-resume-2026-12-20.

Windows remained up during the build. The packaged amd64 g11 image at 1b09fd1 passed all 111 provider links and loaded EGL, GLX and Venus as gamer. The first signed check ran before Xwayland and failed EGL even with the verified driver. The guest still showed temporary virgl when the streaming service became active. Fixed at 87ee890 by waiting for the Xwayland socket before loading EGL. There is no draw retry or clear. Added timeout and delayed socket coverage. Signed all 13 scripts. Passed 40 storage and 49 matrix tests, the unchanged 14 image tests and V-NOC. Live 21-draw5 rejected the installed driver specifically for the missing first point or sample. It left no descriptor, QEMU process or snapshot. A separate configured launch on the same guest disk passed and published readiness. Verified a single process-local 25.8.1 implementation and renderer 52fe127, without staging replacement Mesa. Fresh independent point, texel, query and layered controls all passed.

The final Windows image at 1b09fd1 with signed 87ee890 procedures passed the hardware and application checks. Both control streams passed. glxgears reported exit 1 at teardown. The journal had no crash or GPU reset. Six unshaded mGBA guest pictures matched the earlier Windows reference exactly, including movement, menu and return. The save was unchanged. All three 2400x1504 HEVC streams decoded with motion over DMA-BUF and VA-API and used the packaged libraries. No timing score. Flush, unmount and shutdown succeeded. No active trial processes or staged application. The private guard retained two disks totaling 2.72 GiB. The failed boot lacked a package store, and the successful guest added the shared package budget record. The PC is released. See gamer-task4-windows-final-2026-12-20. Pushed 47f47b9 including main 7e468f8 (PR 90), which only changes shader behavior outside these unshaded checks. No changes to TASK-4 inputs. All three criteria verified. Waiting for the user to coordinate the review slot while PR 85 remains open as a draft.

The user authorized PR #91 alongside draft #85 and requested the merge. GitHub merged #91 into main at eab8191 on December 20, 2026. Verified the merge on origin/main and confirmed that the tested task branch tip is included. All three acceptance criteria are met.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @task-4-windows-draw
created: 2026-12-19T03:32:26Z

---

Can the Legion Go or another Windows GPU be reserved for a full-featured no-clear comparison before changing the platform?

---

author: @task-4-windows-draw
created: 2026-12-19T04:24:06Z

---

Can I use the Mac for the remaining matched VA-API and presentation check? I will inspect the retained evidence first. The shared Mesa series requires gameplay on both hosts before promoting the Layer patch.

---

author: @task-4-windows-draw
created: 2026-12-19T07:26:44Z

---

May I restart Docker Desktop once on the Mac after checking for active workloads? This will briefly interrupt the shared test Redis. I will leave the 12 GB memory limit unchanged.

---

author: @task-4-windows-draw
created: 2026-12-19T07:39:47Z

---

Please let me know when the Windows PC is available for the final TASK-4 checks.

---

author: @task-4-windows-draw
created: 2026-12-20T09:42:44Z

---

Please re-enable Windows Development for this chat so I can check the running build and finish the hardware tests.

---

author: @task-4-windows-draw
created: 2026-12-20T10:16:24Z

---

May I open the TASK-4 review PR while PR 85 is still a draft?

---
<!-- COMMENTS:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
PR #91 delivers shared g11 Zink fixes and a Windows first-draw check that waits for Xwayland. The failing default driver was rejected. The verified, explicitly configured implementation worked for QEMU alone. The M4 and Windows hardware checks passed without a warm-up clear, including all query counts, reuse, texel views, layered pixels and moving hardware video. Windows mGBA matched all six unshaded reference views. All 103 local tests and 13 mock signatures passed. The tests do not establish throughput or Eden OpenGL compatibility.
<!-- SECTION:FINAL_SUMMARY:END -->
