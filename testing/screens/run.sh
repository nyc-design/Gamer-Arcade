#!/bin/sh
# Checks gamer-screens and the stop procedure inside a running Gamer image.
# Run it as the user "gamer" while no device is connected: it makes its own two headless screens,
# named like Punktfunk's, and uses vkcube as the program with two windows.
#   sh run.sh <folder holding gamer-screens, gamer_lib.py, launch.py and stop.py>
tools=${1:-.}
export XDG_RUNTIME_DIR=/run/user/$(id -u)
export HYPRLAND_INSTANCE_SIGNATURE=$(ls -t "$XDG_RUNTIME_DIR/hypr" | head -1)
export WAYLAND_DISPLAY=$(cd "$XDG_RUNTIME_DIR" && ls | grep -E '^wayland-[0-9]+$' | head -1)
screens="python3 $tools/gamer-screens"
failed=0

check() { # check <description> <python expression over `state`, the output of gamer-screens list>
    if $screens list | python3 -c "import json,sys; state=json.load(sys.stdin); sys.exit(0 if ($2) else 1)"; then
        echo "PASS $1"
    else
        echo "FAIL $1: $($screens list)"; failed=1
    fi
}

hyprctl output create headless PF-0 >/dev/null
sleep 1
$screens watch >/tmp/gamer-screens-watch.log 2>&1 &
watcher=$!
# Wait for the socket subscription so the first openwindow event cannot be lost.
for attempt in $(seq 1 50); do
    grep -q '^watching ' /tmp/gamer-screens-watch.log && break
    sleep 0.1
done
vkcube --wsi wayland >/dev/null 2>&1 &
sleep 3
check "a window that opens alone on a screen is fullscreen" "[(w['screen'], w['fullscreen']) for w in state['windows']]==[(0, True)]"
vkcube --wsi wayland >/dev/null 2>&1 &
sleep 3
check "both windows are open" "len(state['screens'])==1 and len(state['windows'])==2"

hyprctl output create headless PF-1 >/dev/null
sleep 2
check "a second screen takes one spare window, fullscreen" "len(state['screens'])==2 and sorted(w['screen'] for w in state['windows'])==[0,1] and all(w['fullscreen'] for w in state['windows'] if state['screens'][w['screen']]['output']=='PF-1')"

first=$($screens list | python3 -c "import json,sys; print(json.load(sys.stdin)['windows'][0]['window'])")
geometry() { hyprctl -j clients | python3 -c "import json,sys; w=[w for w in json.load(sys.stdin) if w['address']=='${1:-$first}'][0]; print(w['monitor'], *w['at'], *w['size'])"; }
monitor() { hyprctl -j monitors | python3 -c "import json,sys; m=sorted([m for m in json.load(sys.stdin) if m['name'].startswith('PF-')], key=lambda m: m['id'])[$1]; print(m['id'], m['x'], m['y'], round(m['width']/m['scale']), round(m['height']/m['scale']))"; }
expect() { # expect <description> <screen number> <layout>
    $screens place --window "$first" --screen "$2" --layout "$3" >/dev/null; sleep 1
    check_geometry "$1" "$2" "$3" "$first"
}
check_geometry() {
    set -- "$1" "$3" $(monitor "$2") $(geometry "$4")
    # $3..$7 are the screen's id, x, y, width, height; $8..${12} the window's monitor, x, y, width, height.
    case $2 in
        fullscreen) want="$3 $4 $5 $6 $7" ;;
        left) want="$3 $4 $5 $(($6 / 2)) $7" ;;
        right) want="$3 $(($4 + $6 / 2)) $5 $(($6 - $6 / 2)) $7" ;;
    esac
    if [ "$want" = "$8 $9 ${10} ${11} ${12}" ]; then echo "PASS $1"; else echo "FAIL $1: wanted $want, got $8 $9 ${10} ${11} ${12}"; failed=1; fi
}
expect "left half of screen 1" 1 left
expect "right half of screen 1" 1 right
expect "fullscreen on screen 0" 0 fullscreen
expect "right half of screen 0" 0 right
expect "fullscreen on screen 1 from a half" 1 fullscreen

before=$(geometry | cut -d' ' -f1)
hyprctl repl "return hl.dispatch(hl.dsp.focus({window='address:$first'}))" >/dev/null
$screens place --window active --screen next >/dev/null; sleep 0.5
after=$(geometry | cut -d' ' -f1)
if [ "$before" != "$after" ]; then echo "PASS the active window goes to the next screen"; else echo "FAIL the active window goes to the next screen: stayed on monitor $before"; failed=1; fi

