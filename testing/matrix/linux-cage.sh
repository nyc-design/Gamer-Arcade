#!/bin/bash
# Inserted before unmount in linux-spot.sh only for the disposable T4 desktop trial.
set -euo pipefail
stage=desktop-packages
apt-get -qy --no-install-recommends install libnvidia-extra-580-server libnvidia-decode-580-server zstd
mkdir desktop
while read -r digest package; do
    archive=$package-x86_64.pkg.tar.zst
    curl -fsSL --max-time 30 "https://geo.mirror.pkgbuild.com/extra/os/x86_64/$archive" -o "$archive"
    echo "$digest  $archive" | sha256sum -c -
    # Arch includes the epoch in names such as egl-wayland-4:1.1.24. GNU tar otherwise treats the prefix as a host.
    tar --force-local --zstd --no-same-owner -xf "$archive" -C desktop usr
done <<'PACKAGES'
1858af1dc5240f1c54063558de8854c55158249da692890d698971fb3b5d29d0 wlroots0.20-0.20.3-1
59cf08c21500673a14287b83b89b6db5389134cc24c97d9222c7cddefa639ccf libliftoff-0.5.0-1
a05b572db0397e79e757d8177fd015016e78c7afc7f9c2e3631bc61ca38479e9 egl-gbm-1.1.4-1
9d5b5afd7d6563c15903ea69f42dba989c46d2c16343c7990f022b3be9d6b046 egl-wayland-4:1.1.24-1
PACKAGES

mkdir -p desktop/usr/bin
printf '%s' 'CAGE_DATA' | base64 -d | gzip -d >desktop/usr/bin/cage
echo 'CAGE_SHA256  desktop/usr/bin/cage' | sha256sum -c -
chmod 755 desktop/usr/bin/cage
echo 'GAMER_P01 gamer cage-build=bb90d095' >&3
printf '%s' 'SESSION_DATA' | base64 -d >desktop/usr/cage-session.sh
echo 'SESSION_SHA256  desktop/usr/cage-session.sh' | sha256sum -c -

