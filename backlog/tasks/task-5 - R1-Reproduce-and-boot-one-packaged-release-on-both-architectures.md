---
id: TASK-5
title: 'R1: Reproduce and boot one packaged release on both architectures'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:07Z'
updated_date: '2026-12-19T01:12:07Z'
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: **Open.** One image definition builds for arm64 and amd64. Private candidate disks are not a reproducible release.

The [upstream ownership review](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#upstream-reuse-and-patch-ownership-2026-12-18) replaces a Mac patch with OmacVM's fix and regression. The Windows source package keeps its verified inputs.

[Windows ELF32 hardware OpenGL and Vulkan output passed](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#matched-windows-vulkan-output). The image includes the matched drivers from #48.

[#54](https://github.com/nyc-design/Gamer-Arcade/pull/54) integrated the Windows renderer source, Linux headless checks and shared graphics probes at `ec53aeb`. All seven original branches are preserved.
<!-- SECTION:NOTES:END -->
