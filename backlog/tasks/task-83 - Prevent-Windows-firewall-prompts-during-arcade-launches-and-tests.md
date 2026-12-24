---
id: TASK-83
title: Prevent Windows firewall prompts during arcade launches and tests
status: To Do
assignee: []
created_date: '2026-12-24T08:00:53Z'
labels:
  - windows
dependencies: []
documentation:
  - docs/networking.md
priority: high
ordinal: 83000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Windows registered separate firewall entries for copies of QEMU. A legacy test path still used a network address despite the newer local test setting. Production also forwards the stream on a host adapter by default. Users must not have to approve Windows firewall dialogs to play or run tests.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 First launch, repeat launch and a changed runtime path do not show firewall prompts or add automatic QEMU exceptions on a clean Windows test environment.
- [ ] #2 Local tests, including private and legacy entry points, use only loopback for host forwards or stop before launching the VM.
- [ ] #3 The production launcher preserves same-host and guest tailnet access and handles direct LAN access explicitly without disabling notifications, requiring elevation at launch or adding broad rules.
- [ ] #4 Regression checks cover concurrent sessions and verify the selected address and port without relying on a previously allowed executable.
<!-- AC:END -->
