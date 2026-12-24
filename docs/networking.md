# Networking: how a player reaches an arcade

Decided with the user on 2026-12-14. The measure is the user's own setup: Tailscale on the arcade and on the client, which works from anywhere with every client. Gamer must not be harder or worse than that, and Gamer runs no relay.

## The design

Tailscale runs inside the Gamer environment and joins **the user's own tailnet**. A player's device in the same tailnet reaches the selected environment at its own address from anywhere: with the Punktfunk client, with Moonlight, or with a browser. Tailscale chooses the path itself (the local network, a direct connection across the internet, or Tailscale's own relays), so Gamer has no path logic.

- **Joining.** The `network` procedure starts the login and reports the address at which the user approves the arcade. Each new VM disk needs its own approval. Never copy an active guest's identity to another disk. Afterwards the procedure reports the arcade's tailnet name and addresses, which the backend stores and hands to clients with the pairing PIN.
- **Identity.** Tailscale's state is on the data disk (`/var/lib/gamer/tailscale`), so an image update does not ask for approval again. A tailnet's key expiry (180 days unless the user turns it off for the machine) does.
- **Nothing on the host.** Tailscale is in the image, the same on Mac, Windows and Linux arcades. It only dials out, so the guest needs no inbound port forward from the host.
- **DNS.** The environment does not take the tailnet's DNS settings (`--accept-dns=false`); its own resolver serves the session WebDAV.

## Windows stream access

By default QEMU forwards SSH and the stream only on `127.0.0.1`. A client on the PC uses the [session's forwarded port](../contract/README.md#running-in-the-environment). Another device uses the guest's tailnet address and guest port, even on the same Wi-Fi. The Windows boot result does not publish loopback as a LAN address.

For direct LAN access, the host operator can set `GAMER_WINDOWS_LAN_STREAM=1` in the agent's launch environment. This applies only to manifest releases without local image or runtime overrides. `local_stream_only: true` always takes precedence. Stop the guest before changing network modes.

Boot checks Windows' active policy without changing it. The selected adapter must be on a Private network. Slot zero requires an existing inbound allow rule named `GamerArcade-UDP-9777` for the exact QEMU executable, that adapter's IPv4 address and UDP port 9777. Each additional slot uses 9777 plus the slot number in both the name and port. The rule must be enabled and enforced only on the Private profile. Limit remote addresses to the local subnet. Leave remote ports, services and interface filters unrestricted. A path change requires rechecking the rule for the new release. If verification fails, the launcher refuses the LAN start before binding. Leave the setting unset to use the guest tailnet without host rules.

Local tests must use the current runner and procedure together. Retire copies that cannot request loopback. Never disable firewall notifications or create exceptions for test copies. Verify first use on an isolated Windows host without previous exceptions, including a repeat launch and a changed executable path. Check the actual listeners and firewall events as well as the absence of dialogs.

## Ports of an emulator

A program in the environment that listens on all interfaces is reachable at the arcade's tailnet address without any forwarding. That is how another application in the user's tailnet, such as ChromaCatch, reaches an emulator's own network port (Azahar's RPC server, RetroArch's network commands). Three things to know:

- The emulator's config must turn the port on and must not bind it to `127.0.0.1` only. That config comes from the session's configuration, not from the image.
- These protocols have no authentication. Every device in the tailnet, and every user the machine is shared with, can reach them unless the tailnet's access rules say otherwise.
- Separate VMs can listen on the same guest port because each VM has its own tailnet address. For a local stream through the host, use the [forwarded port for that session](../contract/README.md#running-in-the-environment).

## Tested

Mac guest, 2026-12-14, Tailscale installed into a running guest: `tailscaled` starts with its state in `/var/lib/gamer/tailscale`; `tailscale netcheck` from behind QEMU's user-mode network and a home router reports UDP working and a mapping that does not vary by destination, which is the case where Tailscale connects directly; the `network` procedure reports the approval link and, run again, reports it again.

## Not tested

- Approving the link, and anything after it: a stream over the tailnet, whether the connection is direct or relayed, and its latency against the local numbers.
- Moonlight. The image turns on Punktfunk's GameStream support (`PUNKTFUNK_GAMESTREAM=1` in a drop-in of the user service). In the Mac guest the same setting made Punktfunk listen on TCP 47984, 47989 and 48010. No Moonlight client has connected.
- The browser. Punktfunk's docs serve its page with `tailscale serve` under a `ts.net` name with a real certificate; how the Gamer web player uses that is not designed.
- An emulator port reached from another tailnet device.
- The image built with Tailscale in it, Windows, and Linux.
