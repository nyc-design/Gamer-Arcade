---
node: 5NSM69ANDAJ932KDWFHGAT69PA
hint: testing/storage/build.py::maintain
author: Coder
---
# Local build logic review

**Purpose:** Bound local build leftovers without deleting rollback assets or interrupting Docker. Checks approve logic, not implementation.

- [x] [maintain()] measures Docker storage and limits retention to obsolete Gamer images, disposable compiler containers and private build cache.
- [x] [maintain()] checks memory after builds without restarting Docker or changing the configured limit.

[maintain()]: ../../../../testing/storage/build.py#L93
