# Several separate sessions on one arcade

Status on 2026-12-14: two experiments run, no code written. The user has agreed that the Gamer app decides whether a device joins a running session (it gets another screen of that session) or starts a separate one, and has agreed to one environment per session.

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

## Memory and CPU: no share is reserved for a second session

The user's requirement (2026-12-14): the first session must get everything the host has, because usually it is the only one and a heavy game needs it all. Nothing may be held back for a second session that may never come.

The proposed way, not built: every environment is started with the same large limits as today, and the host shares what is really used.

- **CPU.** A virtual CPU is a host thread. Two environments that each have all the host's cores share them through the host's scheduler, and an idle environment costs nothing.
- **Memory.** The memory size given to a guest is a ceiling. The host supplies a page only when the guest first uses it. With a `virtio-balloon` device that has `free-page-reporting=on`, the guest also hands pages back when a program frees them.
- **Starting a second session.** The launcher looks at the memory the host has free at that moment. It starts the second environment when that is above a minimum, and refuses with a reason when the first session is using the memory. The first session is never shrunk.

Measured on the Mac (M4, 16 GB) with a guest given 8192 MB and that balloon device:

| Moment | Memory the guest's QEMU holds on the Mac |
|---|---|
| After boot | 2383 MB |
| While a program in the guest holds 3 GB | 5395 MB |
| 12 seconds after that program exited | 3146 MB |
| 32 seconds after it exited | 2355 MB |

The same check on the Windows PC (Ryzen 5800H, 13.2 GB visible, WHPX, runtime r31g13) with a guest given 6144 MB and the same balloon device:

| Moment | QEMU's working set | Memory free on Windows |
|---|---|---|
| Before boot | | 7290 MB |
| After boot | 1920 MB | 5259 MB |
| While a program in the guest holds 3 GB | 4633 MB | 2524 MB |
| 15 seconds after that program exited | 2034 MB | 5158 MB |
| 45 seconds after it exited | 1909 MB | 5289 MB |

So the memory comes back on Windows as well. One difference: QEMU's private bytes stayed at about 6800 MB throughout. Windows counts a guest's whole size against its commit limit (physical memory plus the page file) from the start, so a second environment also needs that much commit to be available, even though it needs little physical memory. The launcher's check on Windows must look at both.

## What the launcher does now (2026-12-14)

`procedures/boot.py` starts every environment with the balloon device, and sizes a guest from what the host has free at that moment:

- **Mac:** the smaller of half the machine and the available memory minus 1536 MB. Available memory is the machine's size times `kern.memorystatus_level`, the percentage that macOS's `memory_pressure` tool reports as free. Before this change the Mac launcher did not look at free memory at all.
- **Windows:** the smaller of available physical memory and available commit, minus 1536 MB.
- On both, `maximum_memory_mb` caps the size when it is given (until 2026-12-15 it defaulted to 6144; the guest now gets what the machine can give, up to three quarters of its memory and never its last 4 GB), and below 3072 MB boot refuses with a message that names closing programs or ending another session.

Nothing is reserved for a second environment, and a running environment is never shrunk. The research boot scripts have the device too.

Stream latency on the Mac with and without the device, vkcube at 2400x1504 for 30 seconds, runs alternated:

| Run | Frames | Median | 95th percentile | 99th percentile |
|---|---|---|---|---|
| Without, first | 3696 | 18.6 ms | 33.4 ms | 38.6 ms |
| With, first | 3676 | 18.5 ms | 35.1 ms | 40.0 ms |
| Without, second | 3744 | 18.5 ms | 33.0 ms | 38.1 ms |
| With, second | 3747 | 18.6 ms | 33.1 ms | 39.2 ms |

The median and frame count do not move. The 99th percentile was about 1 ms higher with the device in both pairs, which two short pairs cannot separate from run-to-run variation. `boot.py` itself was run on the Mac: it started a 6144 MB guest at 73% free memory, the guest loaded the balloon driver, and `shutdown.py` stopped it.

Not tested: `boot.py` on Windows after this change (only its memory query was run there, and returned 7241 MB available and 7269 MB of commit); stream latency with the device on Windows; a refusal caused by a real first session; memory the guest uses as file cache, which is not handed back; two environments that both grow after they have started.

## Independent sessions on one account, 2026-12-23

The [signed session ID](../../contract/README.md#running-in-the-environment) selects a VM, not a player or a device. Boot and shutdown share a lock. Boot checks current resources after the previous admission finishes. Starting another session never resizes a running VM.

Slot zero keeps the original `data.img` and UDP 9777. Each additional VM has its own disk, pairing state, SSH key, logs and snapshots in `slots/<n>`. The host forwards a separate UDP port to guest port 9777. Boot reuses the lowest idle slot. Only slot zero retains inactive packages. A failed recovery keeps the original disk assigned until the same session can recover its writes.

The backend must supply the ID throughout the lifecycle and return the correct connection details. Linux refuses a second session until the host service can isolate another desktop and its kernel input devices. A VM boot alone does not prove independent sound, pads, gameplay, sustained memory use or stream cost.
