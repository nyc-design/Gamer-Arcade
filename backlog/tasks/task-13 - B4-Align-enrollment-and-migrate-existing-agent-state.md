---
id: TASK-13
title: 'B4: Align enrollment and migrate existing agent state'
status: In Progress
assignee:
  - '@task-13-enrollment'
created_date: '2026-12-19T01:12:13Z'
updated_date: '2026-12-23T05:06:04Z'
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Open. Frozen agent and mock use `enrol`. The integration contract proposed `enroll` and a state file migration.
<!-- SECTION:NOTES:END -->
