#!/bin/bash
# Run only inside the trial's private network and desktop. Never forward pairing output to serial.
set -euo pipefail
umask 077
trap 'jobs -pr | xargs -r kill 2>/dev/null || true' EXIT
trap 'echo "trial failed=$stage line=$LINENO"' ERR
stage=host
export PUNKTFUNK_ENCODER=nvenc
if [[ ${GAMER_MANAGED_TEST:-} ]]; then
    export PATH=/run/desktop/bin:$PATH
    export LD_LIBRARY_PATH=/run/desktop/lib
    systemctl --user is-active --quiet punktfunk-host.service
    stage=opengl
    timeout 25 python3 -I /run/desktop/texel_views.py --device | grep -E '^texel-views=pass renderer=(NVIDIA )?Tesla T4(/.*)?$'
    echo opengl=pass
    stage=vulkan
    timeout 25 vulkan-pixels | grep -E '^vulkan-pixels=pass vendor=0x10de type=2 device=(NVIDIA )?Tesla T4$'
    echo vulkan=pass
    stage=host
else
    punktfunk-host serve >/tmp/host.log 2>&1 &
    host=$!
fi
for attempt in {1..100}; do
    if [[ ${host:-} ]]; then kill -0 "$host"; fi
    if punktfunk-host ctl pair status >/dev/null 2>&1; then break; fi
    sleep 0.1
done
stage=pair
pin=$(punktfunk-host ctl pair arm --ttl 120 2>&1 | awk '$1 == "pin" {print $2}')
test -n "$pin"
client=(punktfunk-probe --connect 127.0.0.1:9777)
output=$(printf '%s' "$pin" | timeout 15 "${client[@]}" --pair - 2>&1)
[[ $output =~ --pin\ ([0-9a-f]{64}) ]]
stage=display
"${client[@]}" --pin "${BASH_REMATCH[1]}" --mode 1280x720x30 --codec hevc --seconds 16 \
    --out /tmp/stream.h265 --input-test --audio-out /tmp/audio.f32 >/tmp/client.log 2>&1 &
probe=$!
for attempt in {1..120}; do
    kill -0 "$probe"
    if hyprctl -j monitors | python3 -c 'import json, sys; sys.exit(not any(
        monitor["name"] == "PF-0" and monitor["focused"] and (monitor["width"], monitor["height"]) == (1280, 720)
        for monitor in json.load(sys.stdin)))'; then
        SDL_VIDEO_DRIVER=wayland python3 /run/desktop/game.py &
        game=$!
        break
    fi
    sleep 0.05
done
test -n "${game:-}"
stage=play
ffmpeg -nostdin -loglevel error -f lavfi -i sine=frequency=440:duration=10 -ac 2 -ar 48000 /tmp/tone.wav
pw-play /tmp/tone.wav &
tone=$!
wait "$probe"
test -s /tmp/stream.h265
stage=hardware
if [[ ${GAMER_MANAGED_TEST:-} ]]; then
    journalctl --user-unit=punktfunk-host.service -b --no-pager >/tmp/host.log
fi
grep -q 'NVENC CUDA session ready' /tmp/host.log
grep -q 'capturing the compositor output directly' /tmp/host.log
echo client=pass
if kill -0 "$game" && test -s "$HOME/.played"; then echo input=pass; fi
stage=audio
wait "$tone" || echo 'trial tone=failed'
python3 - <<'AUDIO'
import array, math, pathlib
samples = array.array('f', pathlib.Path('/tmp/audio.f32').read_bytes())
print(f'trial audio_samples={len(samples)}')
if len(samples) >= 96000 and 0.005 < math.sqrt(sum(value * value for value in samples) / len(samples)) < 1:
    print('audio=pass')
    pathlib.Path('/tmp/audio-ok').touch()
AUDIO
stage=decode
# Require NVDEC for playback. Sample only the decoded client picture, never the encoder input.
ffmpeg -nostdin -loglevel error -xerror -c:v hevc_cuvid -i /tmp/stream.h265 -vf scale=160:90 \
    -pix_fmt rgb24 -f rawvideo /tmp/frames.rgb
python3 - <<'PICTURE'
from pathlib import Path
frames = Path('/tmp/frames.rgb').read_bytes()
stride = 160 * 90 * 3
positions = set()
visible = 0
for offset in range(0, len(frames), stride * 5):
    frame = frames[offset:offset + stride]
    player = [index // 3 for index in range(0, len(frame), 3)
              if frame[index] > 180 and frame[index + 1] > 120 and frame[index + 2] < 120]
    if len(player) >= 6:
        visible += 1
        positions.add(sum(pixel % 160 for pixel in player) // len(player) // 4)
print(f'trial frames={len(frames) // stride} visible_samples={visible} positions={len(positions)}')
if len(frames) < 120 * stride or visible < 12 or len(positions) < 3:
    raise SystemExit('No decoded player movement')
PICTURE
echo decode=pass
stage=shutdown
if [[ ${host:-} ]]; then
    kill -INT "$host"
    wait "$host"
fi
stage=progress
test -s "$HOME/.played"
test -e /tmp/audio-ok
echo "$GAMER_TRIAL=pass"
