#!/bin/bash
# Runs inside the guest as root: builds the swap probe and runs both emulators with it.
cd /tmp
command -v gcc >/dev/null || pacman -Sy --noconfirm --needed gcc >/dev/null 2>&1
gcc -shared -fPIC -O2 -o /tmp/swapprobe.so /tmp/swapprobe.c -ldl || exit 1
chmod 755 /tmp/swapprobe.so /tmp/emu/* 2>/dev/null
cat > /tmp/one.sh <<'EOF'
#!/bin/bash
export XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-1 DISPLAY=:0
export HYPRLAND_INSTANCE_SIGNATURE=$(ls -t $XDG_RUNTIME_DIR/hypr | head -1)
export APPIMAGE_EXTRACT_AND_RUN=1 QT_QPA_PLATFORM=xcb
name=$1; shift
rm -f /tmp/swapprobe.*.log
LD_PRELOAD=/tmp/swapprobe.so "$@" >/tmp/$name.out 2>&1 &
sleep 14
hyprctl clients | grep -E 'class:|title:|size:' | head -12
grim /tmp/$name.png
pkill -f AppRun; pkill -f mgba; pkill -f melonDS; pkill -f appimage
sleep 1
echo "--- logs for $name"; tail -n +1 /tmp/swapprobe.*.log 2>/dev/null | head -30
echo "--- stderr"; tail -5 /tmp/$name.out
EOF
chmod 755 /tmp/one.sh
runuser -u gamer -- /tmp/one.sh mgba /tmp/emu/mGBA-0.10.5-appimage-arm64.appimage /tmp/emu/240pee_mb.gba
runuser -u gamer -- /tmp/one.sh melonds /tmp/emu/melonDS-aarch64.AppImage /tmp/emu/argvTest.nds
