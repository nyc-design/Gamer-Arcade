#!/bin/sh
# Installs the Arcade Agent as a systemd user service. Usage: install.sh <path of the agent binary>
set -eu
agent=$(realpath "$1")
mkdir -p "$HOME/.config/systemd/user"
cat > "$HOME/.config/systemd/user/gamer-arcade-agent.service" <<UNIT
[Unit]
Description=Gamer Arcade Agent
After=network-online.target

[Service]
ExecStart=$agent run
Restart=always
RestartSec=5
# Stopping or restarting the agent must not end the scripts it started.
KillMode=process

[Install]
WantedBy=default.target
UNIT
loginctl enable-linger "$USER"
systemctl --user daemon-reload
systemctl --user enable --now gamer-arcade-agent.service
