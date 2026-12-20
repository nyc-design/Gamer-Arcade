---
id: TASK-44
title: 'A6: Keep session state safe through faults and retries'
status: Done
assignee:
  - '@task-45-session-actions'
created_date: '2026-12-19T01:12:38Z'
updated_date: '2026-12-20T07:59:38Z'
labels:
  - session
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L161
  - https://github.com/nyc-design/Gamer-Arcade/pull/88
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
modified_files:
  - procedures/gamer_lib.py
  - procedures/launch.py
  - procedures/stream.py
  - procedures/unmount.py
  - procedures/action.py
  - procedures/apply.py
  - testing/storage/test_session_storage.py
  - testing/matrix/run.py
  - testing/matrix/test_run.py
  - docs/test-matrix.md
  - docs/arcade-status.md
ordinal: 44000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Restart and cancellation tests do not exercise every failure across WebDAV and guest boundaries.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Verify guest restart reports loss, expired commands are refused, WebDAV outage retries safely and concurrent sessions remain separate.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Verify expired signed commands and guest boot changes through the agent. Exercise isolated sessions including an interrupted upload and retry. Protect session boundaries in the shared procedures and reuse existing recovery coverage.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. The session suite covers agent restart and launch cancellation.

At 3404adb, the signed expired action was refused. Two concurrent mounts with separate mock roots wrote the same relative name. Only the healthy mount flushed during the outage. Retry restored the original bytes. The second session could not take a screenshot or change the active game mapping. This does not add multi-VM scheduling.

Branch task-45-session-actions is pushed at 991b253. After a clean unmount the M4 VM shut down with a signed test command active. The replacement VM boot ID differed, the previous command reported lost without an exit code and the remount read the recovered bytes. These checks used the 21-recovery3 procedures at 3404adb and mock services. All 94 local tests and V-NOC passed. Waiting on the shared PR slot with draft #85.

Merged through PR #88 and verified on origin/main at ee90c9c.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
PR #88 keeps competing sessions off the active guest desktop. Signed M4 checks at 3404adb verified loss after restart, refusal after expiry and distinct concurrent uploads across a WebDAV failure and retry. This does not schedule two games in one VM.
<!-- SECTION:FINAL_SUMMARY:END -->
