---
node: 60J6ZGT40N0M3KP56MXJQMKFTE
hint: procedures/cache.py
author: Coder
---
# Package retention logic review

**Purpose:** Reuse immutable downloads across sessions without limiting which games a player can launch. Keep space for saves and remove excess packages after play.

Checks approve the logic, not its implementation.

- [x] [Cache][cache] accepts immutable packages by hash and keeps user data separate.
- [x] [Admission][cache] permits a working set above the retention limit only when the disk can also accommodate saves.
- [x] [Eviction][trim] removes the least recently used inactive packages and protects active games.
- [x] [Session cleanup][release] releases the finished session's references and reclaims excess storage without evicting another game's files.

[cache]: ../../../../procedures/cache.py#L48
[trim]: ../../../../procedures/package_store.py#L49
[release]: ../../../../procedures/package_store.py#L73
