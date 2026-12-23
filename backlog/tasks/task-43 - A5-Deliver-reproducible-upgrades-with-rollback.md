---
id: TASK-43
title: 'A5: Deliver reproducible upgrades with rollback'
status: In Progress
assignee:
  - '@task-43-upgrades'
created_date: '2026-12-19T01:12:38Z'
updated_date: '2026-12-23T06:56:51Z'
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

On task-43-upgrades, commit 4fd41fb tightened scripts/make-manifest.py and testing/matrix/test_run.py. The generator now refuses interrupted checksum fetches, invalid digests, missing files and part gaps. With the published Windows runtime fec7df5, images 21 and 38 reproduced the original four-target manifest bytes exactly. The image 21 VM entries also matched the storage2 pins. All 53 matrix tests passed. Revision 8108158 adds the upgrade outline in procedures/boot.py and its V-NOC logic review. All 56 existing storage tests passed and V-NOC and git diff checks passed. No new boot logic is active yet. Await review of the signed rollback policy. Integrate #101 after merge before changing shared cache behavior. Still needed: cache verification and staged recovery, active-session protection, rollback tests, a fresh procedure candidate and digest, release publication authorization and host checks. No desktop was used.

Revision 7ee0ac6 integrates origin/main at 6a53f6e, including the session registry and shared artifact root from #101. The generated procedures built successfully. All 63 storage and 53 matrix tests passed after integration. These are not rollback or publication passes. The logic review is in .vnoc/nodes/DA/04SWDVB4A3YWG4QVAM6NXYDJDA/verified-upgrade-and-rollback-logic-review.md. No desktop access is required for the next implementation step.

The user approved the full upgrade flow and signed rollback policy on December 23, 2026. A failed upgrade must not start an earlier version automatically.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @task-43-upgrades
created: 2026-12-23T06:52:20Z

---

On upgrade failure, should boot retain the previous installation but start it only when a new signed command selects it? I recommend this rather than silently substituting another release.

---
<!-- COMMENTS:END -->
