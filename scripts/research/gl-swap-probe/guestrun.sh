#!/bin/bash
# Runs inside the guest as root: builds the swap probe and runs both emulators with it.
cd /tmp
command -v gcc >/dev/null || pacman -Sy --noconfirm --needed gcc >/dev/null 2>&1
command -v mgba-qt >/dev/null || pacman -Sy --noconfirm --needed mgba-qt >/dev/null 2>&1
gcc -shared -fPIC -O2 -o /tmp/swapprobe.so /tmp/swapprobe.c -ldl || exit 1
chmod 755 /tmp/swapprobe.so /tmp/emu/*.appimage /tmp/emu/*.AppImage 2>/dev/null
mkdir -p /home/gamer/.config/melonDS
printf '[Screen]\nUseGL = true\n' > /home/gamer/.config/melonDS/melonDS.toml
chown -R gamer: /home/gamer/.config/melonDS
cat > /tmp/one.sh <<'EOF'
#!/bin/bash
export XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-1 DISPLAY=:0
export HYPRLAND_INSTANCE_SIGNATURE=$(ls -t $XDG_RUNTIME_DIR/hypr | head -1)
export APPIMAGE_EXTRACT_AND_RUN=1
name=$1; shift
rm -f /tmp/swapprobe.*.log
LD_PRELOAD=/tmp/swapprobe.so $EXTRA "$@" >/tmp/$name.out 2>&1 &
sleep ${WAIT:-12}
hyprctl clients | grep -E 'class:|title:|size:|xwayland:' | head -12
grim /tmp/$name.png
kill %1; pkill -u gamer -f '[a]ppimage_extracted'; pkill -u gamer -x mgba-qt
sleep 1
echo "--- logs for $name"; cat /tmp/swapprobe.*.log 2>/dev/null | head -12
echo "--- output"; sort /tmp/$name.out | uniq -c | sort -rn | head -8
EOF
chmod 755 /tmp/one.sh
runuser -u gamer -- env QT_QPA_PLATFORM=xcb /tmp/one.sh melonds /tmp/emu/melonDS-aarch64.AppImage /tmp/emu/argvTest.nds
runuser -u gamer -- env QT_QPA_PLATFORM=xcb /tmp/one.sh mgba-x11 mgba-qt /tmp/emu/240pee_mb.gba
runuser -u gamer -- env QT_QPA_PLATFORM=wayland /tmp/one.sh mgba-wayland mgba-qt /tmp/emu/240pee_mb.gba
