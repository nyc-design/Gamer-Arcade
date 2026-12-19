---
id: TASK-4
title: 'G2: Restore the first Windows draw and hardware query results'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:06Z'
labels:
  - graphics
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L89
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
priority: high
ordinal: 4000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A draw can disappear before any query, even outside the VM. Hardware admission fails before Eden. Do not use that result to explain C1 or repeat a failed candidate unchanged.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Pass the original no-clear draw in a fresh process, preserve untouched pixels, pass all query counts through 513 and reuse, and verify VA-API and presentation on both hosts.
- [ ] #2 Never add a warm-up clear to pass.
- [ ] #3 Verify red then green layered output on the hardware path without bypassing texel or query checks.
<!-- AC:END -->
