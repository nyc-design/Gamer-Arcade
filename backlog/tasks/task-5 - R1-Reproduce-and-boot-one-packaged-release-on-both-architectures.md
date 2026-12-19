---
id: TASK-5
title: 'R1: Reproduce and boot one packaged release on both architectures'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:07Z'
labels:
  - release
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L48
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 5000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Private trial disks can mix components from different revisions and are not a release. Preserve g9 and g10. Reassess WSL-only Mesa 0002 and 0003 at the next justified release and use a fresh build number.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Build both from the same reviewed source and pinned patches.
- [ ] #2 Boot the packaged runtimes and verify active hashes, graphics, audio, input, session WebDAV, hardware stream and clean shutdown on each host.
- [ ] #3 No machine, game or vendor-specific workaround.
<!-- AC:END -->
