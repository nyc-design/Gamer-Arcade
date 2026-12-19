#!/bin/bash
# Run only as the startup script on a disposable Ubuntu test VM. Nothing from a session is uploaded.
set -euo pipefail
exec 3>/dev/ttyS0
stage=cloud-init
# Count all non-loopback traffic, including download acknowledgments, before reporting completion.
finish() {
    local status=$?
    awk '$1 ~ /:$/ && $1 != "lo:" {total += $10} END {printf "GAMER_P01 sent_bytes=%.0f\n", total}' /proc/net/dev >&3 || true
    echo "GAMER_P01 finished=$status stage=$stage" >&3
}
trap finish EXIT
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

stage=payload
payload=$(mktemp -d)
cd "$payload"
printf '%s' 'ADAPTER_DATA' | base64 -d | gzip -d > nvidia.py
echo 'ADAPTER_SHA256  nvidia.py' | sha256sum -c -
trial=TRIAL_MODE
lanes=(gamer)
if [[ $trial == pixels ]]; then
    lanes=(native gamer)
    printf '%s' 'TEXEL_DATA' | base64 -d | gzip -d > texel_views.py
    printf '%s' 'PIXELS_DATA' | base64 -d | gzip -d > vulkan-pixels
    sha256sum -c <<'HASHES'
TEXEL_SHA256  texel_views.py
PIXELS_SHA256  vulkan-pixels
HASHES
    chmod 755 vulkan-pixels
fi
for lane in "${lanes[@]}"; do
    root=/
    devices=(--setenv __EGL_VENDOR_LIBRARY_FILENAMES /usr/share/glvnd/egl_vendor.d/10_nvidia.json)
    for node in /dev/dri /dev/nvidia[0-9]* /dev/nvidiactl /dev/nvidia-modeset /dev/nvidia-uvm; do
        if [[ -e $node ]]; then devices+=(--dev-bind "$node" "$node"); fi
    done
    if [[ $lane == gamer ]]; then
        stage=image
        curl --fail --silent --show-error --location --max-time 300 'IMAGE_URL' -o /tmp/root.qcow2
        echo 'IMAGE_SHA256  /tmp/root.qcow2' | sha256sum --check
        stage=mount
        modprobe nbd
        qemu-nbd --read-only --format=qcow2 --connect=/dev/nbd0 /tmp/root.qcow2
        root=/mnt
        # Wait for the kernel to publish the attached disk before asking ext4 to mount it.
        for attempt in {1..100}; do
            if (( $(< /sys/block/nbd0/size) > 0 )); then break; fi
            sleep 0.1
        done
        udevadm settle --timeout=15
        if ! mount -t ext4 -o ro,noload /dev/nbd0 "$root" 2>mount-error; then
            echo "GAMER_P01 gamer mount failed: $(head -1 mount-error)" >&3
            exit 1
        fi
        grep -Fx gamer-image-21 "$root/etc/gamer-image-version"
        stage=adapter
        if [[ $trial == cage ]]; then modprobe nvidia_uvm; fi
        python3 -I nvidia.py > options 2> reason || { echo "GAMER_P01 gamer $(tail -1 reason)" >&3; exit 1; }
        mapfile -d '' -t devices < options
        test "${#devices[@]}" -gt 0
    fi
    if [[ $trial == cage ]]; then break; fi
    stage=$lane
    # Use the same kernel and read-only filesystem policy in both lanes. Neither lane has a network or display.
    timeout 150 bwrap --unshare-all --die-with-parent --ro-bind "$root" / --proc /proc --ro-bind /sys /sys \
        --dev /dev --tmpfs /run --tmpfs /tmp --chdir /tmp --clearenv "${devices[@]}" \
        --ro-bind "$payload/texel_views.py" /run/texel_views.py --ro-bind "$payload/vulkan-pixels" /run/vulkan-pixels \
        --setenv PATH /usr/bin:/bin --setenv HOME /tmp --setenv XDG_RUNTIME_DIR /run/test \
        /bin/bash -s -- "$lane" <<'CHECK' | while read -r result; do echo "GAMER_P01 $lane $result" >&3; done
set -eu
mkdir -m 700 /run/test
for probe in texel pixels; do
    status=0
    command=(python3 -I /run/texel_views.py --device)
    if [[ $probe == pixels ]]; then command=(/run/vulkan-pixels); fi
    timeout 25 "${command[@]}" >/tmp/result 2>&1 || status=$?
    echo "$probe exit=$status"
    tail -6 /tmp/result
    if [[ $status != 0 ]]; then
        LD_DEBUG=libs timeout 8 "${command[@]}" >/tmp/loader 2>&1 || true
        grep -E 'find library=.*(nvidia|cuda)|error:|not found' /tmp/loader | tail -8 || true
    fi
done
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
# DESKTOP_TRIAL
stage=cleanup
umount /mnt
qemu-nbd --disconnect /dev/nbd0
stage=complete
