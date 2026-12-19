---
id: TASK-77
title: 'G01: Verify Steam game gameplay'
status: To Do
assignee: []
created_date: '2026-12-19T01:13:11Z'
updated_date: '2026-12-19T01:13:12Z'
labels:
  - workload
  - blocked-at-import
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L144
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
ordinal: 77000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Use Digimon Story Cyber Sleuth: Complete Edition (Steam app `1042550`). Check `app_digister/Digimon Story CS.exe` under the manifest's install directory. Pin the build and scene before comparing native Windows with Steam and Proton in the guest. Test gameplay, save and resume.

Apply R4 and the applicable API and performance checks to this workload. Share matching evidence with related tasks. Unrecorded cases are not run.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify Digimon Story Cyber Sleuth installation, Steam and Proton, matched play, save and second launch.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Blocked. The selected library lacked app 1042550.
<!-- SECTION:NOTES:END -->
