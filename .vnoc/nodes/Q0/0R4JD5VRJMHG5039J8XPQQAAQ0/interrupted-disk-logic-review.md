---
node: 0R4JD5VRJMHG5039J8XPQQAAQ0
hint: testing/storage/recover.py::compact
author: Coder
---
# Interrupted disk logic review

**Purpose:** Recover unused allocation without discarding pending writes or evidence. Checks approve logic, not implementation.

- [x] [compact()] checks offline test state and exclusive access, then stages a sparse copy on the same volume.
- [x] [compact()] verifies every byte before atomic replacement and measures the free space after closing the original.

[compact()]: ../../../../testing/storage/recover.py#L163
