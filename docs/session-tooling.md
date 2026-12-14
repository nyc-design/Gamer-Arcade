# Session tooling in the Gamer image

Written 2026-12-14. This page says which tool does each thing Gamer adds to a session, why, and what has been tested. Everything here runs inside the Gamer environment, for every client, and is driven by a procedure.

A tool goes into the image when it needs root, a system service or a device rule, or when every session uses it. An optional tool for one emulator or one user comes from the session WebDAV as a package, like an emulator.

| Need | Tool | In the image | Tested |
|---|---|---|---|
| Controller mapping | InputPlumber | Yes, service not enabled | The service starts in the guest. Not tested with Punktfunk's virtual pad. |
| Hotkeys from the pad (button combinations) | InputPlumber profile that turns a combination into a keyboard key | Same | Not tested |
| A hotkey sent from the web app | `hyprctl dispatch sendshortcut`, which presses a key in one window | Yes (Hyprland) | Not tested |
| Shaders, and bezels that are shader presets | vkSlang with librashader | Yes | Earlier tests by hand on Windows and Mac; not through the agent |
| Screenshot | `grim -o <output>` | Yes | Mac guest, 2026-12-14: a 2400x1504 PNG of Punktfunk's output `PF-0` during a stream |
| Video clip | `wf-recorder -o <output> -c hevc_vaapi` | Yes | Mac guest, 2026-12-14: 10 s recorded with the hardware encoder during a stream. See the cost below. |
| Windows and displays | `hyprctl` (move a window to an output, rules per session); Punktfunk creates one output per client | Yes | Not tested through a procedure |
| Audio volume and routing | `wpctl`, PipeWire | Yes | Not tested |
| In-game clock | libfaketime, or the emulator's own clock setting | Yes | Not tested |
| Performance overlay | MangoHud | No | Arch Linux ARM has no package, so it would be a WebDAV tool package. Not needed for a first release. |

## Why these

**InputPlumber, not evsieve or input-remapper.** InputPlumber is in the distribution's repositories for both architectures; the other two are not. It reads a pad, hides it from games, and presents a new virtual pad of a chosen type (Xbox, DualSense and others), so an emulator always sees the same controller. Its profiles map buttons and axes, map a combination of buttons to a keyboard key, and can be changed while running over D-Bus, which is what a procedure needs. It forwards rumble and handles gyro, which evsieve does not. It ships a device definition for an Xbox 360 pad, which is what Punktfunk creates. The open test is whether it picks up Punktfunk's pad cleanly and how much latency it adds; until that passes, its service stays off so it cannot take the pad away from a game.

**grim and wf-recorder, not GPU Screen Recorder or OBS.** Punktfunk's outputs are headless outputs inside Hyprland. They are not real display connectors, so GPU Screen Recorder's direct capture cannot see them, and its other path goes through a desktop portal that asks the user to pick a screen. grim and wf-recorder use Hyprland's own screen-copy protocol and take an output by name. OBS has no Arch Linux ARM package.

**A clip is a second encode, and it costs.** Punktfunk has no way to hand out the frames it already encoded. On the Mac guest, recording 10 seconds during a 2400x1504, 165 Hz stream raised the stream's median latency over the 30-second run from about 19 ms to 21 ms and the 95th percentile from 33 ms to 44 ms. So a clip should be recorded on request, and a replay buffer that records all the time needs its own decision. wf-recorder has no replay buffer of its own; one can be built by recording into short segments and keeping the last few.

## Not decided

- Whether a replay buffer is worth its constant cost, or clips start on request.
- Two sessions at once: each needs its own pad, audio sink and output. InputPlumber can keep pads apart; nothing is designed yet.
- Bezels that are images and not shader presets.
