---
node: 1ZC4FSR7EN25C35V11RPE7N7TE
hint: procedures/boot.py
author: Coder
---
# Concurrent session logic review

**Purpose:** Let one account play separate games on the same arcade. A device joining an existing game shares its guest. A new game gets an independent guest only when the host can admit it without shrinking the first guest.

The checks reflect the approved session plan, not a review of the implementation.

- [x] [Lock the arcade] and [select storage] by the signed session. Reuse the first disk and clean idle slots. Never share a live disk.
- [x] [Boot] checks available resources and allocates separate SSH and local stream endpoints. [Publish] the session only after hardware admission.
- [x] [Route commands] by session on first execution, restart, cancellation and cleanup. Reject stale bindings rather than choosing another guest.
- [x] [Cache] immutable packages within one retention budget. Protect active games and pending saves.
- [x] [Shutdown] verifies identity and unmount before releasing the named guest. Keep the other sessions running.

[Lock the arcade]: ../../../../procedures/vm_slots.py#L5
[select storage]: ../../../../procedures/vm_slots.py#L32
[Boot]: ../../../../procedures/boot.py#L565
[Publish]: ../../../../procedures/vm_slots.py#L81
[Route commands]: ../../../../agent/src/state.rs#L154
[Cache]: ../../../../procedures/cache.py#L48
[Shutdown]: ../../../../procedures/shutdown.py#L77