client_parts=CLIENT_PARTS
phases=(spike)
if (( client_parts )); then
    stage=client-transfer
    # The isolated desktop never has network access to the VM metadata server.
    for ((part=0; part<client_parts; part++)); do
        for attempt in {1..60}; do
            if (( attempt % 10 == 1 )); then echo "GAMER_P01 gamer request=$part" >&3; fi
            chunk=$(curl -fs --max-time 3 -H 'Metadata-Flavor: Google' \
                http://169.254.169.254/computeMetadata/v1/instance/attributes/gamer-probe) || chunk=''
            if [[ $chunk == "$part:"* ]]; then break; fi
            sleep 1
        done
        [[ $chunk == "$part:"* ]] || exit 1
        printf '%s' "${chunk#*:}" >>probe.b64
    done
    base64 -d probe.b64 | xz -d >desktop/usr/bin/punktfunk-probe
    printf '%s' 'CLIENT_DATA' | base64 -d >desktop/usr/client.sh
    printf '%s' 'GAME_DATA' | base64 -d >desktop/usr/game.py
    sha256sum -c <<'CHECKSUMS'
PROBE_SHA256  desktop/usr/bin/punktfunk-probe
CLIENT_SHA256  desktop/usr/client.sh
GAME_SHA256  desktop/usr/game.py
CHECKSUMS
    chmod 755 desktop/usr/bin/punktfunk-probe
    install -d -m 700 -o 1000 -g 1000 saves
    phases=(save restore)
fi
stage=desktop-driver
version=$(< /sys/module/nvidia/version)
# The vendor allocator is separate from Ubuntu's graphics package. Never mount the host loader.
# Ubuntu's encode library links to libnvcuvid.so.1 even for an encode-only session.
for library in libnvidia-allocator libnvidia-encode libnvcuvid libcuda libnvidia-ml; do
    source=/usr/lib/x86_64-linux-gnu/$library.so.$version
    test "$(realpath -e "$source")" = "$source"
    install -m 644 "$source" "desktop/usr/lib/$library.so.1"
done
ln -s libnvidia-allocator.so.1 desktop/usr/lib/nvidia-drm_gbm.so
render=(/dev/dri/renderD*)
test "${#render[@]}" = 1 && test -c "${render[0]}" || exit 1
chmod 755 "$payload"
# ENDPOINT_TRIAL
for phase in "${phases[@]}"; do
if [[ $phase != spike ]]; then
    storage=(--bind "$payload/saves" /run/saves --setenv GAMER_TRIAL "$phase")
else
    storage=()
fi
systemd-id128 new >machine-id
stage=desktop-namespace
# Ubuntu restricts unprivileged namespace creation. Prepare the mapping in the VM, without changing host policy.
unshare --user -- sleep 120 &
keeper=$!
for attempt in {1..100}; do
    if [[ -e /proc/$keeper/ns/user && ! /proc/$keeper/ns/user -ef /proc/self/ns/user ]]; then break; fi
    sleep 0.05
done
[[ -e /proc/$keeper/ns/user && ! /proc/$keeper/ns/user -ef /proc/self/ns/user ]] || exit 1
# The kernel accepts only one write per map. Bash's printf can flush after the first newline.
for map in uid_map gid_map; do
    /usr/bin/printf '0 0 1\n1000 1000 1\n' >"/proc/$keeper/$map"
done
exec 9<"/proc/$keeper/ns/user"
kill "$keeper"
wait "$keeper" || true
stage=desktop
# Bubblewrap creates implicit device directories as root with mode 0700. Allow traversal without changing device permissions.
# Only the trusted setup process can change identity. Drop to the mapped gamer account before any graphics code runs.
status=0
timeout -k 5 100 setpriv --groups="$(stat -c %g "${render[0]}"),$(getent group video | cut -d: -f3)" --no-new-privs \
    bwrap --userns 9 --unshare-pid --unshare-ipc --unshare-net --unshare-uts --die-with-parent --new-session \
    --cap-drop ALL --cap-add CAP_SETUID --cap-add CAP_SETGID --ro-bind "$root" / --proc /proc --ro-bind /sys /sys \
    --dev /dev --perms 0755 --dir /dev/dri --perms 1777 --tmpfs /dev/shm \
    --tmpfs /run --perms 1777 --tmpfs /tmp \
    --perms 1777 --tmpfs /home/gamer --chdir /home/gamer \
    --perms 1777 --dir /run/user --perms 1777 --dir /run/gamer --clearenv "${devices[@]}" \
    "${storage[@]}" --ro-bind "$payload/machine-id" /etc/machine-id --ro-bind "$payload/desktop/usr" /run/desktop \
    --perms 1777 --dir /home/gamer/.config --ro-bind "$root/home/gamer/.config/hypr" /home/gamer/.config/hypr \
    --setenv PATH /run/desktop/bin:/usr/bin --setenv HOME /home/gamer --setenv USER gamer --setenv XDG_RUNTIME_DIR /run/user/1000 \
    --setenv LD_LIBRARY_PATH /run/gamer/host-gpu:/run/desktop/lib --setenv GBM_BACKENDS_PATH /run/desktop/lib \
    --setenv __EGL_EXTERNAL_PLATFORM_CONFIG_DIRS /run/desktop/share/egl/egl_external_platform.d \
    /usr/bin/setpriv --reuid=1000 --regid=1000 --keep-groups --no-new-privs /bin/bash -s >desktop.log 2>&1 <<'SESSION' || status=$?
set -euo pipefail
umask 077
grep -Eq '^\s*1000\s+1000\s+1\s*$' /proc/self/uid_map
grep -Eq '^NoNewPrivs:\s+1$' /proc/self/status
if grep -Eq '^Cap(Eff|Prm|Amb):\s+.*[1-9a-f]' /proc/self/status; then exit 1; fi
test "$(id -u)" = 1000 && test ! -w /usr || exit 1
test -w /dev/shm || exit 1
echo 'isolation=pass'
test -x /dev/dri && test -r /dev/dri && test -r /dev/dri/renderD* && test -w /dev/dri/renderD* || {
    ls -ldn /dev/dri /dev/dri/*
    exit 1
}
python3 -c 'import ctypes; ctypes.CDLL("libnvidia-encode.so.1")'
if [[ -n ${GAMER_TRIAL:-} ]]; then
    exec bash /run/desktop/cage-session.sh bash /run/desktop/client.sh
fi
# Launch the workload on the streamed workspace, not the private parent display.
read -r -d '' capture <<'CAPTURE' || true
export PUNKTFUNK_ENCODER=nvenc
trap 'jobs -pr | xargs -r kill 2>/dev/null || true' EXIT
timeout -k 3 30 punktfunk-host spike --source virtual --codec h265 --fps 30 --seconds 8 \
    --width 1280 --height 720 --out /tmp/cage.hevc >/tmp/spike.log 2>&1 &
stream=$!
for attempt in {1..150}; do
    kill -0 "$stream" 2>/dev/null || break
    if hyprctl -j monitors | python3 -c 'import json, sys; sys.exit(not any(
        monitor["name"] == "PF-0" and monitor["focused"] and (monitor["width"], monitor["height"]) == (1280, 720)
        for monitor in json.load(sys.stdin)))'; then
        vkcube --wsi wayland &
        cube=$!
        for check in {1..50}; do
            kill -0 "$cube" || exit 1
            if hyprctl -j clients | python3 -c 'import json,sys; sys.exit(not any(
                client["pid"] == int(sys.argv[1]) and client["mapped"] and not client["hidden"]
                for client in json.load(sys.stdin)))' "$cube"; then
                echo 'workload=pass'
                break
            fi
            sleep 0.1
        done
        break
    fi
    sleep 0.05
done
status=0
wait "$stream" || status=$?
grep -Ei 'capture|loopback|NVENC|zero.copy|encoder|error|fail|reload|software|spike' /tmp/spike.log || true
if ((status != 0)); then
    grep -Ei 'constraint|invalid buffer|invalid format|config reload|PF-0' "$XDG_RUNTIME_DIR/hypr/$HYPRLAND_INSTANCE_SIGNATURE/hyprland.log" | tail -15 || true
    exit "$status"
fi
test -n "${cube:-}" && kill -0 "$cube" || exit 1
test -s /tmp/cage.hevc
grep -q 'capturing the compositor output directly' /tmp/spike.log
grep -q 'NVENC CUDA session ready' /tmp/spike.log
grep -q 'punktfunk-core loopback:' /tmp/spike.log
echo spike=pass
CAPTURE
exec bash /run/desktop/cage-session.sh bash -euc "$capture"
SESSION
# Compare the mapped namespace, not the numeric UID shared with the VM's default account.
# Allow the kernel to finish releasing the last process after bubblewrap returns.
for attempt in {1..50}; do
    survivor=''
    for namespace in /proc/[0-9]*/ns/user; do
        if [[ $namespace -ef /proc/self/fd/9 ]]; then
            survivor=${namespace%/ns/user}
            break
        fi
    done
    if [[ ! $survivor ]]; then break; fi
    sleep 0.1
done
if [[ $survivor ]]; then
    echo "GAMER_P01 gamer teardown=failed process=$(head -c 16 "$survivor/comm")" >&3
    status=1
fi
exec 9<&-
{
    grep -E '^(isolation|native-sharing|cage|hyprland|pipewire|desktop|workload|spike|client|input|audio|decode|save|restore)=pass$' desktop.log || true
    if [[ $phase != spike ]]; then
        grep -E '^trial [a-zA-Z0-9= ._-]+$' desktop.log || true
        grep -Eo 'libSDL3[^: ]*|SDL video unavailable|No accelerated renderer|Unexpected renderer|Unknown decoder|Unknown output format|Cannot load lib[a-z0-9.-]+|No device available|Connection refused|Permission denied|Invalid saved progress' desktop.log | sort -u || true
    else
    grep -Ei 'bwrap:|setpriv:|error|fail|nvidia|nvenc|dma-buf|renderer|not found|permission|not permitted|cannot|denied|GBM|EGL|Traceback|Hyprland.*(exit|crash)|aquamarine|\[AQ\]|spike|encoder|zero.copy|loopback|capture|constraint|PF-0|reload' desktop.log | grep -Ev 'rtkit|bluez|system.bus|mod.rt' | tail -35 || true
    if (( status != 0 )); then tail -12 desktop.log; fi
    fi
} | cut -c1-200 | while read -r line; do
    echo "GAMER_P01 gamer $line" >&3
done || true
echo "GAMER_P01 gamer desktop exit=$status" >&3
if (( status != 0 )); then break; fi
done
if [[ $phase == restore && $status == 0 ]]; then echo 'GAMER_P01 gamer teardown=pass' >&3; fi
