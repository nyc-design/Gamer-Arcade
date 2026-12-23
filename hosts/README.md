# Running the Arcade Agent on a host

The agent must start when the user signs in and keep running. On a Mac and on Windows it has to run inside the signed-in desktop session, because the virtual machine it starts needs the GPU. So it is a per-user program everywhere, never a system service.

On a desktop, install the package for the host from the release `agent-v<version>`. Each package contains the agent with its tray icon and a `uv` program, so the host needs only an SSH client besides. Choose "Enroll with a code…" in the tray menu to enroll. [`agent/README.md`](../agent/README.md) describes the tray and the packages.

| Host | Package | Start at login |
|---|---|---|
| macOS (Apple silicon) | `.dmg` with `Gamer Arcade.app`. Drag the application to Applications and open it. | The application writes the LaunchAgent `~/Library/LaunchAgents/com.gamer.arcade-agent.plist` the first time it runs from a folder that is not a disk image. The LaunchAgent is limited to the Aqua session and sets `AbandonProcessGroup`, so running scripts survive when the agent stops. |
| Windows (x86-64) | `...-setup.exe`. It installs for the current user without administrator rights. | The installer and the application write the value `GamerArcade` under `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`. |
| Linux desktop (x86-64, arm64) | `.deb` or `.AppImage`. | The `.deb` installs `/etc/xdg/autostart/gamer-arcade.desktop`. The AppImage writes `~/.config/autostart/gamer-arcade.desktop` the first time it runs. |

The macOS application is signed ad hoc and **is not notarised**. Gatekeeper refuses to open it after a download until the user allows it under System Settings, Privacy & Security, or removes the quarantine mark with `xattr -dr com.apple.quarantine "/Applications/Gamer Arcade.app"`.

The agent registers the start at login once for each place it is installed in. A user who removes the registration keeps it removed.

## Linux without a desktop

A server runs the plain binary with `run` as a systemd user unit, and needs `uv` on `PATH`. Enroll first with `gamer-arcade-agent enroll --backend <url> --code <code>`, then put this in `~/.config/systemd/user/gamer-arcade-agent.service`:

```ini
[Unit]
Description=Gamer Arcade Agent
After=network-online.target

[Service]
ExecStart=%h/.local/bin/gamer-arcade-agent run
Restart=always
RestartSec=5
# Stopping or restarting the agent must not end the scripts it started.
KillMode=process

[Install]
WantedBy=default.target
```

Then run `loginctl enable-linger "$USER"`, so that the unit runs without a login, and `systemctl --user enable --now gamer-arcade-agent.service`.

**None of this has been run on a real desktop yet.** The packages are built in CI, and nobody has installed one or looked at the tray icon.
