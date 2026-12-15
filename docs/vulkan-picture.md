# The Vulkan picture layer

`vulkan-picture/` builds `libgamer_vulkan_picture.so`. The image installs it in `/usr/lib/gamer/` and installs its manifest in `/usr/share/vulkan/implicit_layer.d/`. The layer measures **one rectangle in the emulator's window** and tells stock vkSlang where to read and draw. Unlike the [OpenGL hook](opengl-shader.md), it never intercepts the game's texture.

## How it works

`launch` with an `appearance` and without `opengl: true` sets `ENABLE_VKSLANG=1`, `ENABLE_GAMER_VULKAN_PICTURE=1` and `VKSLANG_PRESET`. Set `appearance.source_resolution` to the game's resolution, such as `640x480`, to give the preset that input size. Without it, vkSlang uses the rectangle's dimensions in swapchain pixels. Set `DISABLE_GAMER_VULKAN_PICTURE=1` to leave vkSlang alone.

The swapchain holds the images an application presents to the window. For each image, the layer follows submitted command buffers to the first render pass or dynamic rendering scope that writes or resolves colour to that image. The first draw must be a direct draw of one triangle with one instance. The viewport and scissor must be set in that scope and agree after accounting for a negative viewport height. The rectangle must fit inside both the render area and the image.

Later indexed draws can be overlays. A second direct draw, an indirect draw, another viewport or scissor index, or a secondary command buffer in that scope rules out the crop. A later scope is ignored. This matters when vkSlang is above the observer in the loader's call chain, because the observer then also sees vkSlang's own pass. In the opposite order the observer sees only the application's work before forwarding the present.

After three matching presentations a worker sends `set_source` to the process's vkSlang socket. It sets `rect` and `display` to the same rectangle and passes the fixed `VKSLANG_SOURCE_RES` when supplied. A missing match or a swapchain change cancels a previous crop. Multiple swapchains share one control socket, so the layer requests full framing rather than choosing a window. The render thread never waits for the socket. No frame is queued by the observer, but layout changes can take several frames to reach vkSlang. vkSlang waits for its filter fences and rebuilds source images when framing changes.

## What it cannot do

- **It cannot preserve overlays.** vkSlang clears everything outside the rectangle. Dolphin's FPS text in the black bar disappeared. Emulator text inside the picture gets shaded too.
- **It cannot separate two screens.** Two direct picture draws in one scope fall back to the whole window. So does a picture placed by vertices under a full-window viewport. An indexed second picture or a picture in another pass can be mistaken for an overlay or missed entirely. Disable automatic framing for those layouts.
- **It cannot infer native rows.** A preset can resample the composed picture but cannot undo the emulator's filtering. The scanline result depends on `source_resolution` and the window height before desktop scaling. A window only 578 pixels high cannot show 480 distinct bright and dark line pairs.
- **It cannot share source controls.** `set_source` resets other framing, duplication and filter settings to their defaults. Unsupported resolution formats disable automatic framing. Changing video modes does not change the supplied native size.
- **It cannot recover a missing Vulkan dispatch table.** A missing command record still forwards the call through the device. Without a device or instance record or downstream entry point, the layer skips a void call or returns an error or null. Invalid application handles are not safe to inspect.

## Tests

Tested on 2026-12-15 with Dolphin 2609-380 on Vulkan and the Wii 240p Test Suite, in the six-CPU Mac guest, with the library built in the guest. Nobody has looked at the pictures by eye yet; each result was read from screenshot pixels by position. The desktop showed each window pixel twice in both directions. The [research record](research/vulkan-game-picture.md) gives the trace, test picture and row profiles.

| Check | Result |
| --- | --- |
| Both implicit layers, with `top-half.slangp` and fixed `640x480` | The loader placed vkSlang above the observer. The measured rectangle changed from `187,0,704x578` to `183,0,755x620` on fullscreen. At screenshot x=416 and x=366 respectively, green was 51 above y=620 and 102 below. The adjacent bar was zero. |
| Scanlines with the earlier explicit observer | At 1200 window rows, the visible 600 rows contained 240 cycles. At 578 and 620 rows the profile showed aliases of 98 and 140 cycles. |
| Uncapped Dolphin with no preset and vkSlang off | Three successive three-second intervals of Dolphin's `render_times.txt` were sampled after eight seconds. With no observer the rate was 396.99, 397.83 and 398.52 fps. The old observer gave 397.78, 397.32 and 393.28 fps. The new one gave 399.93, 395.83 and 401.36 fps. The suite is too light to distinguish these rates. |
| One million non-swapchain draws using the first of 500 allocated handles | The old list lookup took 369.367, 371.687 and 367.983 ms. The new hash table and per-thread cache took 2.002, 1.973 and 1.962 ms. This is the worst list position and a warm cache, not an emulator workload. |

Not tested: a complete new image, a second GPU vendor, Windows or Linux hosts, other Vulkan emulators, reversed implicit order, stream latency or the 95% frame-rate target in demanding gameplay.
