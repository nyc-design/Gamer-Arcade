# The OpenGL shader hook

`opengl-shader/` builds `libgamer_opengl_shader.so`, which the image installs in `/usr/lib/gamer/`. It draws the session's RetroArch shader presets (`.slangp`) in an emulator that presents its picture with OpenGL. The [Vulkan shader layer](vulkan-shader.md) does the same for an emulator that presents with Vulkan; a Vulkan layer cannot see an OpenGL program.

## Why Gamer has its own library for this

No existing project was found that does this (searched GitHub on 2026-12-14 for a library that replaces `glXSwapBuffers` or `eglSwapBuffers` and draws with librashader). RetroArch does not solve the problem either: a libretro core hands each frame to the frontend with its size, which a standalone emulator does not. Two routes without code of our own were tried first and dropped:

- **Zink**, Mesa's OpenGL-on-Vulkan driver, so that vkSlang sees the emulator. `glxgears` worked after a Mesa patch that has since been removed, but the mGBA AppImage could not start its OpenGL display under Zink, and Zink drew `glxgears` at about 630 frames per second against about 3,900 on the guest's normal OpenGL driver.
- **gamescope**, the route vkSlang's README names. Every run in the Mac guest stopped at an assertion in `CVulkanTexture::BInit`, before a window opened. gamescope also shows one window only, which rules out melonDS with its two screens in two windows.

The library is about 2,000 lines. All shader work is done by the `librashader` crate, and the control socket and the division of a picture into screens come from `shader-common/`, which the Vulkan shader layer shares.

## How it works

`launch` with `appearance.opengl: true` adds the library to `LD_PRELOAD` and sets `GAMER_SHADER_PRESET`. The library replaces the OpenGL functions with which a program draws, fills textures, binds framebuffers and swaps, and it runs the presets over **the game's picture, before the emulator draws that picture into its window**. The menu bar, the black bars beside the picture and the emulator's own messages are not touched, and a preset sees the game's own pixels at the game's own size, as it would inside RetroArch. No frame of delay is added.

The library is not told which texture is the game's picture. It finds it by two rules that hold for every emulator traced so far (`scripts/research/gl-draw-trace/gltrace.c` is the tool that prints a program's draws):

1. **A texture whose pixels changed in three different frames is a game picture.** The program either uploaded new pixels or drew into it through a framebuffer. A texture of a menu or a font is filled once and then only read.
2. **When the program draws into the window with a game picture bound** (texture units 0 to 3 are looked at), or copies a framebuffer that holds one into the window with `glBlitFramebuffer`, the library runs the presets over the picture and binds the result in the picture's place for that one draw.

### Measuring where the picture is shown

A preset needs to know how large the picture is on the screen, and librashader needs the picture's top row first. Neither can be read from OpenGL state: melonDS places its screens with vertices under a viewport that covers the whole window, and a texture that an emulator drew may have its top row or its bottom row first (mGBA's has the bottom first, melonDS's the top). So the library measures both.

About once a second (`PROBE_INTERVAL`), and whenever the window or the picture changes size, the library makes the program's own draw a second time. The second draw goes into a texture of the library's as large as the window, with a pattern bound in the picture's place: black, except for one screen of the picture, which gets brighter from its row 0 to its last row. The rectangle that comes out lit is where the program shows that screen, and the direction in which it gets brighter says which row is on top. The pixels are read back through a pixel buffer and a fence at a later swap, so the program never waits for the graphics card. Until the first measurement has arrived, which takes a few frames, the picture is shown without the presets. A measurement that finds nothing leaves the last good one in place.

A copy with `glBlitFramebuffer` states its own rectangle and direction, so it is not measured.

### Two screens in one texture

`GAMER_SHADER_SOURCE_RES` (from `appearance.source_resolution`) is the size of **one screen** of the system, such as `256x192` for the DS or `240x160` for the GBA. With it the library does two more things:

