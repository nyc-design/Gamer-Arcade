# Archived production testing proposal

Use the [current test matrix](test-matrix.md) for acceptance. The milestones below predate the current platform and are not implementation instructions.

Written 2026-12-14. This plan covers the arcade side only: the Arcade Agent, the Gamer image, the host launchers, and the command procedures that use the session WebDAV. The backend is built afterwards, around what this plan produces.

## 1. What "ready for production testing" means

The target is one complete session that the mock backend drives from start to finish, with nobody touching the arcade by hand. The session boots the Gamer environment, mounts the session WebDAV, caches an emulator and a game, configures, streams, launches, and then stops, flushes the save, unmounts and shuts down. A second session then sees the save that the first one wrote.

The same session must also survive faults: the agent restarting, the connection into the guest dropping, the WebDAV going away, and a flush failing. No command may run twice, and no save may be deleted before the server has it.

Each result is reported in one of three tiers, and a tier never stands in for another:

| Tier | Where it runs | What it proves |
|---|---|---|
| Mock conformance | My workspace (Linux arm64, Docker, no GPU, no FUSE) | The agent's command loop, signatures, recovery, and rclone's behaviour through its VFS layer |
| Real guest | The Gamer image booted on the Mac and the Windows PC, talking to mocks served from my workspace | Real `rclone mount`, systemd units, Punktfunk, a real emulator |
| Physical host | Mac, Windows PC, Legion Go; Linux GPU VM when the quota exists | Install on a clean machine, launcher preflight, performance |

Linux with a GPU stays marked "blocked" until a GPU VM exists. A non-AMD Windows GPU stays marked "untested".

## 2. Repository layout

```
image/           the Gamer image (exists)
agent/           the Arcade Agent, a Rust workspace
procedures/      the command scripts: boot, mount, cache, configure, stream, launch, stop, flush, unmount, shutdown
hosts/           what each host OS needs around the agent: service install, and the launcher parts the boot script calls
contract/        the Arcade Route schema, copied from the backend, with fixtures
testing/         mock Arcade API, mock WebDAV, fault tests, test keys
docs/            design and research (exists)
```

## 3. Decisions I am making, with reasons

**The procedures live in Gamer-Arcade.** A procedure is tied to the image and to the launchers, so it has to be tested with them. The backend takes a tagged release of `procedures/` and signs a procedure when an agent claims the command. The backend keeps no second copy to drift.

**The backend's contract is the authority, and the mock follows it.** `contract/` holds the OpenAPI schema of the Arcade Route with the Gamer commit it was copied from. The mock Arcade API in `testing/` implements that schema plus the behaviour that a schema cannot state: one claim per command, the full claimed list on every claim call, cancellation, and a `404` for a report that was already handled.

**The agent stays generic.** The agent knows commands, signatures, two ways of running a script, and marker lines. It does not know what a mount or an emulator is. It has three parts: a core that keeps a journal on disk, the two runners (a process on the host, and a systemd unit inside the environment), and the connections to Redis and the Arcade API.

**The agent drains work at four moments, and never on a timer.** It asks for work when it starts, when its Redis subscription comes back, on a nudge, and after it reports a command as finished. The fourth moment is new. It costs no idle calls, and it covers a nudge that Redis dropped while the agent was busy.

**The boot procedure tells the agent how to reach the environment.** The boot script writes one file, the environment descriptor: the SSH address and port, the guest's host key, the image version, and an ID that changes on every boot. The agent reads this file before each environment command. A changed boot ID is how the agent knows that the environment restarted, so it reports the old commands as lost.

**Starting the virtual machine is Python, not Rust and not PowerShell.** The boot and shutdown procedures hold the launcher logic for all three host OSes in one place, with a small part per OS. They are ported from the research launchers one behaviour at a time, starting from the versions that work today (`image-boot.ps1`, `host-settings.ps1`, `image-boot.sh`), so a new agent and a new launcher are never debugged in the same step.

**Persistent data sits on a second disk, outside the image.** The image is replaced whole on an update. A separate data disk (a folder on a Linux arcade) holds what must outlive a shutdown: rclone's cache with its pending save uploads, the package store, and Punktfunk's pairing identity. The data is in three classes: cache that can be deleted at any time, unsent saves that are never deleted until the server has them, and session scratch that is deleted when the session ends cleanly.

**The runtime and the image reach the host as release files.** The boot procedure downloads a version manifest from this repository's releases, checks each file's SHA-256, and keeps the files on the host. Session content and emulators come from the session WebDAV, as designed.

