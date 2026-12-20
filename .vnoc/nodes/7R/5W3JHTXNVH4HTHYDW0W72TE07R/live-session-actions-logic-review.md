---
node: 5W3JHTXNVH4HTHYDW0W72TE07R
hint: procedures/action.py
author: Coder
---
# Live session actions logic review

**Purpose:** Let the player control a running game and respond to a quit prompt without letting a different session use the same desktop. A capture returns its mounted path. Flush confirms delivery separately.

Checks approve the logic, not its implementation.

- [ ] [Claim the guest desktop][claim] for the signed session. Refuse competing controls without blocking another session's storage recovery.
- [ ] [Apply changes][apply] to the pad, recorder or shader. Do not report a rejected shader change as applied.
- [ ] [Save the replay][save] from the recorder's completed segments. Do not include the open segment or publish a failed join.
- [ ] [Hand over captures][capture] under distinct names. Leave the file queued for retry if the mount cannot expedite the upload.
- [ ] [Stop][stop] requests closure only for the launch's windows. Report new windows while waiting so the player can send a [shortcut][shortcut] to the selected window. Do not answer automatically.
- [ ] [Unmount][unmount] refuses to release a desktop in use and stops its recorder before removing the session.

[claim]: ../../../../procedures/gamer_lib.py#L91
[apply]: ../../../../procedures/apply.py#L25
[save]: ../../../../image/rootfs/usr/lib/gamer/gamer-replay#L37
[capture]: ../../../../procedures/action.py#L39
[stop]: ../../../../procedures/stop.py#L27
[shortcut]: ../../../../procedures/action.py#L85
[unmount]: ../../../../procedures/unmount.py#L21
