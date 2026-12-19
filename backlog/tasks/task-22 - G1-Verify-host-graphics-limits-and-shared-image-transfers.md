---
id: TASK-22
title: 'G1: Verify host graphics limits and shared image transfers'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:20Z'
labels:
  - graphics
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L88
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 22000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A supported heap transfer does not establish dedicated texture export. Do not advertise unsupported rendering features.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Determine which limits originate on the host, including wide lines, non-solid fill and the rejected format.
- [ ] #2 Verify correct external-image usage, cross-context transfers and game pictures without misreporting support.
<!-- AC:END -->
