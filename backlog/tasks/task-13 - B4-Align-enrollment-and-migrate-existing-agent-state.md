---
id: TASK-13
title: 'B4: Align enrollment and migrate existing agent state'
status: In Review
assignee:
  - '@task-13-enrollment'
created_date: '2026-12-19T01:12:13Z'
updated_date: '2026-12-23T06:19:00Z'
labels:
  - platform
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L71
  - https://github.com/nyc-design/Gamer-Arcade/pull/102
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
- [x] #2 Exercise new enrollment and migration with existing credentials, including restart and rejection of invalid requests.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Align the shared agent, CLI, tray, mock and contract to the Gamer Arcade API request and response. Reuse compatible spelling changes from #21. Preserve credentials on upgrade, reject invalid input before using a code and cover restarts. Keep frozen test clients working without sending a code twice. Verify with isolated Linux tests and a local mock. The production handler in Gamer PR 29 is still a 501 stub at 7f23f1d; deployment verification remains open. No desktop access.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Open. Frozen agent and mock use `enrol`. The integration contract proposed `enroll` and a state file migration.

The task-13-enrollment branch is pushed at 5e2bf17. The implementation at 68e7ff4 aligns the CLI, tray and API, including arm64 rather than Rust’s aarch64. The agent moves a validated legacy credential without replacing a newer file. The mock validates requests before consuming codes and keeps the frozen clients compatible. See docs/arcade-status.md for the evidence. Modified files: .github/workflows/agent.yml, AGENTS.md, agent/README.md, agent/src/{agent,backend,environment,journal,main,state,tray}.rs, agent/tests/agent.rs, contract/README.md, docs/{arcade-status,networking,research/deferred-tasks}.md, hosts/README.md, testing/mock_backend/server.py, testing/session/run.py and testing/storage/{recover,test_host_storage,verify_vm}.py.

Criterion 2 passed on Linux arm64. The built agent enrolled with the mock, migrated a credential and reconnected to Redis after restart. Rejected malformed, unknown and replayed requests did not replace credentials. Formatting, both Clippy runs, 33 default agent tests, 26 tray library tests, 57 storage tests, 52 matrix tests, V-NOC and diff checks passed. The real-systemd test remained ignored. No desktop or cloud tests ran. The temporary mock and GTK container stopped. Criterion 1 remains open: Gamer PR 29 at 7f23f1d still returns 501. Verify against the deployed handler when available. Await user approval before opening or merging a PR. TASK-53/56 touch separate lines in three shared agent files. Recheck before merging.

On December 23, the user approved opening and merging the TASK-13 PR and closing the task after merge. Criterion 1 is waived for closure, not passed. The single PR slot is occupied by #101. Once #101 merges, integrate origin/main and keep the updated explanation of per-VM approval in docs/networking.md. Recheck the combined agent and storage changes, open the PR, verify checks and reviews, merge and confirm on origin/main before marking Done.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
PR #102 aligns agent enrollment and preserves existing credentials. Local Linux arm64 validation at 68e7ff4 passed, including migration and restart. At a335352 the documentation defers docs/networking.md to #101. The user authorized separate review and merge and waived the deployment check for closure. Gamer PR 29 at 7f23f1d returned 501, so deployed interoperability was not verified.
<!-- SECTION:FINAL_SUMMARY:END -->
