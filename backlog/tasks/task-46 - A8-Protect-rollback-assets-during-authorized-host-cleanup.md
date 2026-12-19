---
id: TASK-46
title: 'A8: Protect rollback assets during authorized host cleanup'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:40Z'
updated_date: '2026-12-19T01:12:41Z'
labels:
  - session
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L163
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 46000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Trial disks and build processes can occupy resources after shutdown. Approval for forced WSL shutdown was used. Do not repeat it or delete retained disks.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Preserve rollback assets.
- [ ] #2 Only tidy confirmed obsolete artifacts with permission.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
December 18 handoff: Read gamer-windows-build-recovery-and-firewall and gamer-mac-safe-reclamation-2026-12-18. Preserve private trials. Never suppress firewall notifications or add broad rules.

Imported from c658f10: Partial. Windows Docker builds completed, but [WSL retained memory after export](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#local-stream-forwarding-and-eden-opengl-2026-12-18). [M4 test disks](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#private-trial-storage-2026-12-18) accounted for 65.71 GiB of reclaimed space.

[Private trial cleanup](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#private-trial-storage-2026-12-18) reclaimed 65.71 GiB across 38 test identities. The installed agent was unaffected.
<!-- SECTION:NOTES:END -->
