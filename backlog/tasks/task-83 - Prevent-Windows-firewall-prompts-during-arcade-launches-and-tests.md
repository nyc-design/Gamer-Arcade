---
id: TASK-83
title: Prevent Windows firewall prompts during arcade launches and tests
status: Done
assignee:
  - '@task-83-windows-network'
created_date: '2026-12-24T08:00:53Z'
updated_date: '2026-12-24T08:30:13Z'
labels:
  - windows
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/tree/task-83-windows-network
  - https://github.com/nyc-design/Gamer-Arcade/pull/107
documentation:
  - docs/networking.md
modified_files:
  - >-
    .vnoc/nodes/DA/04SWDVB4A3YWG4QVAM6NXYDJDA/verified-upgrade-and-rollback-logic-review.md
  - .vnoc/nodes/EZ/1QRK4YAZJB5JVCNSANFVDHMBEZ/windows-vm-graphics-admission.md
  - >-
    .vnoc/nodes/ST/4V6HNDZRVQRD9YJQNQGDHQRFST/isolated-linux-endpoint-logic-review.md
  - .vnoc/nodes/TE/1ZC4FSR7EN25C35V11RPE7N7TE/concurrent-session-logic-review.md
  - >-
    .vnoc/nodes/TE/1ZC4FSR7EN25C35V11RPE7N7TE/windows-stream-access-logic-review.md
  - AGENTS.md
  - contract/README.md
  - docs/arcade-status.md
  - docs/networking.md
  - docs/test-matrix.md
  - procedures/boot.py
  - scripts/research/windows-guest/README.md
  - scripts/research/windows-guest/gamer-launch.ps1
  - scripts/research/windows-guest/host-settings.ps1
  - scripts/research/windows-guest/hzrun.ps1
  - scripts/research/windows-guest/image-boot.ps1
  - scripts/research/windows-guest/image-stream.ps1
  - scripts/research/windows-guest/soak.ps1
  - scripts/research/windows-guest/stoptest.ps1
  - testing/matrix/run.py
  - testing/matrix/test_run.py
  - testing/storage/test_lifecycle.py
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
- [x] #2 Local tests, including private and legacy entry points, use only loopback for host forwards or stop before launching the VM.
- [ ] #3 The production launcher preserves same-host and guest tailnet access and handles direct LAN access explicitly without disabling notifications, requiring elevation at launch or adding broad rules.
- [x] #4 Regression checks cover concurrent sessions and verify the selected address and port without relying on a previously allowed executable.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Use loopback by default on Windows. Preserve guest tailnet access. Verify explicit LAN permission before listening, and reject unsafe legacy launchers. Test address selection, concurrent sessions and rejected requests without launching a guest on the personal PC. Verify new paths and first use only on isolated Windows.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
The user approved direct LAN opt-in on Windows. Branch task-83-windows-network at d0b01fe contains code tested at 5e1eb2a and the Windows test correction at 6322799. The launcher defaults to loopback and returns no LAN address to a nonlocal caller. Explicit LAN requires an active, narrow program, port and subnet permission on a Private network. No firewall or notification settings changed. The shared launchers and identified legacy drivers either use loopback or stop before launch. Private originals were preserved.

Linux passed 76 storage and 53 matrix tests. The Windows-only check and five other focused tests passed on Windows. Both hosts produced the same 21-winlocal1 procedure digest. Actual policy refusal and simulated grants were checked without launching a VM. Verify fresh and changed paths with no exceptions in isolated Windows before resuming VM trials. Confirm live guest tailnet and LAN behavior. Coordinate the separate procedure copy and nullable stream_address with the owner of Gamer PR 29 before deployment. PR 106 holds the shared slot. No additional PR or merge.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The user requested closure after review of the remaining verification limits. PR #107 merged at 4ebb65e on December 24, 2026. The merged procedures, scripts and tests match the tested branch. Windows defaults to loopback. Direct LAN starts require explicit permission and a matching active rule. Local and native checks are recorded in the implementation notes. GitHub reported no CI checks or review threads. Criteria 1 and 3 remain unverified on live systems: clean Windows first use and path changes, live LAN and tailnet access, and integration of the separately maintained backend procedure. Closure does not certify those results.
<!-- SECTION:FINAL_SUMMARY:END -->
