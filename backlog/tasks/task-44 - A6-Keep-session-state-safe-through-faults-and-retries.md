---
id: TASK-44
title: 'A6: Keep session state safe through faults and retries'
status: In Progress
assignee:
  - '@task-45-session-actions'
created_date: '2026-12-19T01:12:38Z'
updated_date: '2026-12-20T07:41:45Z'
labels:
  - session
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L161
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 44000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Restart and cancellation tests do not exercise every failure across WebDAV and guest boundaries.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify guest restart reports loss, expired commands are refused, WebDAV outage retries safely and concurrent sessions remain separate.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Verify expired signed commands and guest boot changes through the agent. Exercise isolated sessions including an interrupted upload and retry. Protect session boundaries in the shared procedures and reuse existing recovery coverage.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. The session suite covers agent restart and launch cancellation.

At 3404adb, the signed expired action was refused. Two concurrent mounts with separate mock roots wrote the same relative name. Only the healthy mount flushed during the outage. Retry restored the original bytes. The second session could not take a screenshot or change the active game mapping. This does not add multi-VM scheduling.
<!-- SECTION:NOTES:END -->
