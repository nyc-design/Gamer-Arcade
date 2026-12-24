---
node: 1ZC4FSR7EN25C35V11RPE7N7TE
hint: procedures/boot.py
author: Coder
---
# Windows stream access logic review

**Purpose:** Start a game without Windows firewall dialogs. Keep local clients on the host and let other devices use the guest's own tailnet. Direct LAN access needs an explicit choice and existing permission.

The checks record approval of the logic, not of the implementation.

- [x] [Select the Windows forward][endpoint] separately for each session. Tests and default launches use loopback.
- [x] [Verify LAN permission][endpoint] before binding or launching QEMU. Return a failure if the host cannot verify permission.
- [x] [Check the running session][retry] before reusing an endpoint. Keep concurrent sessions independent.
- [x] [Publish the result][report] without advertising a loopback address to other devices. Keep guest tailnet access independent of the host forward.

[endpoint]: ../../../../procedures/boot.py#L196
[retry]: ../../../../procedures/boot.py#L608
[report]: ../../../../procedures/boot.py#L246
