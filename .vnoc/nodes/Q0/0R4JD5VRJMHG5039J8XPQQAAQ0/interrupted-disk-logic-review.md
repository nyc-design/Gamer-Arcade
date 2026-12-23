---
node: 0R4JD5VRJMHG5039J8XPQQAAQ0
hint: testing/storage/recover.py::compact
author: Coder
---
# Interrupted disk logic review

**Purpose:** Recover unused allocation without discarding pending writes or evidence. Checks approve logic, not implementation.

- [x] [compact()] checks offline test state and exclusive access, then stages a sparse copy on the same volume.
- [x] [compact()] verifies every byte before atomic replacement and measures the free space after closing the original.

[compact()] calls [replace_disk()] without releasing the original disk handle. Windows uses a POSIX rename because the normal Windows replacement rejects an open destination.

[ranges()] identifies NTFS allocation through the open handle. Verification reads both files anywhere either file has allocated data. Only holes shared by both files are known to contain identical zeros.

[ranges()]: ../../../../testing/storage/recover.py#L164
[replace_disk()]: ../../../../testing/storage/recover.py#L54
[compact()]: ../../../../testing/storage/recover.py#L261
