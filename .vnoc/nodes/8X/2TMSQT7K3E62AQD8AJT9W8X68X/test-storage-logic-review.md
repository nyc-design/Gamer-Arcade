---
node: 2TMSQT7K3E62AQD8AJT9W8X68X
hint: testing/host_storage.py::measure
author: Coder
---
# Test storage logic review

**Purpose:** Detect storage retained by a test even if startup or shutdown fails. Keep pending writes for recovery. Checks approve logic, not implementation.

- [x] [measure()] records free space and physical allocation before running the test and after cleanup, including failures.
- [x] [measure()] distinguishes a smaller allocation from actual host space recovered.

- [x] [trial()] checks one host budget and free space across checkouts before starting work. A failed or interrupted run blocks the next launch until reviewed.
- [x] [inventory()] counts allocated bytes for disks, recordings, builds and other artifacts before and after cleanup.
- [x] [cache_artifact()] shares verified build inputs within a size limit and protects rollback files.
- [x] [trial()] releases disposable outputs on success and keeps unverified state for recovery.

[measure()]: ../../../../testing/host_storage.py#L53
[trial()]: ../../../../testing/host_storage.py#L148
[inventory()]: ../../../../testing/host_storage.py#L85
[cache_artifact()]: ../../../../testing/host_storage.py#L209
