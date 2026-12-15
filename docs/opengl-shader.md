# The OpenGL shader hook

`opengl-shader/` builds `libgamer_opengl_shader.so`, which the image installs in `/usr/lib/gamer/`. It draws the session's RetroArch shader presets (`.slangp`) in an emulator that presents its picture with OpenGL. vkSlang does the same for an emulator that presents with Vulkan, and cannot see an OpenGL program, because vkSlang is a Vulkan layer.

## Why Gamer has its own library for this

No existing project was found that does this (searched GitHub on 2026-12-14 for a library that replaces `glXSwapBuffers` or `eglSwapBuffers` and draws with librashader). Two routes without code of our own were tried first and dropped:

- **Zink**, Mesa's OpenGL-on-Vulkan driver, so that vkSlang sees the emulator. `glxgears` worked after Mesa patch 0007, but the mGBA AppImage could not start its OpenGL display under Zink, and Zink drew `glxgears` at about 630 frames per second against about 3,900 on the guest's normal OpenGL driver.
- **gamescope**, the route vkSlang's README names. Every run in the Mac guest stopped at an assertion in `CVulkanTexture::BInit`, before a window opened. gamescope also shows one window only, which rules out melonDS with its two screens in two windows.

The library is about 600 lines. All shader work is done by the `librashader` crate, the same shader runtime that vkSlang uses.

## How it works

`launch` with `appearance.opengl: true` adds the library to `LD_PRELOAD` and sets `VKSLANG_PRESET`. The library replaces `glXSwapBuffers` and `eglSwapBuffers`. Before each real swap it copies the window's back buffer into a texture, runs the presets over the texture, and copies the result back into the back buffer. The frame that the emulator was about to show is the frame that gets the shader, so no frame of delay is added. The emulator keeps the guest's normal OpenGL driver, and every window of the emulator gets the pass.

Three details matter when changing the code:

- **`dlsym` is replaced too.** melonDS loads OpenGL with `dlopen` and asks `dlsym` for `glXSwapBuffers`, so it never calls the exported function. The library's `dlsym` hands out its own swap functions for those names and passes every other name through.
- **The OpenGL state is saved and put back** around the pass: framebuffer bindings, program, vertex array, buffers, the first 16 texture units with their samplers, viewport, colour mask and six switches.
- **The picture is turned over on the way in and on the way out**, because librashader takes row 0 as the top of the picture and an OpenGL window keeps its bottom row first. `testing/opengl-shader/top-half.slangp` tints the top half red and exists to check this.

`VKSLANG_SOURCE_RES` (from `appearance.source_resolution`, such as `240x160`) reduces the window's picture to that size before the presets run, so a preset sees the game's own pixels as it would inside the emulator. This is right only when the game's picture fills the window.

## Changing the appearance during play

The library opens `$XDG_RUNTIME_DIR/vkslang/opengl-<pid>.sock` at the first swap and answers vkSlang's requests: `load_presets` with `paths`, `set_param` with `name` and `value`, and `set_enabled` with `enabled`. The `apply` procedure therefore needs no change. Several presets are run one after the other. The answer holds the whole state, and its `status` reads `running <preset>`, `error loading <preset>: <reason>`, or `unsupported OpenGL context: <version>`.

## What it cannot do

- **A program that does not present with OpenGL is not covered.** melonDS draws its window with Qt's software painter unless `UseGL = true` is set under `[Screen]` in `melonDS.toml`. mGBA falls back to a software display when it cannot create an OpenGL one. The emulator's configuration must select the OpenGL display.
- **The presets see the window, not the game's picture.** The window may hold a menu bar or black bars beside the picture, and the pass covers those too.
- **OpenGL before 3.3 and OpenGL ES before 3.0** are left alone, and the socket reports them as unsupported.
- **The replaced `dlsym` changes one behaviour:** another library's `dlsym(RTLD_NEXT, …)` is answered from the hook's place in the load order, not from that library's place. MangoHud replaces `dlsym` in the same way.

## Tests

`testing/opengl-shader/guest-test.sh` runs one emulator in the guest without the hook and with it, sends each request to the socket, and takes a screenshot of each state. It does not judge the pictures.

Tested on 2026-12-14 in the Mac guest (image `local-8fa5cf1`, library built in the guest), by comparing average colours of the screenshots:

| Program | Context | Result |
| --- | --- | --- |
| melonDS 1.1 AppImage with `UseGL = true` | GLX, OpenGL 4.1 core | Red tint on the top half only; `set_enabled false` gave a picture identical to the run without the hook; the scanline preset, two presets together and `set_param` each changed the picture. |
| mGBA 0.10.5 from Arch's `mgba-qt` package | GLX, OpenGL 4.1 core | The same results. With `VKSLANG_SOURCE_RES=240x160` the pass also ran. |
| `glxgears`, uncapped | GLX | 4,071 frames per second without the hook, 1,783 with the scanline preset, 4,375 with the hook loaded and no preset. |
| mGBA 0.10.5 AppImage | EGL, OpenGL ES 3.0 | Not a valid test: this AppImage shows a black window in the guest with or without the hook (it logs `Unrecognized OpenGL version`; it bundles its own `libGLESv2.so.2`). With that file removed it shows the game, but through its software display. |

Not tested: the picture by eye, the stream latency with the pass on, the library as built by `image/Dockerfile`, the Windows guest, a working OpenGL ES program, and a Wayland-native program.
