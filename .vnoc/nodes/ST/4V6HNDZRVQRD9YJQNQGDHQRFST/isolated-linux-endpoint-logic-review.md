---
node: 4V6HNDZRVQRD9YJQNQGDHQRFST
hint: procedures/boot.py::boot_linux
author: Coder
---
# Isolated Linux endpoint logic review

**Purpose:** Start one Linux arcade without using the desktop of the person logged in. Boot returns ready only after the agent can reach the isolated gamer account. Commands then run under the image's user manager until shutdown releases the environment.

The checks approve the proposed logic, not its implementation.

- [ ] [Boot][boot] serializes starts and stops. The unprivileged procedure may request only the preconfigured system service for its own account. It cannot choose privileged commands, mounts or devices.
- [ ] [The host service][service] verifies the administrator's image and key configuration. It mounts the shared image read-only and creates private namespaces, a new SSH host key and a host-only management link. It exposes only the selected GPU and authorized state.
- [ ] [The host service][service] applies the restricted login policy before opening SSH. It starts the image's systemd manager and the private Cage, Hyprland, audio and Punktfunk services. Failure withdraws the endpoint and releases that instance's resources.
- [ ] [Boot][boot] reads the protected endpoint record and pins the key before connecting. It verifies a distinct boot identity, the image, writable state and user services. It writes `environment.json` atomically and returns ready. Failure must not stop a previously running instance.
- [ ] [The agent][agent] uses its existing SSH runner for commands, journal reads, cancellation and exit status. It rejects legacy Linux desktop descriptors. A replacement must not reuse another instance's SSH connection, unit or cleanup path.
- [ ] [Recovery][recovery] reconnects after an interruption without executing the command twice. An absent or changed instance means a new command is refused or an existing unit is lost. Neither case starts a host command.
- [ ] [Shutdown][shutdown] checks instance identity and pending mounts. A forced stop can override a pending mount but cannot target a replacement. Remove the descriptor only after the instance and mounts are gone.

## Decisions for review

Use `systemd-nspawn` from Ubuntu's `systemd-container` package on the Linux host. Restrict the agent to starting and stopping its own administrator-installed service. Keep the existing SSH and systemd command contract rather than installing an agent in the image. No Mac or Windows transport changes are proposed.

[boot]: ../../../../procedures/boot.py#L41
[service]: ../../../../hosts/linux/endpoint.py#L5
[agent]: ../../../../agent/src/environment.rs#L189
[recovery]: ../../../../agent/src/environment.rs#L503
[shutdown]: ../../../../procedures/shutdown.py#L16
