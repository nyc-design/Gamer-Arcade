---
id: TASK-35
title: 'S3: Verify disk reclamation across hosts and filesystems'
status: In Progress
assignee:
  - '@task-35-storage-accounting'
created_date: '2026-12-19T01:12:31Z'
updated_date: '2026-12-22T09:43:27Z'
labels:
  - storage
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L114
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 35000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A shrinking guest allocation does not guarantee space is returned on each host filesystem.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Check allocated bytes after repeated boots on additional machines and filesystems.
- [ ] #2 Preserve identity, cached packages and pending writes.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. `21-storage2` reclaimed a 16 MiB range on Windows and about 128 MiB per clean shutdown on both hosts.

[Private trial cleanup](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#private-trial-storage-2026-12-18) reclaimed 65.71 GiB across 38 test identities. The installed agent was unaffected.
<!-- SECTION:NOTES:END -->
