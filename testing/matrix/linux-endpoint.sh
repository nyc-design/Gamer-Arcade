# Inserted only into the guarded Spot trial, after verification of the image and agent bundle.
stage=endpoint-install
apt-get -qy --no-install-recommends install systemd-container
useradd --create-home --shell /bin/bash arcade-test
account=$(id -u arcade-test)
unit=gamer-linux@$account.service
runtime=/run/gamer-linux-$account
config=/etc/gamer-linux/$account
installation=/var/lib/gamer-linux/$account
install -d -m 755 /usr/lib/gamer-linux "$config" "$installation"
install -d -o arcade-test -g arcade-test -m 700 /home/arcade-test/state
for entry in 'endpoint.py:@endpoint.py@' 'gamer-linux@.service:@gamer-linux@.service@' 'boot.py:@boot.py@' 'shutdown.py:@shutdown.py@'; do
    printf '%s' "${entry#*:}" | base64 -d | gzip -d >"/usr/lib/gamer-linux/${entry%%:*}"
done
install -m 644 desktop/usr/cage-session.sh /usr/lib/gamer-linux/
install -m 644 /usr/lib/gamer-linux/gamer-linux@.service /etc/systemd/system/
tar xf endpoint.tar
install -m 755 agent integration /usr/lib/gamer-linux/
install -m 755 punktfunk-probe desktop/usr/bin/
printf '%s' 'TEXEL_DATA' | base64 -d | gzip -d >desktop/usr/texel_views.py
printf '%s' 'PIXELS_DATA' | base64 -d | gzip -d >desktop/usr/bin/vulkan-pixels
sha256sum -c <<'PIXEL_HASHES'
TEXEL_SHA256  desktop/usr/texel_views.py
PIXELS_SHA256  desktop/usr/bin/vulkan-pixels
PIXEL_HASHES
chmod 755 desktop/usr/bin/vulkan-pixels
cp -a desktop/usr "$installation/desktop"
# Only the matched vendor libraries and device list from the existing adapter enter the instance.
python3 -I - "$installation/desktop" "$config" <<'ADAPTER_SETUP'
import json, pathlib, shutil, sys
folder, config = map(pathlib.Path, sys.argv[1:])
options = pathlib.Path('options').read_bytes().decode().split('\0')
nodes = []
for index, option in enumerate(options):
    if option == '--dev-bind':
        nodes.append(options[index + 1])
    if option == '--ro-bind':
        shutil.copyfile(options[index + 1], folder / 'lib' / pathlib.Path(options[index + 2]).name)
(config / 'host.json').write_text(json.dumps(dict(uid_base=524288, nbd=0, image_version='gamer-image-27',
    sha256='IMAGE_SHA256', devices=nodes, management_subnet='169.254.41.0/30')))
ADAPTER_SETUP
printf '%s\n' 'VK_DRIVER_FILES=/run/desktop/lib/nvidia_icd.json' \
    '__EGL_VENDOR_LIBRARY_FILENAMES=/run/desktop/lib/10_nvidia.json' 'GBM_BACKENDS_PATH=/run/desktop/lib' \
    '__EGL_EXTERNAL_PLATFORM_CONFIG_DIRS=/run/desktop/share/egl/egl_external_platform.d' \
    'PUNKTFUNK_ENCODER=nvenc' >"$installation/desktop/graphics.env"
umount /mnt
qemu-nbd --disconnect /dev/nbd0
mv /tmp/root.qcow2 "$installation/rootfs.qcow2"
chmod 600 "$installation/rootfs.qcow2"
cd /usr/lib/gamer-linux
state=/home/arcade-test/state
as_agent=(runuser -u arcade-test -- env "GAMER_STATE_DIR=$state" "GAMER_TEST_ENDPOINT=$state/environment.json" GAMER_ARCADE_AGENT_BIN=/usr/lib/gamer-linux/agent)
"${as_agent[@]}" ssh-keygen -q -t ed25519 -N '' -f "$state/linux-key"
install -m 644 "$state/linux-key.pub" "$config/client.pub"
# This account can operate only its own preconfigured unit in the disposable VM.
test -d /etc/polkit-1/rules.d
printf '%s\n' 'polkit.addRule(function(action, subject) {' \
    '  if (action.id === "org.freedesktop.systemd1.manage-units" && subject.user === "arcade-test" &&' \
    "      action.lookup('unit') === '$unit' && ['start','stop'].indexOf(action.lookup('verb')) >= 0) return polkit.Result.YES;" \
    '});' >/etc/polkit-1/rules.d/40-gamer-linux.rules
