---
id: TASK-18
title: 'C4: Complete missing emulator packages and firmware checks'
status: In Progress
assignee:
  - '@task-18-packages'
created_date: '2026-12-19T01:12:17Z'
updated_date: '2026-12-23T20:22:39Z'
labels:
  - compatibility
dependencies: []
references:
  - https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/gaps.md#L84
documentation:
  - https://github.com/nyc-design/Gamer-Arcade/blob/main/AGENTS.md
  - >-
    https://github.com/nyc-design/Gamer-Arcade/blob/main/docs/test-matrix.md#workloads
ordinal: 18000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Missing libraries, firmware and incorrect architecture pins can mask real rendering failures. Separate native Rice corruption from guest-specific failures.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Verify architecture-correct packages and authorized firmware.
- [ ] #2 Compare the corrupted scene from a clean start.
- [ ] #3 Require actual play for E03, E07, E09, E14 and E16, not a substituted emulator.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Work in testing/matrix on the shared guest launch path, not in host launchers or the image. Select exact packages by guest architecture and hash. Preserve the existing Mupen64Plus and DeSmuME pins and coordinate with TASK-21 by leaving shader work alone. Verify the named RPCS3 and Vita3K releases for both architectures. Use the emulators’ own installers for authorized firmware in isolated profiles. Verify installed files including Vita fonts before launch. Pass the selected game in the layout each emulator expects. Keep missing Citra and ARM inputs blocked without substitutions. Exercise bad packages, incomplete firmware, nested game paths and launch commands with isolated fixtures. Ask before hardware trials, real firmware use or opening a PR. Reuse prior native Rice evidence, but keep the clean-start comparison and five gameplay gates open until observed.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Imported from c658f10: Partial. [#47](https://github.com/nyc-design/Gamer-Arcade/blob/c658f10/docs/arcade-status.md#shared-application-libraries-2026-12-17) supplied GLU and minizip. Windows Mupen64Plus reached a battle. Rice menu corruption also appeared natively. Citra, PS3 firmware, Vita fonts and ARM fixtures remain incomplete.

Claimed from origin/main at 7d07b9f. RPCS3 and Vita3K were permanently blocked by the missing launch recipe. Vita3K also lost its nested title path. Upstream release metadata supplies both RPCS3 33afa21f and Vita3K 7546104e Linux AppImage digests for x86-64 and ARM64. No hardware or private files accessed.

Branch task-18-packages at b1b8e77 contains the proposed flow in testing/matrix/run.py and .vnoc/nodes/X8/4F5RWZS8XNBZ001V8XA5X42XX8/emulator-package-and-firmware-logic-review.md. The 53 existing matrix tests, V-NOC and diff checks passed. The outline does not enable new launches. Await approval of the firmware preparation flow before implementation. Remaining work includes verifying private inputs, finding trustworthy Citra and ARM packages, implementing and testing launch preparation, the clean-start Rice comparison and actual play on all five titles.

The user approved the proposed setup flow. Implementation 9ae23ea and evidence log eb65481 are pushed on task-18-packages. Updated testing/matrix/run.py and test_run.py, added console_setup.py and test_console_setup.py, and aligned AGENTS.md, docs/test-matrix.md, docs/arcade-status.md and the V-NOC review. No change to the image, platform procedures or shader handling. A Linux check streamed all four upstream RPCS3 33afa21f and Vita3K 7546104e AppImages without running them. Both architectures matched the pinned SHA-256 and ELF machine codes. All 62 matrix tests passed, including simulated firmware setup and failure cleanup. V-NOC and diff checks passed. No PC, real game or firmware was used. Still required: inventory authorized firmware, fonts and games, verify Citra and ARM64 Mupen64Plus and DeSmuME packages, test real guest installation and gameplay for E03, E07, E09, E14 and E16, and compare Rice from a clean start. Keep TASK-21 shader evidence separate. Ask before host access and before PR creation or merge.

The user authorized read-only inventory on December 23, 2026. Compared to eb65481, RPCS3 matched both CPU pins. The x86-64 Mupen64Plus and DeSmuME pins matched. Both Vita3K executables target the correct CPU but differ from the pinned build. Vita system update headers passed preliminary checks. The separate Vita font update and PS3 firmware were absent from both inventories. Citra remains unavailable on both and Mupen64Plus and DeSmuME remain unavailable on ARM64. No installs, launches, streams or gameplay tests were performed. Preserve existing packages and obtain authorization before any staging or guest tests. All three criteria remain open.

With staging approval, both hosts now have the Sony PS3 and Vita font updates. The PS3 and both Vita update headers passed local format checks. New downloads matched the checksums in the official paths and independent copies. Both versioned Vita3K packages match their pins and the previous copies remain unchanged. Revision 8c9daa4 selects those versioned filenames in testing/matrix/run.py with regression coverage in test_console_setup.py and updates docs/test-matrix.md and docs/arcade-status.md. All 63 local matrix tests, V-NOC and diff checks passed. Flathub Citra CLI candidates for both architectures, Flathub ARM64 DeSmuME with SoundTouch and the Fedora ARM64 Mupen64Plus package including Rice were staged separately and checked for architecture. Citra is archived. None of the isolated candidates are enabled. No games, guest launches, firmware installs or benchmarks were run. Remaining: guest dependencies, setup and launcher checks, clean-start Rice comparison and gameplay on all five emulators. Both hosts released. Ask before additional host access or PR creation.

December 23: PR #105 retired E07 by user decision. Keep E07 excluded, not passed. Merged origin/main at 0d5c240. In the Windows x86-64 guest at 8c9daa4, Vita3K installed the system files and fonts, verified the staged title and cleaned up. The archived Citra CLI linked and returned help. Mupen64Plus and Rice linked. No gameplay or rendering claim. RPCS3 33afa21f installed 4.93 but exited 143 during teardown. At bbe8b32 a fresh guest verified the installer success log, exact teardown error and installed library before warning and continuing. The installer still exits abnormally. All four trial disks were reclaimed. All 64 matrix tests, V-NOC and diff checks passed. Updated testing/matrix/console_setup.py, run.py, test_console_setup.py, test_run.py, the logic review and docs/test-matrix.md and docs/arcade-status.md. Branch head 06c9d16. Mac Development is unavailable in this chat. Next run the approved ARM64 guest package and firmware checks only. Citra and ARM64 Mupen64Plus remain disabled pending working launch recipes. Ask before E03, E09, E14 and E16 gameplay, clean-start Rice comparison, streaming or PR actions.

At 06c9d16 in the M4 ARM64 guest, the Citra CLI linked and returned help. The Fedora Mupen64Plus launcher and plugins including Rice linked but its core requires missing liblirc_client.so.0. After a private staging path correction, RPCS3 verified installation with the same 143 teardown warning as Windows and removed the temporary firmware. The memory pressure check stopped the guest before Vita. Both guests stopped and flushed. Free space returned to its starting level after a delay, with neither disk present. The Mac is released. Status is pushed at 5613572. Wait for an idle Mac for Vita only. Resolve the ARM64 core dependency without host installs. No gameplay, streaming, benchmark, image changes or PR actions were performed.
<!-- SECTION:NOTES:END -->
