---
id: TASK-80
title: 'P02: Verify SteamCMD controls'
status: To Do
assignee: []
created_date: '2026-12-19T01:13:14Z'
updated_date: '2026-12-19T01:13:14Z'
labels:
  - control
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L147
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
ordinal: 80000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Use `fast --only steamcmd` for isolated startup and exit without credentials. This control needs network access.

This is a diagnostic control, not a game score.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify an isolated clean startup and exit on the release candidate without credentials.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. SteamCMD startup worked in an amd64 trial.
<!-- SECTION:NOTES:END -->
