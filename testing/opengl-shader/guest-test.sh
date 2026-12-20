#!/bin/bash
# Runs one emulator in the guest with and without the OpenGL shader hook and takes a screenshot of each state.
# Run it in the guest as the user `gamer`. It does not judge the pictures; compare them afterwards.
#
# usage: guest-test.sh <hook library> <folder with the test presets> <name> <emulator command...>
# Pictures are written to /tmp/opengl-shader/<name>-{plain,top-half,off,scanline}.png.
library=$1 presets=$2 name=$3
shift 3
export XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-1 DISPLAY=:0 APPIMAGE_EXTRACT_AND_RUN=1
out=/tmp/opengl-shader
mkdir -p $out

stop_emulator() {
    kill "$emulator" 2>/dev/null
    pkill -9 -u "$(id -u)" -f '[a]ppimage_extracted'
    sleep 1
    kill -9 "$emulator" 2>/dev/null
}

# Sends one request to the hook's control socket and prints the answer.
request() {
    python3 - "$1" <<'PY'
import glob, os, socket, sys
for path in glob.glob(os.environ["XDG_RUNTIME_DIR"] + "/gamer-shader/opengl-*.sock"):
    try:
        with socket.socket(socket.AF_UNIX) as connection:
            connection.settimeout(5)
            connection.connect(path)
            connection.sendall((sys.argv[1] + "\n").encode())
            print(connection.makefile().readline().strip())
    except OSError:
        pass
PY
}

rm -f $XDG_RUNTIME_DIR/gamer-shader/opengl-*.sock
"$@" >$out/$name-plain.log 2>&1 &
emulator=$!
sleep ${WAIT:-12}
grim $out/$name-plain.png
stop_emulator

LD_PRELOAD=$library GAMER_SHADER_PRESET=$presets/top-half.slangp "$@" >$out/$name-hook.log 2>&1 &
emulator=$!
sleep ${WAIT:-12}
grim $out/$name-top-half.png
echo "state:    $(request '{"cmd":"state"}')"
echo "off:      $(request '{"cmd":"set_enabled","enabled":false}')"
sleep 1
grim $out/$name-off.png
echo "scanline: $(request "{\"cmd\":\"load_presets\",\"paths\":[\"$presets/gamer-scanline.slangp\"]}")"
request '{"cmd":"set_enabled","enabled":true}' >/dev/null
sleep 1
grim $out/$name-scanline.png
echo "both:     $(request "{\"cmd\":\"load_presets\",\"paths\":[\"$presets/gamer-scanline.slangp\",\"$presets/top-half.slangp\"]}")"
echo "tint:     $(request '{"cmd":"set_param","name":"TINT","value":0.2}')"
sleep 1
grim $out/$name-both.png
hyprctl -i 0 clients 2>/dev/null | grep -E '^\s(title|size):' | head -6
stop_emulator
grep -i -m5 'error\|preload\|cannot' $out/$name-hook.log
