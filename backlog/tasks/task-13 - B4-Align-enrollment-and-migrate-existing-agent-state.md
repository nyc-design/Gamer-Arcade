---
id: TASK-13
title: 'B4: Align enrollment and migrate existing agent state'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:13Z'
labels:
  - platform
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L71
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 13000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The backend and the frozen client use different enrollment spellings. Existing credentials must survive the transition.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Confirm the deployed backend and agent agree.
- [ ] #2 Exercise new enrollment and migration with existing credentials, including restart and rejection of invalid requests.
<!-- AC:END -->
