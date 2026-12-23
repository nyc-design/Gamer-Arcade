---
id: TASK-43
title: 'A5: Deliver reproducible upgrades with rollback'
status: Done
assignee:
  - '@task-43-upgrades'
created_date: '2026-12-19T01:12:38Z'
updated_date: '2026-12-23T07:52:13Z'
labels:
  - session
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L160
  - https://github.com/nyc-design/Gamer-Arcade/pull/104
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

The approved upgrade implementation is pushed to task-43-upgrades at 5fa2e4b, with the evidence log at 06ac723. The generated boot now verifies cached payloads, stages separate installations, checks guest release identity, protects sibling sessions, and records current and previous working versions atomically. Failed upgrades never select a fallback. Rollback requires a new signed selection. Modified procedures/boot.py, testing/storage/test_lifecycle.py, testing/matrix/{run,test_run}.py, AGENTS.md, contract/README.md, docs/{release-manifest,test-matrix,arcade-status}.md and the related V-NOC reviews. Candidate 21-upgrades1 has digest 8ca58e5dd6a75d484821782bd153f285a9bbb32ef05a9aa744245e7c02997517. All 69 storage and 53 matrix tests passed, as did the procedure build, V-NOC and diff checks. On Linux an isolated trial fetched the published amd64 images 21 and 38 plus Windows runtime fec7df5. Explicit rollback to 21 reused the cache with zero payload downloads. QEMU and guest replies were simulated. The temporary downloads were removed.

PR #103 is still open and overlaps the boot and matrix code. After it merges, integrate origin/main, preserve both recovery and upgrade safeguards, assign a new combined procedure digest and candidate, refresh V-NOC links and rerun the affected suites. Ask before opening or merging the TASK-43 PR. Publication of new runtime and image releases and native verification remain outstanding. No hardware access or publication has been authorized. Neither desktop is reserved.

PR #104 integrates #103 at b5cb16b. All 13 procedures match 21-upgrades2 with digest 01af1b4d97415af5aead7788809c4628f24d3b6c5cac3a53f6e9e8c45124c197. All 72 storage and 53 matrix tests passed, as did V-NOC and diff checks. A simulated interrupted boot rejected a different manifest and recovered the original guest with its rollback history. The earlier published-file trial preceded the final cleanup and reconnect guards.

PR #104 merged at 7d07b9f on origin/main. The merged tree matched tested revision b5cb16b. No GitHub CI checks ran for these paths. Closed at the user’s request without counting the deferred publication and native checks as passes.
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @task-43-upgrades
created: 2026-12-23T06:52:20Z

---

On upgrade failure, should boot retain the previous installation but start it only when a new signed command selects it? I recommend this rather than silently substituting another release.

---
<!-- COMMENTS:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The boot procedure verifies cached files, stages updates separately and retains the previous working release. Rollback requires a signed selection. Tests covered corruption, interrupted recovery, active sessions and rollback. The user requested closure after merge. Criterion 1 remains unchecked because new release publication and a native upgrade trial were not performed. Startup hashing cost is unmeasured. Cleanup preserves legacy or unverifiable installations.
<!-- SECTION:FINAL_SUMMARY:END -->
