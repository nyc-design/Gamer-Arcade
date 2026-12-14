# Session tooling in the Gamer image

Written 2026-12-14. This page says which tool does each thing Gamer adds to a session, why, and what has been tested. Everything here runs inside the Gamer environment, for every client, and is driven by a procedure.

A tool goes into the image when it needs root, a system service or a device rule, or when every session uses it. An optional tool for one emulator or one user comes from the session WebDAV as a package, like an emulator.

"Tested" below means run in the Mac guest (M4, arm64) on 2026-12-14 during a 2400x1504, 165 Hz stream, unless it says otherwise. Nothing on this page has run on Windows or Linux yet, and nothing has run from an image built with these changes: the tools were installed into a running guest.

| Need | Tool | Driven by | Tested |
|---|---|---|---|
| Controller mapping | Gamer pad broker (`image/rootfs/usr/lib/gamer/gamer-pad-broker`), a system service | `apply` with `pad` | `testing/pad-broker/run.py`, 17 checks, all pass, with a client's pad |
| Hotkeys from the pad | The same broker: a modifier button plus a button presses a key or runs a command | `apply` with `pad` | Same test |
| A key pressed from the web app | `hyprctl dispatch sendshortcut` | `action` with `shortcut` | Not tested |
| Shaders, and bezels that are shader presets | vkSlang with librashader | The launch environment | Earlier tests by hand on Windows and Mac; not through the agent |
| Screenshot | `grim -o <output>` | `action` with `screenshot` | A PNG arrived in `outputs/captures/` |
| Replay buffer and clips | `wl-screenrec --history`, wrapped by `image/rootfs/usr/lib/gamer/gamer-replay` | `apply` with `replay_seconds`, `action` with `save_replay` | A 1280x802 HEVC file with AAC sound arrived in `outputs/captures/`. See the cost below. |
| Windows and displays | `hyprctl`; Punktfunk creates one output per client | Not written | Not tested through a procedure |
| Audio volume and routing | `wpctl`, PipeWire | Not written | Not tested |
| In-game clock | libfaketime, or the emulator's own clock setting | The launch environment | Not tested |
| Performance overlay | MangoHud | Not in the image | Not tested. See below. |

The two procedures were run by hand in the guest, with a local folder in place of the session mount. They have not run through the agent.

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

Not tested: a real emulator reading the broker's pad, two clients at once, a DualSense pad, and gyro or touchpad data, which the broker does not pass on yet.

## Screenshots and the replay buffer

Punktfunk's outputs are headless outputs inside Hyprland, and Punktfunk has no way to hand out the frames it already encoded. So a recording is a second encode of a second capture.

| Recorder running during the stream | Stream latency, median | 95th percentile |
|---|---|---|
| None (five runs) | 18.9 to 19.1 ms | 22.7 to 28.9 ms |
| wl-screenrec, 60 fps, shrunk to 1280x800 | 18.6 ms | 23.1 ms |
| The same through `gamer-replay`, with sound, on the fixed Mesa | 18.3 ms | 22.6 ms |
| wl-screenrec, 60 fps, full size | 24.0 ms | 32.2 ms |
| wl-screenrec, no frame limit, full size | 33.9 ms | 40.8 ms |
| wf-recorder, 60 fps, full size | 18.6 ms | 29.9 ms |

Each run is 36 to 40 seconds with the recorder on for about 20 of them, so a number is good to about a millisecond at the median and worse at the 95th percentile.

**wl-screenrec** is the choice. It keeps the last seconds as encoded video in memory (`--history`), so nothing is written until a save, and it shrinks the picture on the GPU before encoding. At 60 frames a second and a longer side of 1280 pixels no cost to the stream was measured. At the stream's full size the cost is about 5 ms, so `gamer-replay` does not offer it. wl-screenrec is not packaged; the image builds version 0.3.3 with cargo.

A save makes wl-screenrec write what it holds and close the file, and `gamer-replay` then starts it again. A second save within 30 seconds of the first therefore holds less than 30 seconds.

**wf-recorder** has no replay buffer and was removed from the image, because wl-screenrec also records a plain clip.

**GPU Screen Recorder** is packaged for both architectures and has a replay buffer, but it cannot name a headless output: it listed only "screen", which is its desktop-portal path. That path needs a picker program for xdg-desktop-portal-hyprland and goes through PipeWire. It was not pursued, because wl-screenrec measured no cost.

**OBS** has an x86-64 package only. It was not tried, for the same reason.

### A leak the recorders exposed

Both recorders died after about 6 seconds with "Too many open files". Mesa's virgl driver leaked one `sync_file` descriptor on every flush of a VA-API surface. Patch `0006-virgl-release-fence-before-submit.patch` fixes it and joins the Mesa packages as build `26.3.2-g3`. With the patched driver the recorder held 25 descriptors after 6 seconds and after 18 seconds. Punktfunk's own processes held 64 to 80 `sync_file` descriptors across four streams on the unpatched driver; whether that number grows during one long stream has not been checked.

## MangoHud

Arch has a MangoHud package for x86-64, and Arch Linux ARM has none; the AUR has a source build that would compile on arm64. It is not in the image, because nothing has shown that its overlay works on Venus in this guest, and a component goes into the image only once it has been seen working. It is task A10 in [research/deferred-tasks.md](research/deferred-tasks.md).

## Not decided

- Two sessions at once: each needs its own pad, audio sink and output. The broker keeps pads apart; nothing else is designed.
- Bezels that are images and not shader presets.
- Whether a user may choose a full-size replay and accept its cost.
