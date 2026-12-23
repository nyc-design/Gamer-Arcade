---
id: TASK-56
title: 'A18: Admit a second environment without exhausting host memory'
status: Done
assignee:
  - '@task-56-53-session-isolation'
created_date: '2026-12-19T01:12:50Z'
updated_date: '2026-12-23T06:37:52Z'
labels:
  - session
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L173
  - https://github.com/nyc-design/Gamer-Arcade/pull/101
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 56000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Host-derived sizing for a single environment does not establish safe admission under load.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify low-memory refusal, second-environment admission and long-session cache use.
- [ ] #2 Compare balloon cost in matched runs without host-specific tuning.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
One account owns the arcade. Use one VM per independent live session, not per device or account. Keep the first session’s resources intact. Serialize admission and check actual memory, commit and disk headroom. Share the verified image, never a live writable disk. Reuse clean idle storage under one arcade budget. Preserve pending uploads and recovery state. Verify on Windows at the end.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. Host-derived memory sizing and balloon support exist.

Draft PR #101 at aff0aed serializes admission in procedures/boot.py and vm_slots.py and limits retention to slot zero in cache.py. Local storage tests covered low available RAM, low commit, failed admission and independent disks. Windows checks and matched balloon and long-session cache evidence remain open.

At aff0aed two simultaneous Windows boot commands each received 3072 MB with an explicit test cap. A third boot was refused at 1440 MB available. Neither earlier VM was resized. The three-boot persistence check passed and all five new disks were reclaimed with verified identity backups. Only short guest cache samples were collected. Long-session cache use and the matched Windows balloon comparison remain open. Do not benchmark without idle confirmation.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
PR #101 merged into main at bff25ac. The owner requested closure of the implementation and deferred remaining testing. At aff0aed, Windows admitted two 3072 MB guests under a test cap and refused a third at 1440 MB available without resizing the others. All four implementation CI jobs, 62 storage tests and 52 matrix tests passed. Only the evidence log changed at dc25c85. GitHub could not allocate a macOS runner for that repeat. Long-session cache use and a matched balloon comparison remain unverified. Confirm an idle host before benchmarking.
<!-- SECTION:FINAL_SUMMARY:END -->
