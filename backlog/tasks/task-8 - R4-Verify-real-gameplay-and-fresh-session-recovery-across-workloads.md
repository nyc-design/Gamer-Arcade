---
id: TASK-8
title: 'R4: Verify real gameplay and fresh-session recovery across workloads'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:09Z'
updated_date: '2026-12-19T01:12:09Z'
labels:
  - release
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L51
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 8000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Mock recovery of two games does not establish usable sessions throughout the supported matrix. Reuse workload results rather than running another campaign.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 For every applicable workload and host, show real play, correct pictures on every display, responsive controls and audio, a game save, flush, shutdown and restoration in a fresh authorized session.
- [ ] #2 Check all supported APIs.
- [ ] #3 Report unsupported, blocked, invalid and unmatched cases separately.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: **Open.** Two games have demonstrated fresh-session recovery on both VM hosts with mocks.
<!-- SECTION:NOTES:END -->