if $screens place --window 0xdead --screen 0 2>/dev/null; then echo "FAIL an unknown window is refused"; failed=1; else echo "PASS an unknown window is refused"; fi
if $screens place --window "$first" --screen 7 2>/dev/null; then echo "FAIL an unknown screen is refused"; failed=1; else echo "PASS an unknown screen is refused"; fi

# Focus changes can reorder the client list. Do not place the first window twice.
second=$($screens list | python3 -c "import json,sys; print(next(w['window'] for w in json.load(sys.stdin)['windows'] if w['window'] != '$first'))")
$screens place --window "$first" --screen 0 >/dev/null; $screens place --window "$second" --screen 1 >/dev/null
hyprctl output remove PF-1 >/dev/null; sleep 2
check "after a device disconnects, its window is shown beside the other on screen 0" "len(state['screens'])==1 and [w['screen'] for w in state['windows']]==[0,0] and not any(w['fullscreen'] for w in state['windows'])"
if hyprctl -j clients | python3 -c '
import json, sys
monitor, x, y, width, height = map(int, sys.argv[1:])
tiles = sorted((*window["at"], *window["size"]) for window in json.load(sys.stdin)
               if window["monitor"] == monitor and window["mapped"] and not window["hidden"])
(left, top, first_width, first_height), second = tiles
horizontal = first_height == height and second == (x + first_width, y, width - first_width, height)
vertical = first_width == width and second == (x, y + first_height, width, height - first_height)
if (left, top) != (x, y) or not (horizontal or vertical):
    sys.exit(f"Unexpected tiles: {tiles}")
' $(monitor 0); then
    echo "PASS the two game windows fill the output without gaps or overlap"
else
    echo "FAIL the two game windows do not tile the output exactly"; failed=1
fi
hyprctl output create headless PF-1 >/dev/null; sleep 2
check "when a device connects again, one window goes to its screen" "len(state['screens'])==2 and sorted(w['screen'] for w in state['windows'])==[0,1]"

# A mode change does not disconnect the output. Do not issue another placement command after it.
output=$($screens list | python3 -c "import json,sys; print(json.load(sys.stdin)['screens'][1]['output'])")
mode() {
    hyprctl repl "hl.monitor{output='$output',mode='$1@60',position='auto',scale=1}" >/dev/null
    sleep 1
    actual=$(monitor 1 | awk '{print $4 "x" $5}')
    if [ "$actual" != "$1" ]; then echo "FAIL requested $1, got $actual"; failed=1; fi
}
mode 2048x960
$screens place --window "$first" --screen 1 --layout left >/dev/null
$screens place --window "$second" --screen 1 --layout right >/dev/null
sleep 1
for size in 1600x800 1920x1080; do
    mode "$size"
    check_geometry "left half follows $size" 1 left "$first"
    check_geometry "right half follows $size" 1 right "$second"
done
hyprctl repl "return hl.dispatch(hl.dsp.window.resize({x=500,y=400,window='address:$first'}))" >/dev/null
sleep 1
mode 1600x900
case $(geometry "$first") in
    *' 500 400') echo 'PASS a custom window size survives the output resize' ;;
    *) echo 'FAIL the custom window size changed'; failed=1 ;;
esac
check_geometry "the other half still follows the output" 1 right "$second"

pkill vkcube; kill $watcher
echo "watch log:"; cat /tmp/gamer-screens-watch.log

# stop: launch starts a program with a window, stop closes the window and reports that it exited.
cd "$tools" && mkdir -p /tmp/gamer-screens-test
echo '{"argv": ["vkcube", "--wsi", "wayland"]}' >/tmp/gamer-screens-test/launch.json
echo '{"timeout_seconds": 10}' >/tmp/gamer-screens-test/stop.json
export GAMER_SESSION_ID=screens GAMER_STATE_DIR=/tmp/gamer-screens-test/state
GAMER_PARAMETERS=/tmp/gamer-screens-test/launch.json python3 launch.py >/tmp/gamer-screens-test/launch.log 2>&1 &
sleep 4
stopped=$(GAMER_PARAMETERS=/tmp/gamer-screens-test/stop.json python3 stop.py 2>&1 | tail -1)
sleep 1
case "$stopped" in *exited*) pgrep vkcube >/dev/null && { echo "FAIL stop: vkcube still runs"; failed=1; } || echo "PASS stop closes the window and the program exits" ;; *) echo "FAIL stop: $stopped; launch said: $(cat /tmp/gamer-screens-test/launch.log)"; failed=1 ;; esac
pkill vkcube

# The sound is not checked here: the session has a sink only while a device is connected.

hyprctl output remove PF-1 >/dev/null; hyprctl output remove PF-0 >/dev/null
exit $failed
