#!/bin/sh
# Installs the Arcade Agent as a LaunchAgent of the current user. Usage: install.sh <path of the agent binary>
set -eu
agent=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
plist="$HOME/Library/LaunchAgents/com.gamer.arcade-agent.plist"
mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"
cat > "$plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.gamer.arcade-agent</string>
  <key>ProgramArguments</key><array><string>$agent</string><string>run</string></array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <!-- Aqua: only in the signed-in desktop session, where the virtual machine can reach the GPU. -->
  <key>LimitLoadToSessionType</key><string>Aqua</string>
  <!-- Leave the scripts the agent started running when the agent stops. -->
  <key>AbandonProcessGroup</key><true/>
  <key>EnvironmentVariables</key><dict><key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string></dict>
  <key>StandardErrorPath</key><string>$HOME/Library/Logs/gamer-arcade-agent.log</string>
  <key>StandardOutPath</key><string>$HOME/Library/Logs/gamer-arcade-agent.log</string>
</dict></plist>
PLIST
launchctl bootout "gui/$(id -u)/com.gamer.arcade-agent" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$plist"