- A picture that is a whole multiple of that size was drawn enlarged by the emulator (melonDS's OpenGL renderer at 3 times gives 768x576 for each screen). It is reduced to the native size before the presets run.
- A picture that holds two screens above each other or side by side, with a gap of less than half a screen, is split (`screen_areas`). melonDS keeps both DS screens in one 256x386 texture. Each screen gets its own copy of the presets and its own measurement, and the results are put back together in the picture's arrangement.

An emulator that keeps each screen in its own texture needs none of this; each texture is a game picture of its own (at most four at a time).

Details that matter when changing the code:

- **The lookup functions are replaced too.** melonDS loads OpenGL with `dlopen` and asks `dlsym`, and then asks `glXGetProcAddress` for the rest, so it never calls an exported function. The library's `dlsym`, `glXGetProcAddress`, `glXGetProcAddressARB` and `eglGetProcAddress` hand out the library's functions for the names it replaces, including each other's names, and pass every other name through.
- **The OpenGL state is saved and put back** around the presets and around a measurement: framebuffer bindings, program, vertex array, buffers, the first 16 texture units with their samplers, viewport, scissor rectangle, colour mask and six switches.
- **The picture is always copied into a texture of the library's own before the presets read it.** Reading melonDS's texture directly gave a black picture.
- **One renderer is kept for each OpenGL context of each thread**, because an emulator may draw each window from its own context.

## Changing the appearance during play

The library opens `$XDG_RUNTIME_DIR/gamer-shader/opengl-<pid>.sock` at the first swap and answers these requests: `load_presets` with `paths`, `set_param` with `name` and `value`, and `set_enabled` with `enabled`. The `apply` procedure therefore needs no change. Several presets are run one after the other. The answer holds the whole state, and its `status` reads `running <preset>`, `error loading <preset>: <reason>`, or `unsupported OpenGL context: <version>`.

## What it cannot do

- **A program that does not present with OpenGL is not covered.** melonDS draws its window with Qt's software painter unless `UseGL = true` is set under `[Screen]` in `melonDS.toml`. mGBA falls back to a software display when it cannot create an OpenGL one. The emulator's configuration must select the OpenGL display.
- **A program that draws its window through a framebuffer of a toolkit** (a Qt `QOpenGLWidget`) never draws the picture into framebuffer 0, so the library does not see the draw. No emulator tested does this; the trace tool shows it.
- **A picture shown on its side** (a DS layout rotated by 90 degrees) is not measured and gets no presets.
- **Two screens shown at different sizes** both get the presets, but the smaller one is enlarged and made smaller again, which softens fine patterns such as scanlines on it.
- **The repeated draw runs the program's shader a second time.** A presentation shader that writes somewhere besides its colour output would write twice. None is known.
- **OpenGL before 3.3 and OpenGL ES before 3.0** are left alone, and the socket reports them as unsupported.
- **The replaced `dlsym` changes one behaviour:** another library's `dlsym(RTLD_NEXT, …)` is answered from the hook's place in the load order, not from that library's place. MangoHud replaces `dlsym` in the same way.

## Tests

`cargo test --release` in `opengl-shader/` checks how a picture is split into screens and how a measurement is read.

`testing/opengl-shader/guest-test.sh` runs one emulator in the guest without the hook and with it, sends each request to the socket, and takes a screenshot of each state. It does not judge the pictures. `testing/opengl-shader/top-half.slangp` tints the top half of its input and exists to show which rectangle a preset was given and which way up.

Tested on 2026-12-15 in the Mac guest (6 CPUs, library built in the guest from commit `4c96e9b`). Each result was read from the screenshot's pixels by position: a grid of mean brightness for the tint, and the brightness of every pixel row for the scanlines. Nobody has looked at the pictures by eye yet.

| Program | What the library found | Result |
| --- | --- | --- |
| mGBA 0.10.5 from Arch's `mgba-qt` package, 240p Test Suite | One 240x160 picture, shown 834x556 with its bottom row first | The tint covers exactly the top half of the game's picture; the bars beside it and the menu bar are unchanged. The scanline preset gives a row profile that repeats every 3.5 pixels, which is 556 / 160. `set_enabled false` gives the picture of the run without the hook. |
| melonDS 1.1 AppImage, `UseGL = true`, software renderer, `GAMER_SHADER_SOURCE_RES=256x192` | One 256x386 picture split into two screens, each shown 370x278 with its top row first | The tint covers the top half of the top screen and the top half of the bottom screen. The scanline preset changes the rows, but in this window each DS line is only 1.45 pixels high (278 / 192), so the scanlines cannot be told apart and show as a pattern that repeats every 3.2 pixels. A window at least twice as high is needed to judge them. |
| The same with melonDS's OpenGL renderer at 3 times | One 768x1158 picture, split and reduced to 256x192 for each screen | The same pictures as with the software renderer. |

Not tested: the picture by eye, frame rate and stream latency with the presets on, the library as built by `image/Dockerfile`, the Windows guest, an OpenGL ES program, a Wayland-native program, Dolphin's OpenGL backend (Dolphin showed a black window with the only test file at hand, with and without the hook), and any other DS layout than the default.
