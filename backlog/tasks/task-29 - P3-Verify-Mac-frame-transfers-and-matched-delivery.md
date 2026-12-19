---
id: TASK-29
title: 'P3: Verify Mac frame transfers and matched delivery'
status: In Progress
assignee:
  - '@task-29-mac-frame-transfer'
created_date: '2026-12-19T01:12:26Z'
updated_date: '2026-12-19T15:14:59Z'
labels:
  - performance
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L103
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 29000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A CPU-visible heap may be used for upload. Separate copy evidence from timing on the shared Mac.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Verify actual copy path and frequency, GPU-only frame transfer and synchronized display state.
- [ ] #2 Pass R2 and R3 during real play on an explicitly idle Mac.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Inspect the packaged Mac capture, Metal and VideoToolbox path and existing evidence. Verify the selected frame source and display timing on the idle M4 during real play. 2. Identify any CPU frame transfer or avoidable synchronization and fix confirmed shared bottlenecks without changing Punktfunk or adding fallback. 3. Check hardware transfer and compare matched native, guest and distinct received frames under the same conditions. Preserve private evidence and report any unmeasured criteria.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Open. Mac showed a roughly 1.4 ms fence wait on a light workload. The Metal heap reader can upload CPU-visible data.

At 4d33805, two private instrumented copies of the retained M4 package ran the same mGBA Ruby restoration and seven controller checkpoints with the 2263524 harness and g10 Layer setup. All seven game pictures matched the stored reference in each run. The second run showed PF-0 focused at 2400x1504 60 Hz, VRR off, in all seven samples. The guest reported Wayland DMA-BUF and a VA-API open without a CPU fallback warning, but the Mac renderer reached 3,180 and 3,240 full-size CPU texture uploads at the last paired encode checkpoints. The three capture resources were dedicated Vulkan image exports, not the window buffers handled by the existing IOSurface switch. Both trial disks passed guarded cleanup and the Mac was released. No production improvement or matched timing is claimed.

The user approved direct GPU sharing. The instrumented IOSurface prototype (renderer 3c7430ce) reached 3,120 encodes without triggering the previous CPU upload counter. All seven mGBA gameplay captures and the restored save matched the control. The display stayed focused at 2400x1504 60 Hz with VRR off. This is functional evidence, not end-to-end zero copy or timing. The Mac renderer still has GPU passes for row layout and encoder delivery. Branch task-29-mac-frame-transfer at 07587d6 adds hosts/macos/patches/virgl-venus-iosurface-images.patch, wires omacvm-build.patch, extends venus-image-content.inc and records test modes in AGENTS.md. On M4, code bde62b4 passed the build prerequisite check. An incremental renderer build passed zink-linear, zink-query, zink-extended-modifier and devreq-zink under both Metal heap and IOSurface sharing. All 16 producer and consumer reads matched 3,904 pixels each. The Mac is released. Both criteria remain open pending the remaining GPU transfer work, a fresh package with loaded-library checks, hardware gameplay and matched native R2/R3 testing on a confirmed idle Mac.

The branch is pushed through ede5fca. Code 4735abb adds hosts/macos/patches/virgl-iosurface-sampling.patch, updates omacvm-build.patch and venus-image-content.inc and records results in docs/arcade-status.md and docs/research/patches/omacvm-runtime/README.md. On the M4 the incremental renderer sampled the actual image rows directly during mGBA play. The capture showed no row repack, CPU encoder copy or guest map error. Seven captures and the save matched, and all eight heap/IOSurface pixel cases passed. A separate private encoder prototype rendered both NV12 planes directly into VideoToolbox input. At 2400x1504 and 1920x1080 it reached 3,181 direct submissions per run, with no observed premature reuse and 84 and 72 distinct sampled crops. An early prototype crashed at pool creation. The corrected pool passed a held-buffer rejection and same-surface reuse check. The failed trial disk is preserved. The prototype is not in the branch. The Mac is released. Both criteria remain open for safe encoder ownership, crop correctness, package tests, and explicitly idle matched delivery.

The user approved rejecting writes to encoder-owned storage. Commit 638497d adds virgl-encoder-iosurface-planes.patch to the Mac overlay. In the pinned tests, sending a padded picture to a smaller session scaled the image (23.5 dB). Encoding the full surface and changing only the sequence header restored the correct crop. The three upstream encoder modes and the eight cross-context pixel checks passed. A full pair of inline plane uploads can discard all old content into separate storage. A partial write cannot reuse busy storage. Package validation, ownership controls and the explicitly idle comparison are outstanding.

The clean M4 package at 19c3003 passed the full pinned build, both B2 modes and all six ownership and crop controls at ba6da7b. The window diagnostic again identifies a successful window allocation without mislabelling an image. The renderer logged 3,167 direct NV12 submissions at 2400×1504 and 3,210 at 1920×1080. The streaming context sampled the Vulkan IOSurface directly without a row repack. The two shader conversions render into encoder storage, without a CPU upload or a second plane blit. Each session verified both loaded libraries, moving HEVC, all seven inputs, the restored save and focused PF-0 at 60 Hz with VRR off. The package and harness results are in docs/arcade-status.md at 0815c8b. The 49 matrix tests passed. No matched performance claim or PR yet. The Mac is released. The next step requires explicit idle confirmation for real-play R2 and R3.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @task-29-mac-frame-transfer
created: 2026-12-19T12:51:23Z

---

May I extend the Mac host renderer’s existing IOSurface support to compatible dedicated linear Vulkan image exports and their cross-context imports? I will test a private build before packaging. A required GPU transfer that cannot be established must fail explicitly rather than upload pixels on the CPU. No image or Punktfunk source changes are planned.

---

author: @task-29-mac-frame-transfer
created: 2026-12-19T13:54:38Z

---

The current encoder takes a snapshot, so a guest can immediately overwrite its textures. Direct submission removes that isolation. May I make the Arcade encoder reject a write to storage still owned by VideoToolbox rather than copy or block? I will keep the existing upstream video tests and check early reuse and destruction explicitly.

---

author: @task-29-mac-frame-transfer
created: 2026-12-19T15:04:26Z

---

Can you confirm a fresh idle window on the M4 before the matched native and guest R2/R3 runs? The native ARM64 mGBA build has the guest revision. The shared-use functional streams are not timing samples.

---
<!-- COMMENTS:END -->
