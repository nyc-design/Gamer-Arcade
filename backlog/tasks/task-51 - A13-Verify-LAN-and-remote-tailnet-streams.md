---
id: TASK-51
title: 'A13: Verify LAN and remote tailnet streams'
status: To Do
assignee: []
created_date: '2026-12-19T01:12:46Z'
updated_date: '2026-12-19T01:12:46Z'
labels:
  - session
  - blocked-at-import
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L168
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 51000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A same-host loopback stream cannot establish a remote connection. An authorized endpoint is required.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify same-network and remote streams, direct or relayed connection type, latency and rejoin after restart.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Blocked pending authorized tailnet endpoint.
<!-- SECTION:NOTES:END -->
