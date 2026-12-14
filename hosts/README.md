# Running the Arcade Agent on a host

The agent must start when the user signs in and keep running. On a Mac and on Windows it has to run inside the signed-in desktop session, because the virtual machine it starts needs the GPU. So it is a per-user service everywhere, never a system service.

Each script below installs the agent for the current user and takes the path of the agent binary. Enrol first: `gamer-arcade-agent enrol --backend <url> --code <code>`. The host also needs `uv` and an SSH client on `PATH`.

| Host | Script | What it sets up |
|---|---|---|
| Linux | `linux/install.sh <agent>` | A systemd user unit, with lingering turned on so it runs without a login. `KillMode=process` keeps running scripts alive when the agent restarts. |
| macOS | `macos/install.sh <agent>` | A LaunchAgent in `~/Library/LaunchAgents` that starts at login and is restarted if it exits. |
| Windows | `windows\install.ps1 <agent>` | A scheduled task that starts at logon in the interactive session and is restarted if it exits. |

**None of these three scripts has been run yet.** The session tests start the agent from a terminal.
