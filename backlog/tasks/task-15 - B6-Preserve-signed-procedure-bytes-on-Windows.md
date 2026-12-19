---
id: TASK-15
title: 'B6: Preserve signed procedure bytes on Windows'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:15Z'
updated_date: '2026-12-19T01:12:16Z'
labels:
  - platform
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L73
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 15000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Text conversion can alter a procedure after signing and invalidate the payload.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify the actual signed Windows payload and interpreter use identical bytes across generation, transport and execution.
- [ ] #2 Reject a changed digest.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. Explicit UTF-8 matched all 13 procedures. The storage3 digest and both preflights passed.
<!-- SECTION:NOTES:END -->
