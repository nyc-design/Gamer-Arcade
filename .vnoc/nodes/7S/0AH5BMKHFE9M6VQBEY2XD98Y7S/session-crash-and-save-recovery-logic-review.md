---
node: 0AH5BMKHFE9M6VQBEY2XD98Y7S
hint: procedures/launch.py
author: Coder
---
# Session crash and save recovery logic review

**Purpose:** The shared Linux environment must report a game crash even when a wrapper masks the failure. Ending play must preserve unfinished saves so the authorized session can recover them and a new launch can load them.

Checks approve the logic, not its implementation.

- [x] [Launch][launch] distinguishes a game crash from a normal exit without host-specific rules.
- [x] [Stop][stop] bounds the wait for the game to close before the agent cancels the launch.
- [x] [Flush][flush] requests pending uploads and [checks the result][confirm]. Unconfirmed writes remain available for retry.
- [x] [Unmount][unmount] keeps session data when cleanup cannot be verified. A completed session can release its packages without deleting saves from another session.

[launch]: ../../../../procedures/launch.py#L32
[stop]: ../../../../procedures/stop.py#L24
[flush]: ../../../../procedures/flush.py#L21
[confirm]: ../../../../procedures/gamer_lib.py#L108
[unmount]: ../../../../procedures/unmount.py#L19
