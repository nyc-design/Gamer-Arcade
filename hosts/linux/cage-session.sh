#!/bin/bash
# Run inside a fresh image namespace, never in a host login session.
set -euo pipefail
umask 077
bus=(dbus-run-session --)
if [[ ${1:-} == --systemd ]]; then
    shift
    test -f /run/systemd/container && grep -qx systemd-nspawn /run/systemd/container || exit 1
    test -S /run/user/1000/bus
    bus=()
    export GAMER_MANAGED_DESKTOP=1
elif [[ -n ${DBUS_SESSION_BUS_ADDRESS:-} ]]; then
    exit 1
fi
if [[ $EUID != 1000 || -w /usr || -n ${WAYLAND_DISPLAY:-}${DISPLAY:-} ]]; then
    echo 'Expected the isolated gamer account, a read-only image and no existing desktop.' >&2
    exit 1
fi
if [[ $# == 0 || $HOME != /home/gamer || $XDG_RUNTIME_DIR != /run/user/1000 ]]; then
    echo 'Provide a session command and private gamer home and runtime directories.' >&2
    exit 1
fi
mkdir -p -m 700 "$XDG_RUNTIME_DIR" "$HOME/.cache" "$HOME/.local"
render_nodes=(/dev/dri/renderD*)
if [[ ${#render_nodes[@]} != 1 || ! -c ${render_nodes[0]} ]]; then
    echo 'The isolated session requires exactly one GPU render node.' >&2
    exit 1
fi
/usr/lib/gamer/gamer-opengl-driver --native
echo 'native-sharing=pass'
export WLR_BACKENDS=headless WLR_RENDERER=gles2 WLR_HEADLESS_OUTPUTS=1
export WLR_RENDER_DRM_DEVICE=${render_nodes[0]}
export XDG_CURRENT_DESKTOP=Hyprland XDG_SESSION_TYPE=wayland
# Cage watches a pipe held by its immediate child. Do not let desktop services inherit the write end.
exec "${bus[@]}" cage -- python3 -c '
import subprocess, sys
sys.exit(subprocess.call(["bash", "-s", "--", *sys.argv[1:]], close_fds=True))' "$@" <<'NESTED'
set -euo pipefail
test -S "$XDG_RUNTIME_DIR/$WAYLAND_DISPLAY"
echo 'cage=pass'
unset DISPLAY WLR_BACKENDS WLR_RENDERER WLR_HEADLESS_OUTPUTS WLR_RENDER_DRM_DEVICE
trap 'jobs -pr | xargs -r kill 2>/dev/null || true' EXIT
if [[ ! ${GAMER_MANAGED_DESKTOP:-} ]]; then
    pipewire &
    wireplumber &
    pipewire-pulse &
fi
Hyprland &
compositor=$!
for attempt in {1..100}; do
    kill -0 "$compositor"
    # Never hand the application Cage's parent socket or a different compositor's instance.
    # Hyprctl 0.57.2 returns a lone closing bracket before the first instance registers.
    if compgen -G "$XDG_RUNTIME_DIR/hypr/*/.socket.sock" >/dev/null &&
       read -r instance socket < <(hyprctl -j instances | python3 -c '
import json, sys
for row in json.load(sys.stdin):
    if row["pid"] == int(sys.argv[1]):
        print(row["instance"], row["wl_socket"])' "$compositor"); then
        if HYPRLAND_INSTANCE_SIGNATURE=$instance hyprctl -j monitors | grep -q '"width"'; then break; fi
    fi
    sleep 0.2
done
if [[ -z ${instance:-} || -z ${socket:-} || $socket == "$WAYLAND_DISPLAY" || ! -S $XDG_RUNTIME_DIR/$socket ]]; then
    echo 'Hyprland did not create a separate Wayland display.' >&2
    exit 1
fi
export HYPRLAND_INSTANCE_SIGNATURE=$instance WAYLAND_DISPLAY=$socket
hyprctl -j monitors | python3 -c 'import json,sys; sys.exit(not any(m["width"] > 0 for m in json.load(sys.stdin)))'
echo 'hyprland=pass'
pw-cli info 0 >/dev/null
echo 'pipewire=pass'
# Pin Hyprland so Punktfunk extends the private display instead of disabling and restoring it during capture.
export PUNKTFUNK_COMPOSITOR=hyprland PUNKTFUNK_ZEROCOPY=1 PUNKTFUNK_DIRECT_CAPTURE=1
punktfunk-host probe-compositor
if [[ ${GAMER_MANAGED_DESKTOP:-} ]]; then
    systemctl --user import-environment WAYLAND_DISPLAY HYPRLAND_INSTANCE_SIGNATURE XDG_CURRENT_DESKTOP XDG_SESSION_TYPE \
        LD_LIBRARY_PATH VK_DRIVER_FILES __EGL_VENDOR_LIBRARY_FILENAMES GBM_BACKENDS_PATH __EGL_EXTERNAL_PLATFORM_CONFIG_DIRS
fi
echo 'desktop=pass'
"$@" </dev/null
NESTED
