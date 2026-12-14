# Several separate sessions on one arcade

Status on 2026-12-14: one experiment run, no code written. The user has agreed that the Gamer app decides whether a device joins a running session (it gets another screen of that session) or starts a separate one. The user has not yet agreed to the recommendation below.

## The three ways considered

**Punktfunk's seats.** Punktfunk has its own feature for several players on one machine (`docs-site/content/docs/developers/multi-seat-contract/` in its repository). A root daemon, `punktfunk-seats`, gives every seat a system user `pf-seat-<n>` with a private home, a logind session, a compositor and a `punktfunk-host serve`. The box's host becomes a "door" that pairs devices and redirects each one to its seat. Its packaged `seat-session` script starts `kwin_wayland`, or gamescope when KWin is missing; it has no setting for Hyprland. A seat is tied to a Punktfunk profile, and the daemon has its own pad broker and udev rules. Gamer's window placement, replay buffer, pad broker and the stream's latency work are all built and measured on Hyprland under the user `gamer`, so seats would mean a second version of each. Rejected for that reason.

**Gamer's own users in one environment.** One Linux user per session, each with its own Hyprland, PipeWire and Punktfunk host. Gamer would have to keep each session's pads away from the others and run procedures as the right user. It is the fallback if the recommendation fails.

**One environment per session (recommended).** A second session starts a second copy of the same image: a second virtual machine on a Mac or Windows arcade, a second container on a Linux arcade. Nothing inside the image changes, and audio, pads, replay and shaders are separate without any code. The host launcher and the agent must be able to start and address several environments. This replaces the earlier rule of one Gamer environment per arcade, so it needs the user's agreement.

## The experiment (Mac, M4, 16 GB, 2026-12-14)

Two guests were booted from the same image file with QEMU's `-snapshot`, each with 4 CPUs and 4 GB. The second guest had its SSH port and Punktfunk's UDP port 9777 forwarded from other host ports (2225 and 9877). Each guest paired its own probe and streamed vkcube at 2400x1504 for 30 seconds. vkcube draws as fast as it can, so this is the worst case for the GPU.

| Run | Frames in 30 s | Latency, median | 95th percentile | Mac GPU load |
|---|---|---|---|---|
| Guest A streams, guest B idle | 3728 (124 per second) | 18.9 ms | 33.2 ms | 70% |
| Both stream: guest A | 2550 (85 per second) | 27.5 ms | 39.4 ms | 87 to 95% |
| Both stream: guest B | 2311 (77 per second) | 27.6 ms | 39.8 ms | 87 to 95% |

What this shows: two unmodified Punktfunk hosts run side by side behind different forwarded ports, each with its own identity and pairing, and an idle second guest does not change the first guest's numbers from earlier single-guest runs. The Mac had 44% of its memory free. With both streaming, the GPU was full and each stream got about two thirds of the frames at about 9 ms more latency.

What this does not show: how much of that loss is the two virtual machines and how much is two games sharing one GPU, which any design has. It needs the same two programs run natively on the Mac at once for comparison, and a run with content capped at 60 frames per second, which is what most emulated games draw.

## Still to check before building

1. The comparison above, and the same experiment on the Windows PC.
2. On a Linux arcade the environments are containers on one kernel. A pad that one Punktfunk host creates is a kernel device that the other container may see. Check that each pad broker takes only its own session's pads.
3. Each environment needs its own data disk (pairing, Tailscale identity) and its own ports. Decide how the agent names the environment a command is for; `runs_on` in the contract has only `host` and `environment` today.
4. How much memory each environment gets, and when the launcher refuses a further session.
