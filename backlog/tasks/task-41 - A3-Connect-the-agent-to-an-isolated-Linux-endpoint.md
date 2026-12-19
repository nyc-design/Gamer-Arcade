---
id: TASK-41
title: 'A3: Connect the agent to an isolated Linux endpoint'
status: In Progress
assignee:
  - '@task-41-linux-endpoint'
created_date: '2026-12-19T01:12:36Z'
updated_date: '2026-12-19T11:57:52Z'
labels:
  - session
  - blocked-at-import
dependencies:
  - TASK-12
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L158
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/67d6c9e/.vnoc/nodes/ST/4V6HNDZRVQRD9YJQNQGDHQRFST/isolated-linux-endpoint-logic-review.md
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
- [ ] #1 Meet B3 with a real local endpoint rather than a host desktop.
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
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @task-41-linux-endpoint
created: 2026-12-19T10:02:51Z

---

May I use systemd-nspawn from systemd-container with an administrator-installed service on Linux for the linked lifecycle? The unprivileged agent would have permission to start and stop only its own fixed service.

---
<!-- COMMENTS:END -->
