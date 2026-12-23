---
id: TASK-43
title: 'A5: Deliver reproducible upgrades with rollback'
status: In Progress
assignee:
  - '@task-43-upgrades'
created_date: '2026-12-19T01:12:38Z'
updated_date: '2026-12-23T06:23:31Z'
labels:
  - session
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L160
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 43000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Fetching a hashed artifact does not prove update discovery or recovery after a corrupt download.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Publish reproducible runtimes and images, verify upgrade discovery and clean fetch, reject corrupt files and exercise rollback.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Keep the backend-signed manifest as the release selector. Confirm the image and runtime identities from published asset metadata. Validate cached payloads instead of trusting a marker. Prepare repairs and upgrades outside the working installation and publish only verified content. Retain the last successful pair, protect running and recovering guests, and roll back only to a signed selection. Keep Linux administrator pins and local overrides unchanged. Cover corruption, cancelled downloads, repeated clean boots and rollback using the built procedures and isolated fixtures. Ask before release publication or any desktop tests.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. `boot.py` can fetch and hash manifest artifacts.
<!-- SECTION:NOTES:END -->
