---
id: TASK-41
title: 'A3: Connect the agent to an isolated Linux endpoint'
status: Done
assignee:
  - '@task-41-linux-endpoint'
created_date: '2026-12-19T01:12:36Z'
updated_date: '2026-12-19T12:14:02Z'
labels:
  - session
  - blocked-at-import
dependencies:
  - TASK-12
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L158
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/67d6c9e/.vnoc/nodes/ST/4V6HNDZRVQRD9YJQNQGDHQRFST/isolated-linux-endpoint-logic-review.md
  - https://github.com/nyc-design/Gamer-Arcade/pull/83
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
modified_files:
  - .vnoc/.gitignore
  - >-
    .vnoc/nodes/ST/4V6HNDZRVQRD9YJQNQGDHQRFST/isolated-linux-endpoint-logic-review.md
  - .vnoc/nodes/ST/4V6HNDZRVQRD9YJQNQGDHQRFST/node.toml
  - .vnoc/vnoc.toml
  - AGENTS.md
  - agent/README.md
  - agent/src/environment.rs
  - agent/src/state.rs
  - agent/tests/agent.rs
  - contract/README.md
  - docs/arcade-status.md
  - docs/release-manifest.md
  - docs/runtime-architecture.md
  - docs/test-matrix.md
  - hosts/linux/cage-session.sh
  - hosts/linux/endpoint.py
  - hosts/linux/gamer-linux@.service
  - procedures/boot.py
  - procedures/build.py
  - procedures/linux_endpoint.py
  - procedures/shutdown.py
  - testing/matrix/linux-cage.sh
  - testing/matrix/linux-client.sh
  - testing/matrix/linux-endpoint.sh
  - testing/matrix/linux-game.py
  - testing/matrix/linux_spot.py
  - testing/matrix/run.py
  - testing/matrix/test_run.py
  - testing/storage/test_linux_endpoint.py
ordinal: 41000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Reusing an existing desktop does not establish session isolation.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Meet B3 with a real local endpoint rather than a host desktop.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Trace Linux boot, command launch, journal, cancellation, reconnect and shutdown against the shared image. Identify the smallest maintained way to reach the isolated user services without another agent or a host desktop.
2. Keep the host agent generic. Bind the endpoint to the lifetime of one isolated environment. Verify that a missing, expired or replaced endpoint cannot run a command on the host. Keep VM transport behavior unchanged.
3. Verify signed command execution, logs, exit status, cancellation, reconnect and teardown in local tests. Reuse TASK-12 GPU evidence where inputs match. Only run a new paid test with separate authorization.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Blocked. Linux checks an existing session.

At origin/main 5383de1 the Linux boot path checks the host user service and records the host boot ID. LocalExec runs commands directly on the host. Shutdown removes the descriptor without stopping a session. The TASK-12 namespace is a desktop trial, not yet a persistent systemd endpoint. No paid host is reserved.

The user authorized using the existing campaign balance for TASK-41. No GPU resources were provisioned. The TASK-12 foreground desktop lacks the systemd manager and journal needed by the agent. Branch task-41-linux-endpoint at 67d6c9e contains the proposed lifecycle and uncalled stubs only. The linked review targets the shared image, a restricted host service and the existing pinned SSH runner. V-NOC, Python syntax, procedure build and all eight storage lifecycle tests passed. No endpoint or hardware validation yet.

The user approved the administrator-installed systemd-container service with start and stop restricted to the registered account. At f586d78 the amd64 agent ran signed commands on two fresh isolated boots of the unchanged image 27. The test verified exit status, journal markers, cancellation, reconnect to a running unit and loss of a removed unit. Both boots streamed HEVC with input and audio. The second restored score 6 and advanced to 7. Both shut down cleanly. The earlier OpenGL and Vulkan readbacks used image 21, so 037afb8 now requires both inside each new endpoint. The review slot is occupied by PR #82.

At 037afb8, both fresh amd64 image 27 endpoints passed OpenGL and Vulkan T4 readbacks and real agent commands. The reference client ran through the same pinned SSH endpoint in a separate user unit. NVENC direct capture and NVDEC playback showed movement in 271 and 279 decoded frames, keyboard input and non-silent audio. Score 6 restored to 7. Both shutdowns released the endpoint, management link and disk. The evidence log is at 82a6490. Local Rust, tray, matrix, storage, image, shell, service and V-NOC checks passed. PR #82 merged and PR #83 is now open for user review.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @task-41-linux-endpoint
created: 2026-12-19T10:02:51Z

---

May I use systemd-nspawn from systemd-container with an administrator-installed service on Linux for the linked lifecycle? The unprivileged agent would have permission to start and stop only its own fixed service.

---
<!-- COMMENTS:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
PR #83 merged into main at 4d33805 on December 19, 2026. Verified that origin/main contains both the merge and the reviewed head 82a6490. All four CI builds passed. The Linux agent now runs commands in an isolated systemd user manager rather than the host desktop. The administrator grants start and stop only for a fixed service. Two amd64 boots at 037afb8 passed signed commands, cancellation, recovery, OpenGL and Vulkan readbacks, hardware streaming, keyboard input, audio, save restoration and teardown. The shared image and Punktfunk source are unchanged. ARM64 hardware is deferred by the user. Other GPUs, remote clients and performance parity were not tested.
<!-- SECTION:FINAL_SUMMARY:END -->
