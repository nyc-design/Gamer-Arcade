---
id: TASK-12
title: 'B3: Run an isolated accelerated Linux session'
status: Done
assignee:
  - '@task-12-linux-session'
created_date: '2026-12-19T01:12:12Z'
updated_date: '2026-12-19T09:46:52Z'
labels:
  - platform
  - blocked-at-import
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L70
  - https://github.com/nyc-design/Gamer-Arcade/pull/81
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
modified_files:
  - AGENTS.md
  - docs/arcade-status.md
  - docs/runtime-architecture.md
  - docs/test-matrix.md
  - hosts/linux/cage-session.sh
  - testing/matrix/linux-cage.sh
  - testing/matrix/linux-client.sh
  - testing/matrix/linux-game.py
  - testing/matrix/linux-spot.sh
  - testing/matrix/linux_spot.py
  - testing/matrix/test_run.py
ordinal: 12000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Exposing a device node alone left the image without usable GPU access. The headless adapter is not an isolated desktop session. No paid runs are authorized.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Provision the [isolated environment](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#linux-session-boundary-for-review) on authorized Linux hardware.
- [ ] #2 Demonstrate OpenGL and Vulkan readback, native device access, hardware encode, input, audio, saves, streaming and teardown on both architectures.
- [ ] #3 Do not repeat device-only tests or incur charges.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Confirm the private display choice and an authorized Linux GPU host before changing dependencies. Test a private Cage parent for Hyprland against the real image. Require GPU buffer sharing and unmodified Punktfunk without a host desktop.
2. Scope the launcher to hosts/linux and the shared image services. Use a read-only root, private user, mount, PID and network namespaces, private home, runtime, bus and audio, and narrowly delegated resources. Leave the agent connection to TASK-41.
3. Test startup failures, interruption, session separation and teardown. Verify OpenGL and Vulkan pixels, native hardware encoding, streamed movement, controls, audio and fresh save restoration on amd64 and arm64. Do not claim coverage from an offscreen check.

The user approved replacing the permanent per-attempt budget charge with cumulative estimated usage. Keep a full reservation while a VM could be running. Settle verified runs only, include network usage, preserve the audit trail, and stop before any more launches for handoff.

The user resumed the approved Cage trial after the checkpoint. Reuse prior device-only evidence. Test the mapped namespaces first, then the shared image desktop, encoding and session lifecycle on authorized hardware. Keep usage below the cumulative limit and verify cleanup after every attempt.

The user authorized a disposable test of Cage PR 539. Check the exact revision and build it privately. Keep the published root unchanged. Use the authorized GPU coordinator after preview and budget review. Check whether any native ARM64 GPU machine can fit the same project quota and budget before requesting one.

The user deferred ARM64. Focus on native amd64 streaming with no CPU fallback. Keep Punktfunk unmodified. Compare the capture constraints with the working VM path and verify supported GPU-only settings in the isolated session. Verify capture, frame production and clean exit separately.

The user authorized completing and merging the amd64 scope and closing TASK-12 after verification. Keep ARM64 explicitly deferred. Use a separate stock client, verify GPU decoding and real audio, exercise input and reopen saved state in a fresh isolated session. Do not expose the client or server to a public network. Check shutdown on success and failure.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
December 18 handoff: See the proposed isolation boundary in the [original review](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#linux-session-boundary-for-review). Do not reset the shared spending ledger.

Imported from c658f10: Blocked. Ubuntu saw the T4 but the image with device nodes alone did not. [#40](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#native-linux-image-preflight-2026-12-17) added Mesa drivers and a preflight. #42 has software controls only. The follow-up GPU allocation failed for lack of capacity.

[#54](https://github.com/nyc-design/Gamer-Arcade/pull/54) integrated the Windows renderer source, Linux headless checks and shared graphics probes at `ec53aeb`. All seven original branches are preserved.

At 2263524, the image starts Hyprland only on tty1. Aquamarine 11fad71 cannot allocate graphics buffers using the headless backend alone. Its Wayland backend can discover a render node from a private parent. Wolf v2026.12 quickstart uses host networking, the Docker socket and broad device access. Do not grant these to the session. The local arm64 workspace lacks GPU, FUSE, input and tunnel devices. Bubblewrap failed to configure private networking. The no-cost Spot preview ran, but --prepare lacks the amd64 cross-compiler. Both campaign reservations are consumed. No paid request or device-only rerun occurred. No code files changed. Hardware acceptance remains open.

The user approved a disposable Cage trial with a separate capped GPU budget. The shared image stays unchanged. In an unprivileged ARM64 image 27 container, signed Cage 0.3.1 created and removed a private Wayland socket under UID 1000. That was a software lifecycle control, not a graphics result. On an amd64 T4, the same release used by the Windows VM passed both the OpenGL shader and Vulkan clear/readback tests with the NVIDIA adapter. The first desktop setup failed because tar interpreted a package version colon as a remote host. Reproduced and corrected with --force-local, then verified all five package hashes and extractions. The first VM and all associated resources were removed. The opt-in coordinator and tests are in testing/matrix/linux_spot.py, linux-spot.sh, linux-cage.sh and test_run.py.

The second amd64 T4 trial on the e80cfa3 base with the corrected package extraction again passed the OpenGL shader and Vulkan clear/readback controls. Setup stopped at desktop-namespace, before Cage. Both GPU reservations are consumed. Both VMs and disks were deleted. Independent inventories also showed no addresses, snapshots or forwarding rules. Do not launch again under this authorization.

Branch task-12-linux-session at e6a644d preserves the corrected trial. Reproduced a partial kernel UID map write locally and verified both UID and GID maps after changing to /usr/bin/printf. The next local isolation check refused a private /proc mount. The corrected launcher has not run on GPU hardware. The new hosts/linux/cage-session.sh refused both a host display and a missing render device on the unmodified ARM64 image. The payload prepared without provisioning. All 44 matrix and 12 image tests passed. AGENTS.md and docs/test-matrix.md explain the opt-in path. No production image or VM login changed.

TASK-12 stays in progress. The next check needs an authorized Linux GPU machine with private namespaces. Verify native sharing, separate Hyprland output and actual hardware streaming. Input, audio, saves, reload and session teardown remain open on both architectures. No PR yet.

The user approved cumulative cost accounting. Commit be003cc on task-12-linux-session updates the Spot coordinator, startup script, tests and instructions. The full hold stays in place until teardown and transfer evidence are available. Checked both previous runs against operations, network counters and resource inventories. Preserved the original entries and appended settlements privately. All 46 matrix tests passed. The startup exit handler emitted the transfer counter and preserved both success and failure locally. No new VM was launched. Use the updated branch and private campaign memory, not the previous attempt-count rule. The desktop hardware checks remain open. The user requested a compaction checkpoint before continuing.

The user resumed the approved campaign after compaction. Branch task-12-linux-session at 7ef372f includes main at be7a6a4. The T4 ran the isolated UID 1000 process with no effective capabilities or new privileges. The first desktop-only run could not see the render node. Reproduced the root-only /dev/dri directory with an unprivileged local control. Explicit directory permissions restored access without changing device permissions. A separate trial failed at the read-only image mount. Added a readiness wait. The desktop path skips device-only probes entirely. Updated testing/matrix/linux-spot.sh, linux-cage.sh, linux_spot.py, test_run.py and docs/test-matrix.md. All 46 matrix and 12 image tests passed. GPU session acceptance remains open.

At 7ef372f the real amd64 image 27 session passed native GPU buffer sharing and launched Cage. Root-owned shared memory blocked the DMA-BUF format table. At b2d9373 the session got a private writable /dev/shm, and the timeout on compositor failure was eliminated. The isolated UID 1000 session passed native sharing and started Cage with NVIDIA GLES 3.2 on Tesla T4. Hyprland 0.57.2 then aborted because Aquamarine binds xdg_wm_base v6 but stock Cage 0.3.1 advertises v5. The existing unmerged Cage change 539 addresses this mismatch. No CPU fallback or host desktop was used. Updated hosts/linux/cage-session.sh, testing/matrix/linux-cage.sh and testing/matrix/test_run.py. All 46 matrix tests and payload checks passed. All resource inventories are empty. Do not repeat the unchanged hardware trial. Both architectures still need Hyprland, hardware encoding, audio, input, streamed motion, saves, fresh restore and successful teardown. A native ARM64 Linux GPU host is needed. No production image changes and no PR yet.

The user approved the disposable test of Cage PR 539. On b2d9373 with Cage bb90d095 and wlroots 0.20.3 temporarily mounted on amd64 image 27, the isolated Tesla T4 session passed native sharing, accelerated Cage, a separate Hyprland display with a monitor, PipeWire control and the Punktfunk 0.49.0 compositor probe. Stock Cage had aborted at Wayland version negotiation. Direct GPU capture opened PF-0 at 1280 by 720, but the first frame failed with buffer constraints (reason 1) after a config reload. The session hit its timeout. No verified encode, client frames, audio playback, controls, save reload or graceful session teardown yet. All cloud resources were removed. No production change or private binary was committed. The user asked to use a new GCP VM for ARM64. The available native ARM64 GPU machines each require four GPUs, exceeding the project quota. No ARM64 machine was requested. Do not repeat the unchanged trial.

At 851b056 the amd64 desktop trial now passes direct GPU capture, hardware HEVC encoding, packet loopback and clean exit. On image 27 with Cage bb90d095, pinning Hyprland in stock Punktfunk 0.49.0 kept the parent display enabled. The first frame arrived without a display reload. NVENC then failed to load. Verified Ubuntu 580.196.07 links the encoder to libnvcuvid.so.1. Supplying that matching library restored encoding. With the Vulkan workload mapped, 240 of 240 frames encoded at a requested 1280 by 720 and 30 Hz. All 240 encoded units were recovered byte-for-byte with zero mismatches (5,120,921 bytes). The desktop exited zero and all cloud resources were removed. This was an in-process transport test, not decoded gameplay or a throughput measurement. No CPU fallback, Punktfunk changes, or production image changes. The final coordinator verifies the trial binary before spending. Compared final payload with the hardware run. All 47 matrix tests, 12 image tests, nested shell syntax and unpaid payload validation passed. Changed hosts/linux/cage-session.sh, testing/matrix/linux-cage.sh, linux_spot.py, test_run.py, AGENTS.md and docs/test-matrix.md. The user deferred ARM64. Keep the task open for a real client, audio, input, saves, fresh restore and the remaining session boundary checks.

On December 19 the user explicitly deferred ARM64 and authorized the separate capped GPU campaign. Original criteria 2 and 3 remain unchecked as written: we did not verify both architectures or run for free. The accepted scope is amd64 within the authorized budget. At 10aebd1 both fresh desktops passed stock client input, audio, HEVC playback and teardown. The earlier image 21 OpenGL and Vulkan readbacks are separate from the streamed image 27 Vulkan test. A Wayland OpenGL window did not get an EGL display. No CPU fallback or Punktfunk code changes were used. The five cloud inventories were empty after cleanup. All 48 matrix and 12 image tests passed. The final scorer accepted the successful client run and rejected the failed control offline.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @task-12-linux-session
created: 2026-12-19T06:10:10Z

---

May I test Cage as a private Wayland parent inside a disposable copy of the image, without changing the host or the production image? Which Linux GPU host and test window are available?

---

author: @task-12-linux-session
created: 2026-12-19T07:51:58Z

---

May I test the existing unmerged Cage change 539 in the disposable session only, without altering the shared image or creating a fork? Which ARM64 Linux GPU host can I use for the second architecture?

---
<!-- COMMENTS:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The isolated Linux amd64 session uses the shared image and a temporary Cage parent with Hyprland. The stock reference client received hardware video, non-silent audio and keyboard-controlled motion. NVDEC decoded 288 and 333 frames. The second desktop restored score 7 and advanced to 8. Both desktops exited cleanly. ARM64 is deferred by the user. The separate agent connection belongs to TASK-41.

PR 81 merged through GitHub at 5383de1. The merge and feature head 862a808 were both verified on origin/main. The user authorized closing the amd64 scope with ARM64 deferred and bounded paid trials instead of the original no-charge restriction.
<!-- SECTION:FINAL_SUMMARY:END -->
