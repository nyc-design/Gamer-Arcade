# Session tooling in the Gamer image

Written 2026-12-14. This page says which tool does each thing Gamer adds to a session, why, and what has been tested. Everything here runs inside the Gamer environment, for every client, and is driven by a procedure.

A tool goes into the image when it needs root, a system service or a device rule, or when every session uses it. An optional tool for one emulator or one user comes from the session WebDAV as a package, like an emulator.

"Tested" below means run in the Mac guest (M4, arm64) on 2026-12-14 during a 2400x1504, 165 Hz stream, unless it says otherwise. Nothing on this page has run on Windows or Linux yet, and nothing has run from an image built with these changes: the tools were installed into a running guest.

| Need | Tool | Driven by | Tested |
|---|---|---|---|
| Controller mapping | Gamer pad broker (`image/rootfs/usr/lib/gamer/gamer-pad-broker`), a system service | `apply` with `pad` | `testing/pad-broker/run.py` passed [20 checks with a client pad](arcade-status.md#virtual-gamepads-2026-12-17). |
| Hotkeys from the pad | The same broker: a modifier button plus a button presses a key or runs a command | `apply` with `pad` | Same test |
| A key pressed from the web app | Hyprland's `send_shortcut` dispatcher. The image configures Hyprland in Lua, so it is called as `hl.dispatch(hl.dsp.send_shortcut({...}))` | `action` with `shortcut` | A signed shortcut to the quit dialog closed a real game without cancellation. |
| Shaders, and bezels that are shader presets | The image's Vulkan shader layer or OpenGL shader hook, both with librashader, changed during play through a control socket | `launch` with `appearance`, `apply` with `appearance` | `launch` started `vkcube` with a scanline preset; `apply` replaced the preset and then switched the pass off, and the answer's state confirmed each; that test ran with vkSlang, which the Vulkan shader layer replaced on 2026-12-15, and has not been repeated. An emulator launched without an appearance cannot get one during play, because the control socket is opened only for a launch with an appearance. |
| Screenshot | `grim -o <output>` | `action` with `screenshot` | A PNG arrived in `outputs/captures/` |
| Replay buffer and clips | wf-recorder and ffmpeg, run by `image/rootfs/usr/lib/gamer/gamer-replay` | `apply` with `replay_seconds`, `action` with `save_replay` | A 2400x1504 HEVC file with AAC sound from the wrapper. See the cost below. Two signed saves with the updated wrapper produced 1600x1000 clips that decoded through the last frame. |
| Windows and displays | `image/rootfs/usr/lib/gamer/gamer-screens`, which calls Hyprland's window dispatchers; Punktfunk creates one screen per connected device | `action` with `list_windows` and `place_window`; a pad hotkey; the `gamer-screens` service | The [M4 guest passed 21 checks](arcade-status.md#output-resize-placement-2026-12-20) with two headless screens and two `vkcube` windows. The checks cover placement, disconnect, reconnect and resolution changes, not two physical devices or sound. |
| Stopping the emulator | Hyprland's `window.close` dispatcher | `stop` | A vkcube exited directly. A game that asked first exited after an explicit shortcut to its new window. |
| Sound | `wpctl` on the default sink | `apply` with `audio` | The commands work on a sink. Not tested during a stream: the session has no sink until a device connects, and whether Punktfunk's sound follows the sink's volume is unknown. |
| Audio volume and routing | `wpctl`, PipeWire | Not written | Not tested |
| In-game clock | libfaketime, or the emulator's own clock setting | The launch environment | Not tested |
| Performance overlay | MangoHud | Not in the image | Not tested. See below. |

The table records the initial checks. See [live session actions](arcade-status.md#live-session-actions-and-restart-2026-12-20) for the later signed agent checks with a real game. Each guest has one desktop. While one session owns it, other sessions can recover storage but cannot control the display, input, shader or recorder.

`stop` reports `window_opened` progress for each new window of the closing game. The player can answer a prompt with `action` using `shortcut`, the reported `window` address and the chosen `key`. `stop` never guesses an answer. Without a response, the original deadline still applies.

## Controller mapping and hotkeys

Punktfunk gives each client's controller to the guest as a virtual Xbox 360 pad made with uinput. Three tools were tried on that pad.

**InputPlumber does not work here.** It is packaged for both architectures and does everything needed on a real pad. Its log says why it ignores this one: "is virtual, skipping consideration". It skips every device under `/devices/virtual`, and turning on "manage all devices" does not change that. InputPlumber was removed from the image again.

**evsieve works for mapping, but loses rumble.** It builds from source in a minute on both architectures. On Punktfunk's pad it took the pad, remapped a button, switched a mapping through its control FIFO with no device added or removed, and ran a command from a hook. Two things rule it out. Its output pad says it supports rumble, but evsieve does not answer a rumble upload, so the upload hangs until the kernel gives up ("Connection timed out") and no rumble reaches the client. And only mappings written on its command line beforehand can be switched; a new mapping needs a restart, which unplugs the game's pad.

**The Gamer pad broker** is about 250 lines of Python on python-evdev, the library the earlier proof of concept used. It takes each Punktfunk pad, removes the game user's access to it so an emulator does not list it as a second controller, and presents a pad with the same name and identity. The test shows that:

- a mapping change (button to button, button to key, axis to axis) adds or removes no device;
- a modifier button plus a button presses a key on the broker's keyboard and runs a command as the `gamer` user, and neither button reaches the game;
- the modifier alone still reaches the game as a short press;
- a client that disconnects and comes back feeds the same pad, and a button held at the disconnect is released;
- rumble played on the broker's pad arrives at the client (the probe logged the rumble packet);
- a press arrived 0.19 ms after it was written to the source pad.

A game can open the source before the broker changes its permissions. Revoking access later does not close that handle. The image's [udev rule](../image/rootfs/etc/udev/rules.d/71-gamer-pad-broker.rules) restricts both `event*` and `js*` for virtual input devices with the gamepad button. The broker marks its own devices with `gamer-pad-broker` so they remain readable. A stopped broker leaves those source pads unavailable to games. The rule does not target physical input devices.

RetroArch read the broker's pad in the Mac guest. The broker uses the Linux input device's `uniq` value when available to distinguish controllers of the same model. The direct virtual Xbox pads in Punktfunk 0.49.0 have no unique ID. If two identical anonymous controllers both disconnect, the broker assigns the first vacant matching slot to the first one back. It cannot infer the original player order.

Disconnecting centers that pad's sticks and releases its triggers, directional pad and buttons. A live axis change reads the current stick position without waiting for movement. A game can request a previously uploaded rumble effect again after reconnect. Reconnecting alone does not play the effect.

Punktfunk 0.49.0 creates a virtual DualSense through Linux UHID. The gamepad has no `uniq` value. The [udev rule](../image/rootfs/etc/udev/rules.d/71-gamer-pad-broker.rules) hides its gamepad and raw HID interfaces from games so SDL cannot bypass the broker. This also means games cannot use that raw interface for DualSense-specific features. The motion sensor and touchpad still produce events on separate devices. The broker does not remap gyro or touch gestures.

In the [M4 guest checks](arcade-status.md#streamed-controllers-and-replays-2026-12-22), simultaneous Xbox and DualSense clients had separate pads. Both clients received rumble packets. This does not establish physical vibration, two-player gameplay or automatic reassignment when the player changes controller models mid-game.

## Screenshots and the replay buffer

Punktfunk's outputs are headless outputs inside Hyprland, and Punktfunk has no way to hand out the frames it already encoded. So a recording is a second encode of a second capture. The replay records at the stream's own size, here 2400x1504, at 60 frames a second.

| Recorder running during the stream, all at 2400x1504 and 60 fps | Stream latency, median | 95th percentile |
|---|---|---|
| None (seven runs) | 18.9 to 19.4 ms | 22.7 to 28.9 ms |
| wf-recorder into one file (three runs) | 18.6 to 18.8 ms | 29.9 to 34.8 ms |
| wf-recorder into the ring of segments | 18.7 ms | 29.3 ms |
| `gamer-replay` (the ring, with sound, and two saves during the run) | 18.6 ms | 27.9 ms |
| wl-screenrec (six runs, with other bitrates, damage tracking off, and its capture method named) | 23.8 to 24.9 ms | 30.8 to 32.7 ms |
| wl-screenrec shrunk to 1280x800 | 18.6 ms | 23.1 ms |

Each run is 36 to 40 seconds with the recorder on for about 20 of them, so a number is good to about a millisecond at the median and worse at the 95th percentile.

**wf-recorder is the choice.** At the stream's own size it does not move the median. Its 95th percentile was at or above the top of the range without a recorder in every run, so there is probably a cost of a few milliseconds on the slowest frames; these short runs cannot say how large. wl-screenrec costs about 5 ms at the median at this size, whatever its settings, and matches wf-recorder only when it shrinks the picture. Why the two differ was not found.

wf-recorder has no replay buffer of its own, so `gamer-replay` builds one. wf-recorder writes hardware HEVC packets into a Matroska pipe. FFmpeg copies the packets into a ring of roughly two-second files in memory. On a save, the recorder waits for the current segment to close. FFmpeg reads the completed files as one stream with `concatf` and copies the packets without re-encoding. The segments share a clock. Estimating a new start time for each segment could move audio timestamps backwards and abort the save. The clip duration depends on keyframe spacing. Recording continues during the save. In the original test, two saves 2 seconds apart gave files of 16.9 and 18.6 seconds, both 2400x1504 HEVC with AAC sound. Thirty seconds at this size is about 27 MB of memory.

**wl-screenrec** has a replay buffer built in and was the first choice for that reason, with the picture shrunk to hide its cost. It was dropped on 2026-12-14 when the user asked for recording at the stream's own size.

**GPU Screen Recorder** is packaged for both architectures and has a replay buffer, but it cannot name a headless output: it listed only "screen", which is its desktop-portal path. That path needs a picker program for xdg-desktop-portal-hyprland and goes through PipeWire. It has not been tried, and it is the next thing to measure if wf-recorder's cost on the slowest frames turns out to matter.

**OBS** has an x86-64 package only and was not tried.

### A leak the recorders exposed

wf-recorder and wl-screenrec both died after about 6 seconds with "Too many open files". Mesa's virgl driver leaked one `sync_file` descriptor on every flush of a VA-API surface. Patch `0006-virgl-release-fence-before-submit.patch` fixes it and joins the Mesa packages as build `26.3.2-g3`. With the patched driver the recorder held 25 descriptors after 6 seconds and after 18 seconds. Punktfunk's own processes held 64 to 80 `sync_file` descriptors across four streams on the unpatched driver; whether that number grows during one long stream has not been checked.

## MangoHud

Arch has a MangoHud package for x86-64, and Arch Linux ARM has none; the AUR has a source build that would compile on arm64. It is not in the image, because nothing has shown that its overlay works on Venus in this guest, and a component goes into the image only once it has been seen working. It is task A10 in [research/deferred-tasks.md](research/deferred-tasks.md).

## Not decided

- Two sessions at once: each needs its own pad, audio sink and output. The broker keeps pads apart; nothing else is designed.
- Bezels that are images and not shader presets.

## Windows on several screens

Gamer does not know which window of an emulator is which, and it has no rule for any emulator. Punktfunk gives every connected device its own screen. `gamer-screens` adds two things on top.

**Automatic placement.** The `gamer-screens` service listens for changes to screens and windows in Hyprland:

- A screen with no window gets one spare window from a screen that has several, fullscreen.
- A window that opens alone on a screen is made fullscreen; `launch` places nothing itself.
- A window that no screen shows, because its device disconnected, is moved to screen 0. Screen 0 goes back to tiling, so its window and the arriving one are side by side and the user sees both.
- When a screen changes resolution, a floating window that exactly filled the left or right half keeps that side. The service leaves other sizes and positions alone. For example, if you resize the left window to 500×400, only the right window follows the next resolution change.

**The user places any window on any screen.** `gamer-screens place --window <address|active> --screen <number|next> --layout <fullscreen|left|right>` does it. The web app uses the `action` procedure: `list_windows` returns the screens and windows for a picker, and `place_window` takes the user's choice. A pad hotkey runs the same command through the pad broker, for example `"hotkeys": {"BTN_TL": {"run": ["/usr/lib/gamer/gamer-screens", "place", "--window", "active", "--screen", "next"]}}`.

Screens are numbered in the order the devices connected, by the compositor's own output number. Punktfunk's output names start with `PF-` but are not a simple count: a second device's output was named `PF-394-1` in a test. Whether Punktfunk's management API can say which device has which screen has not been checked.

For a game with two screens, the user connects a second device, switches the emulator to its two-window mode, and the second window arrives on the second device. If the wrong window arrives, the user swaps them from the web app or with a hotkey.

One finding from the test: Hyprland's `window.float` dispatcher with `action='set'` turned floating off for a window that was already floating, so `gamer-screens` calls it only for a tiled window.

## Graphics libraries for bundled applications

A sharun AppImage can bring its own Mesa drivers and bypass the driver tested at boot. The image links only files from `mesa` and `vulkan-virtio` into `/usr/lib/gamer/mesa`. When the VM selects Zink, `launch` sets [sharun’s `SHARUN_MESA_PATH`](https://github.com/pkgforge-dev/sharun/tree/34632fbc1e7b8a6bcd3f32da1eb642a7fdac68ed) to that directory for the child process. Pointing sharun at `/usr` instead can replace the application’s Qt or C++ libraries and prevent startup.

An explicit `SHARUN_MESA_PATH` takes precedence. Native Linux, virgl, a missing boot result or an older image without the directory leave the launch environment unchanged. This selection does not set `LD_LIBRARY_PATH` or replace an application's OpenGL dispatch libraries. For example, the [mGBA ARM64 test](arcade-status.md#mgba-gameplay-on-the-m4-2026-12-19) still selects a separate set of guest GL libraries in its test profile.

## Scanlines on OpenGL and Vulkan

Serve [gamer-scanline.slangp](../shader-common/presets/gamer-scanline.slangp) and [gamer-scanline.slang](../shader-common/presets/gamer-scanline.slang) together in the session's WebDAV `presets` folder. Set `appearance.preset` to `{mount}/presets/gamer-scanline.slangp` at launch. To switch during play, send the same path in `appearance.presets` through `apply`. The preset does not replace a player's other shaders.

The preset draws one light and dark pair per source row when the displayed picture has enough rows. Otherwise it alternates output rows. For example, a 240-row picture enlarged to 1080 rows gets 240 pairs. A 1080-row picture displayed at 1080 gets 540 pairs. Each screen uses its own displayed size, not the size of the surrounding window.

## Shaders for emulators that draw with OpenGL

A Vulkan layer sees only a program that presents its picture with Vulkan. An emulator that presents with OpenGL, such as mGBA or melonDS, is launched with `appearance.opengl: true`. `launch` then preloads the image's OpenGL shader hook, `/usr/lib/gamer/libgamer_opengl_shader.so`, into the emulator and does not enable the Vulkan shader layer. The hook runs the same presets over the game's picture before the emulator draws that picture into its window, and answers the same control socket requests, so `apply` works unchanged. `appearance.source_resolution` is the size of one screen of the system, such as `256x192` for the DS; with it the hook gives each of two screens its own pass and reduces a picture that the emulator enlarged. [opengl-shader.md](opengl-shader.md) describes the hook, its limits and its tests.

The emulator's own configuration must select its OpenGL display. melonDS needs `UseGL = true` under `[Screen]`; without it melonDS paints its window in software and no shader appears.

Before the hook, `appearance.opengl` ran the emulator's OpenGL on Mesa's Zink driver so that a Vulkan layer could see it. That route was dropped on 2026-12-14: no emulator got a shader under it, and it was about six times slower. The Mesa patch written for that route was removed on 2026-12-15.

## Shaders for emulators that draw with Vulkan

For a Vulkan appearance, `launch` enables the image's [Vulkan shader layer](vulkan-shader.md). The layer finds the game's picture before the emulator composes its window, runs the presets over each screen of the picture, and lets the emulator place the result. `appearance.source_resolution` is the size of one screen of the system, as for the OpenGL hook. An emulator whose picture the layer does not recognise is not shaded; [vulkan-shader.md](vulkan-shader.md) lists what the layer does not follow yet.
