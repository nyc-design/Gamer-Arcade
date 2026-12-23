---
id: TASK-13
title: 'B4: Align enrollment and migrate existing agent state'
status: In Progress
assignee:
  - '@task-13-enrollment'
created_date: '2026-12-19T01:12:13Z'
updated_date: '2026-12-23T05:11:19Z'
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

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Align the shared agent, CLI, tray, mock and contract to the Gamer Arcade API request and response. Reuse compatible spelling changes from #21. Preserve credentials on upgrade, reject invalid input before using a code and cover restarts. Keep frozen test clients working without sending a code twice. Verify with isolated Linux tests and a local mock. The production handler in Gamer PR 29 is still a 501 stub at 7f23f1d; deployment verification remains open. No desktop access.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Open. Frozen agent and mock use `enrol`. The integration contract proposed `enroll` and a state file migration.
<!-- SECTION:NOTES:END -->
