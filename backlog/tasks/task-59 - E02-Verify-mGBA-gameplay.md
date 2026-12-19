---
id: TASK-59
title: 'E02: Verify mGBA gameplay'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:53Z'
labels:
  - workload
dependencies:
  - TASK-2
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L126
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
ordinal: 59000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Play a GBA scene. Use the SHA-256 pinned official 0.10.5 ARM64 AppImage. A successful buffer swap does not prove a visible game.

Apply R4 and the applicable API and performance checks to this workload. Share matching evidence with related tasks. Unrecorded cases are not run.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Play the GBA scene on the official build on each architecture.
<!-- AC:END -->