**The session token is valid for the whole session and is not in the script.** The agent hands it to the mount procedure through a file that only the session's unit can read, so it never appears in a signed script, a unit name, the journal or a log. The server checks the session's status on every WebDAV request.

**Flush only makes queued uploads due and waits for them.** It does not sync a folder. If uploads are still pending when the flush gives up, the procedure reports failure and leaves the cache and the scratch folder in place, and the unmount procedure refuses to delete them.

## 4. Questions for you

These four change how the arcade behaves for a real user, so I am not deciding them myself.

1. **How does a machine become an arcade?** My proposal: the web app shows a one-time code, the user types it into the agent's installer, and the agent exchanges it for a credential of its own, stored in the OS keychain. The user can revoke an arcade from the web app.
2. **What happens to a running game when the backend or the WebDAV becomes unreachable?** My proposal: the game keeps running, saves queue on the arcade's disk, and they upload when the connection returns, also after a restart of the arcade.
3. **How do a command's values reach its script?** The contract in Gamer pull request 23 writes the values into the script text, so every command carries a different script. My proposal: the script is the fixed, tested file from `procedures/`, and the values travel beside it as JSON that the signature also covers. Then the script that runs in production is byte for byte the one that was tested. This changes a contract another agent wrote, so it needs your agreement.
4. **May I use subagents?** The Rust agent core and the mock services are independent pieces that two subagents could build while I do the WebDAV tests.

## 5. Milestones

Each milestone ends with a report to you.

**M0. Contract and harness.** Copy the Arcade Route schema into `contract/`. Build the mock Arcade API, with a real Redis in Docker, and a mock WebDAV that follows the namespace and the write rules of the design (redirects for read-only files, `PUT`, `MOVE` and `DELETE` only in synced folders, `403` elsewhere). Add fault switches: drop a response, delay, refuse, go offline. Tier: mock.

**M1. Two risk spikes.**
- *Storage.* Run the union overlay on a real `rclone mount` inside the Gamer image on the Mac, against the mock WebDAV. Cases: overwrite an existing server file, create, delete, rename over an existing file, random writes, a file kept open, the WebDAV going offline during a write, an interrupted upload, a restart of rclone with uploads pending, and two flushes in a row. This is first because it is the least proven part of the design, and its one earlier test ran without a real mount.
- *Command path.* A minimal Rust agent that claims one command, verifies it, runs it as a systemd unit, follows its log and reports it. Then the four untested cases from the design: drop the connection right after start and in the middle of output, restart the agent during a long command, cancel while disconnected, and restart the guest.

**M2. Agent core.** The journal, recovery at every step (claimed, verified, started, exited, reported), duplicate delivery, unsent reports kept across a restart, cancellation, and the host runner. Built for Linux, macOS and Windows on x86-64 and arm64 by CI. Tier: mock, plus a native Linux run in my workspace without a GPU.

**M3. First full session on the Mac.** Boot, mount, cache, configure, launch a test program, stop, flush, unmount, shutdown, all driven by the mock backend. Then the fault runs from section 1.

**M4. Complete image and real workload.** The data disk, the package store, the session slice, Punktfunk's display for a session, and Dolphin, shaded by the Vulkan shader layer, fetched from the WebDAV. The same session streamed to a client.

**M5. Windows.** The same session on the Windows PC and on the Legion Go, including the memory preflight and the refusal on a host that is too small.

**M6. Linux.** The native path: the machine is the environment, and boot only checks readiness. Everything that needs no GPU is tested in my workspace during M2 and M3. The GPU run is one prepared create-test-delete script, shown to you with its cost before it starts.

**M7. Install and release.** The agent as a service on each OS (a per-user service on Mac and Windows, because the virtual machine needs the signed-in desktop session), signed release files with a manifest, a diagnostic bundle with secrets removed, and a recovery page in the docs.

## 6. Known risks

- A per-user service on Windows stops when Modern Standby freezes the desktop session. This was seen on the Legion Go and needs a designed answer in M5, not a power setting changed by hand.
- `uv run --script` downloads Python packages on first use. Procedures will use the standard library only where they can, and the image will carry a managed Python, so a session start does not depend on a package index.
- The workspace has no FUSE, so every real-mount result comes from a guest on the Mac or the PC.
- The Mac runtime is still a hand-built folder (`rt-ringq`). M3 uses it as it is, and the reproducible build stays on the deferred list until M7 needs a release file.
