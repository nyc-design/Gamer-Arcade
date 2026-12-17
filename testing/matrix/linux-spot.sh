#!/bin/bash
# Run only as the startup script on a disposable Ubuntu test VM. Nothing from a session is uploaded.
set -euo pipefail
exec 3>/dev/ttyS0
stage=cloud-init
trap 'echo "GAMER_P01 finished=$? stage=$stage line=$LINENO" >&3' EXIT
exec >/var/log/gamer-p01.log 2>&1
export DEBIAN_FRONTEND=noninteractive
timeout 120 cloud-init status --wait || test "$?" = 2
echo "GAMER_P01 kernel=$(uname -r)" >&3
stage=update
apt-get -q update
stage=packages
apt-get -qy -o DPkg::Lock::Timeout=120 --no-install-recommends install "linux-modules-nvidia-580-server-$(uname -r)" \
    nvidia-utils-580-server libnvidia-gl-580-server libnvidia-encode-580-server \
    vulkan-tools libvulkan1 libegl1 mesa-utils vainfo bubblewrap qemu-utils curl
stage=driver
modprobe nvidia_drm modeset=1
nvidia-smi --query-gpu=name,driver_version --format=csv,noheader | tee /tmp/gpu
if ! grep -q 'T4,' /tmp/gpu; then exit 1; fi
echo "GAMER_P01 hardware=$(head -1 /tmp/gpu)" >&3

# Expose only GPU devices, not the host driver libraries or its Vulkan driver manifests.
devices=()
for node in /dev/dri /dev/nvidia[0-9]* /dev/nvidiactl /dev/nvidia-modeset /dev/nvidia-uvm; do
    if [[ -e $node ]]; then devices+=(--dev-bind "$node" "$node"); fi
done
for lane in native gamer; do
    root=/
    if [[ $lane == gamer ]]; then
        stage=image
        curl --fail --silent --show-error --location --max-time 300 'IMAGE_URL' -o /tmp/root.qcow2
        echo 'IMAGE_SHA256  /tmp/root.qcow2' | sha256sum --check
        stage=mount
        modprobe nbd
        qemu-nbd --read-only --format=qcow2 --connect=/dev/nbd0 /tmp/root.qcow2
        root=/mnt
        mount -t ext4 -o ro,noload /dev/nbd0 "$root"
        grep -Fx gamer-image-21 "$root/etc/gamer-image-version"
    fi
    stage=$lane
    # Use the same kernel and read-only filesystem policy in both lanes. Neither lane has a network or display.
    timeout 90 bwrap --unshare-all --die-with-parent --ro-bind "$root" / --proc /proc --ro-bind /sys /sys \
        --dev /dev "${devices[@]}" --tmpfs /run --tmpfs /tmp --chdir /tmp --clearenv \
        --setenv PATH /usr/bin:/bin --setenv HOME /tmp --setenv XDG_RUNTIME_DIR /run/test \
        /bin/bash -s -- "$lane" <<'CHECK' | while read -r result; do echo "GAMER_P01 $lane $result" >&3; done
set -eu
mkdir -m 700 /run/test
for tool in vulkaninfo eglinfo vainfo; do
    if ! command -v "$tool" >/dev/null; then echo "$tool=missing"; continue; fi
    case $tool in
        vulkaninfo) arguments=(--summary); pattern='deviceName|driverName|driverInfo' ;;
        eglinfo) arguments=(-B); pattern='EGL vendor string|OpenGL core profile renderer' ;;
        vainfo) arguments=(--display drm); pattern='Driver version|VAProfileHEVC.*EncSlice' ;;
    esac
    status=0
    timeout 25 "$tool" "${arguments[@]}" >/tmp/result 2>&1 || status=$?
    echo "$tool exit=$status"
    grep -E "$pattern" /tmp/result | sort -u | head -10 || true
done
CHECK
done
stage=cleanup
umount /mnt
qemu-nbd --disconnect /dev/nbd0
stage=complete
trap - EXIT
echo 'GAMER_P01 finished=0 stage=complete' >&3
