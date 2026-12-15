# Finding one Vulkan picture for vkSlang

`VK_LAYER_GAMER_picture` is an optional Linux Vulkan layer. It observes the emulator's submitted draws and sends the measured rectangle to the unmodified vkSlang in the guest. It does not create a second renderer, copy pixels or queue another frame. Enable it only for a single picture with expendable black borders. The [measurements and limitations](../docs/research/vulkan-game-picture.md) explain why.

## Build and run

Use GCC, libc and Vulkan headers (`vulkan-headers` on Arch). Run these commands from `vulkan-picture/`. The test uses a temporary Unix socket and does not need a GPU.

```sh
build=$(mktemp -d)
cp VkLayer_GAMER_picture.json "$build/"
gcc -std=gnu11 -O2 -Wall -Wextra -Werror -pthread -shared -fPIC picture.c -o "$build/libgamer_picture.so"
gcc -std=gnu11 -O2 -Wall -Wextra -Werror -pthread test.c -o "$build/test"
"$build/test"
```

Use the application user's normal `XDG_RUNTIME_DIR`. Replace the preset, resolution and `program` with the values for the game. Set these variables on the emulator process only. The guest already has vkSlang as an implicit layer. The command below adds the picture layer explicitly and replaces any existing explicit layer search path and list.

```sh
ENABLE_VKSLANG=1 VKSLANG_PRESET=/tmp/sl/scanline.slangp VKSLANG_SOURCE_RES=640x480 \
    VK_LAYER_PATH="$build" VK_INSTANCE_LAYERS=VK_LAYER_GAMER_picture program
```

## Which picture is selected

`layer.h` shares the recording and submission hooks with the [diagnostic layer](../scripts/research/vk-draw-trace/). The production layer records geometry instead of trace text. Per presented image, it examines the first submitted render pass or dynamic rendering scope with that swapchain colour or resolve target. Later scopes are ignored. In the guest one of those later scopes belongs to vkSlang itself.

1. The first draw must be a direct `vkCmdDraw` of three vertices and one instance. The scope must have one swapchain target. Viewport and scissor zero must both be set in the scope. After normalizing negative viewport height they must agree exactly and fit inside the render area and image. A full-window match needs no crop.
2. Later indexed draws are allowed as possible overlays. Another recognized direct or indirect draw, a secondary executing in the scope or a nonzero viewport or scissor index disqualifies the scope. This is deliberately stricter than taking the intersection of two different rectangles.
3. Three consecutive presentations of the same non-full rectangle request a crop. The worker sends `set_source` only when the requested framing changes, retrying failed exchanges. A missing match or a swapchain change requests `full` if the layer had requested a crop. When several swapchains exist across any tracked devices, the layer keeps full framing because vkSlang has a single process-wide setting.

The worker uses `$XDG_RUNTIME_DIR/vkslang/<pid>.sock` and checks the peer process ID. No socket operation holds the Vulkan hook lock. A missing socket cannot stop presentation. The worker retries after one second. On unload the layer joins the worker. The worker uses 200 ms socket timeouts. Applying a new rectangle is asynchronous, so a few frames can show the previous framing. vkSlang itself waits for its filter fences and rebuilds source images when settings change.

## Limits

- `VKSLANG_SOURCE_RES=WxH` supplies the input resolution, not an estimate from the viewport. Without a size, `native` uses the region's swapchain dimensions. Divisors, unsupported sizes and malformed values disable automatic framing. This layer owns `set_source`, which replaces all source settings with the two rectangles, the resolution and vkSlang defaults. Do not combine it with custom framing, scale, duplication, source filters or another source controller.
- The layer measures a destination, not the emulator's input texture. A game can place the picture with vertices inside a full-window viewport. An allocation, an internal upscale and the native pixel grid can all differ. Changing console resolution during play requires a new source size.
- vkSlang shades text over the picture and clears everything outside it. Two screens, a second view drawn with indices, separate passes, static viewports, transfer-only presentation and GPU-generated draws cannot be identified reliably. An unsupported layout can still resemble a valid draw. Leave this opt-in layer off for those layouts.
- The observer follows host submission order, not cross-queue GPU dependencies. It does not interpret shaders or descriptor contents. The trace limits on tracked attachment indices and targets also apply here. The measured guest result covers Dolphin on one Mac only.
