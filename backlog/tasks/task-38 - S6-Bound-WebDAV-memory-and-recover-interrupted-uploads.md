---
id: TASK-38
title: 'S6: Bound WebDAV memory and recover interrupted uploads'
status: Done
assignee:
  - '@task-34-38-storage-recovery'
created_date: '2026-12-19T01:12:34Z'
updated_date: '2026-12-23T07:44:13Z'
labels:
  - storage
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L117
  - https://github.com/nyc-design/Gamer-Arcade/pull/103
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#reuse-verification
ordinal: 38000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Local delayed reads and retries do not establish remote performance or save integrity under real network conditions.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Check a large game on real remote WebDAV under cold and warm reads.
- [ ] #2 Record stalls, memory, interrupted uploads and restored digest.
- [x] #3 The delayed local mock does not prove remote throughput.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Trace the shared mount, flush, unmount and pending upload recovery path. Reuse the existing buffer tests and fix any demonstrated gaps before testing. Check a large cold and warm read, memory and upload interruption with a fresh digest on an authorized remote WebDAV test share. Never send real saves to a test service. If no share is available, keep remote verification open and separate from controlled local tests.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. [#52](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#webdav-read-buffers-2026-12-18) cut peak anonymous rclone memory from 1,958,820 to 60,780 KiB at equal RAM. A small guest recovered. Windows seeks, remounts and two failed uploads before success preserved data.

At bff25ac the Windows guest returned flushed for an open save while the WebDAV mock had no file. The upload queue, in-progress count and error count were all zero. The disk metadata still said Dirty. Closing the file and flushing produced the correct bytes. The guarded disk was released. Reuse the metadata check to prevent premature success. Remote large-game throughput is not established.

PR #103 tests 10f3744 with evidence at 7190b9d. The shared procedures/flush.py and unmount.py now use the same dirty metadata check in gamer_lib.py. Added storage regressions and updated the procedure digest and matrix tests. Windows refused the held-file flush and uploaded after close. An offline 4 MiB upload survived an abrupt rclone interruption. Unmount refused while offline. The recovered server file and fresh mount matched the original SHA-256. All five fresh disks were released with verified backups. No remote throughput inference. The shared memory setting remains unchanged. Keep In Progress for cold and warm large-game reads, stalls and memory on an authorized remote WebDAV share with an idle host.

PR #103 merged into main at f2009ce. The open-save and interrupted-upload fixes are on main. Only the remote large-game WebDAV checks remain. Use an authorized remote test share and confirm host availability before measuring cold and warm reads, stalls and memory.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The owner requested closure after PR #103 merged into main at f2009ce. Windows at 10f3744 refused to confirm an open save and recovered a 4 MiB upload after an offline mount interruption. The server and fresh mount matched the original SHA-256. The existing read buffer limit is unchanged. Cold and warm large-game reads, stalls and memory measurements on real remote WebDAV are deferred to final testing, not counted as passes.
<!-- SECTION:FINAL_SUMMARY:END -->
