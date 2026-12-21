#!/bin/sh
# Run as root in an idle guest. The 60 Hz regression checks FIFO without capture or encoding.
# Other refresh rates and the uncapped control report throughput without a pass threshold.
set -eu
hz=${1:-165}
case "$hz" in ''|*[!0-9]*|0) echo 'Expected a positive refresh rate in Hz.' >&2; exit 2 ;; esac
sig=$(ls -t /run/user/1000/hypr | head -1)
H="sudo -u gamer env XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-1 HYPRLAND_INSTANCE_SIGNATURE=$sig"
$H hyprctl -j monitors | python3 -c 'import json, sys
if any(m["name"] == "BENCH-1" for m in json.load(sys.stdin)):
    sys.exit("BENCH-1 already exists.")'
$H hyprctl output create headless BENCH-1 >/dev/null
trap '$H hyprctl output remove BENCH-1 >/dev/null' EXIT
$H hyprctl repl "hl.monitor{output='BENCH-1',mode='2400x1504@$hz',position='auto',scale=1}" >/dev/null
sleep 1
$H hyprctl repl 'return hl.dispatch(hl.dsp.focus({monitor="BENCH-1"}))' >/dev/null
monitor=$($H hyprctl -j monitors | python3 -c 'import json, sys
output = next(m for m in json.load(sys.stdin) if m["name"] == "BENCH-1")
if abs(output["refreshRate"] - int(sys.argv[1])) > 0.1 or (output["width"], output["height"]) != (2400, 1504):
    sys.exit("The requested display mode was not applied.")
print(output["id"])' "$hz")
for mode in 2 0; do
  start=$(date +%s.%N)
  timeout 60 $H vkcube --wsi wayland --c 1500 --present_mode "$mode" >/dev/null &
  cube=$!
  if [ "$mode" = 2 ]; then
    sleep 2
    $H hyprctl -j activewindow | python3 -c 'import json, sys
window = json.load(sys.stdin)
if window.get("monitor") != int(sys.argv[1]) or window.get("title") != "vkcube":
    sys.exit("The FIFO cube is not on BENCH-1.")' "$monitor"
  fi
  wait "$cube"
  end=$(date +%s.%N)
  awk -v start="$start" -v end="$end" -v mode="$mode" -v hz="$hz" 'BEGIN {
    fps = 1500 / (end - start)
    printf "vkcube present_mode %s on BENCH-1: %.2f fps\n", mode, fps
    if (mode == 2 && hz == 60 && (fps < 59 || fps > 61)) exit 1
  }'
done
