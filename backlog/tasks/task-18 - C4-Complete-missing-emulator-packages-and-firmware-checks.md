---
id: TASK-18
title: 'C4: Complete missing emulator packages and firmware checks'
status: In Progress
assignee:
  - '@task-18-packages'
created_date: '2026-12-19T01:12:17Z'
updated_date: '2026-12-23T08:01:05Z'
labels:
  - compatibility
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L84
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
ordinal: 18000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Missing libraries, firmware and incorrect architecture pins can mask real rendering failures. Separate native Rice corruption from guest-specific failures.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify architecture-correct packages and authorized firmware.
- [ ] #2 Compare the corrupted scene from a clean start.
- [ ] #3 Require actual play for E03, E07, E09, E14 and E16, not a substituted emulator.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Work in testing/matrix on the shared guest launch path, not in host launchers or the image. Select exact packages by guest architecture and hash. Preserve the existing Mupen64Plus and DeSmuME pins and coordinate with TASK-21 by leaving shader work alone. Verify the named RPCS3 and Vita3K releases for both architectures. Use the emulators’ own installers for authorized firmware in isolated profiles. Verify installed files including Vita fonts before launch. Pass the selected game in the layout each emulator expects. Keep missing Citra and ARM inputs blocked without substitutions. Exercise bad packages, incomplete firmware, nested game paths and launch commands with isolated fixtures. Ask before hardware trials, real firmware use or opening a PR. Reuse prior native Rice evidence, but keep the clean-start comparison and five gameplay gates open until observed.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. [#47](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#shared-application-libraries-2026-12-17) supplied GLU and minizip. Windows Mupen64Plus reached a battle. Rice menu corruption also appeared natively. Citra, PS3 firmware, Vita fonts and ARM fixtures remain incomplete.

Claimed from origin/main at 7d07b9f. RPCS3 and Vita3K were permanently blocked by the missing launch recipe. Vita3K also lost its nested title path. Upstream release metadata supplies both RPCS3 33afa21f and Vita3K 7546104e Linux AppImage digests for x86-64 and ARM64. No hardware or private files accessed.
<!-- SECTION:NOTES:END -->