systemctl daemon-reload
systemctl restart polkit
trap 'finish; systemctl stop "$unit" || true' EXIT
for phase in save restore; do
    stage=endpoint-boot
    # Keep only fixed diagnostics from the disposable guest. Never export SSH or pairing output.
    (
        for attempt in {1..95}; do
            if [[ -f $runtime/endpoint.json ]]; then
                instance=$(systemctl show "$unit" -p InvocationID --value)
                sleep 18
                "${as_agent[@]}" ssh -F /dev/null -S none -i "$state/linux-key" -o IdentitiesOnly=yes -o BatchMode=yes \
                    -o StrictHostKeyChecking=yes -o "UserKnownHostsFile=$runtime/hosts-$instance" -o GlobalKnownHostsFile=/dev/null \
                    gamer@169.254.41.2 'systemctl status user@1000.service user-runtime-dir@1000.service; systemctl --user status punktfunk-host.service; journalctl -b -u user@1000.service -u user-runtime-dir@1000.service -n 14 --no-pager; journalctl --user-unit=punktfunk-host.service -b -n 60 --no-pager' >status.log 2>&1 || true
                break
            fi
            sleep 1
        done
    ) &
    observer=$!
    if ! "${as_agent[@]}" python3 boot.py >boot.log 2>&1; then
        kill "$observer" 2>/dev/null || true
        if [[ -f status.log ]]; then
            grep -Ei 'failed|error|not found|denied|invalid|permitted|unavailable|cannot|could not|=pass|active:|no entries|no such|exit.code|missing|no devices|usage:|read-only|native|dri|blocked' status.log | grep -Eiv 'credential|secret|ssh-ed25519|password|token|pin |://|\[.*--' | cut -c1-180 | tail -20 | while read -r line; do echo "GAMER_P01 gamer $line" >&3; done || true
        fi
        grep -oE 'Could not (start|show|stop)|Linux readiness failed: [A-Za-z ]+|Linux service|Linux endpoint|Untrusted Linux|Linux instance|Register the Linux|Traceback' boot.log | head -3 | while read -r line; do echo "GAMER_P01 gamer $line" >&3; done || true
        journalctl -u "$unit" -b -o cat --no-pager | grep -Ei 'failed|error|denied|invalid|not supported|not found|not permitted|unknown|cannot|could not|read-only|traceback|exit code' | grep -Eiv 'credential|host.key|secret|ssh-ed25519|password|token|pin |://|\[.*--' | cut -c1-170 | tail -18 | while read -r line; do echo "GAMER_P01 gamer $line" >&3; done || true
        exit 1
    fi
    kill "$observer" 2>/dev/null || true
    stage=endpoint-agent
    if ! "${as_agent[@]}" ./integration --ignored --exact environment_commands_run_as_real_systemd_units >agent.log 2>&1; then
        grep -Eo 'panicked at [^ ]+|timed out waiting for [a-z ]+|inactive endpoint|Connection refused|Permission denied|Host key verification failed|not found|No such file|lost|refused|exited|cancelled|not-found|loaded|[Ll]eft: [a-zA-Z0-9]+|[Rr]ight: [a-zA-Z0-9]+' agent.log | head -8 | while read -r line; do echo "GAMER_P01 gamer $line" >&3; done || true
        exit 1
    fi
    grep -q '1 passed' agent.log
    echo 'GAMER_P01 gamer agent=pass' >&3
    stage=endpoint-client
    instance=$(systemctl show "$unit" -p InvocationID --value)
    status=0
    "${as_agent[@]}" ssh -F /dev/null -S none -i "$state/linux-key" -o IdentitiesOnly=yes -o BatchMode=yes \
        -o StrictHostKeyChecking=yes -o "UserKnownHostsFile=$runtime/hosts-$instance" -o GlobalKnownHostsFile=/dev/null \
        gamer@169.254.41.2 "systemd-run --user --wait --pipe --setenv=GAMER_MANAGED_TEST=1 --setenv=GAMER_TRIAL=$phase bash /run/desktop/client.sh" >client.log 2>&1 || status=$?
    grep -E '^(opengl|vulkan|client|input|audio|decode|save|restore)=pass$|^trial [a-zA-Z0-9= ._-]+$' client.log | while read -r line; do echo "GAMER_P01 gamer $line" >&3; done || true
    if (( status )); then
        grep -Eio 'permission denied|no such file|unit failed|failed to connect|not found|no accelerated renderer|unexpected renderer|could not|no entries|activation failed|invalid argument|not permitted|no decoded player movement' client.log | sort -u | head -8 | while read -r line; do echo "GAMER_P01 gamer $line" >&3; done || true
    fi
    echo "GAMER_P01 gamer desktop exit=$status" >&3
    test "$status" = 0
    stage=endpoint-stop
    "${as_agent[@]}" python3 shutdown.py
    test ! -e "$state/environment.json" && test ! -e "$runtime" && test ! -e "/sys/class/net/ga$account" || exit 1
    test "$(< /sys/block/nbd0/size)" = 0
    if systemctl is-active --quiet "$unit"; then exit 1; fi
done
echo 'GAMER_P01 gamer teardown=pass' >&3
stage=complete
trap finish EXIT
exit 0
