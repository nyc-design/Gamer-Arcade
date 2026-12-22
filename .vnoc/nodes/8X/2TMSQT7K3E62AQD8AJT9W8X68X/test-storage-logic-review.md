---
node: 2TMSQT7K3E62AQD8AJT9W8X68X
hint: testing/host_storage.py::measure
author: Coder
---
# Test storage logic review

**Purpose:** Detect storage retained by a test even if startup or shutdown fails. Keep pending writes for recovery. Checks approve logic, not implementation.

- [x] [measure()] records free space and physical allocation before running the test and after cleanup, including failures.
- [x] [measure()] distinguishes a smaller allocation from actual host space recovered.

[measure()]: ../../../../testing/host_storage.py#L44
