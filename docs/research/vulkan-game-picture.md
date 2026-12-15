# Finding the game's picture in a Vulkan emulator

**The pinned vkSlang can crop and position one picture. It cannot take the game's texture as input.** A crop can align scanlines for a single picture of known resolution, but the crop still includes anything the emulator has drawn over the game. Cropping to one screen of a dual-screen game can erase the other screen.

## What the image already ships

I checked out `Ataraxsys/vkSlang` at `061ebe2f2359a43b61e63454510b8bfc868f04ca`, the pin in `image/Dockerfile:115–122`. The licence is Mozilla Public License 2.0 (`Cargo.toml:8` and `LICENSE:1`). Unless otherwise noted the paths below are under `crates/vkslang/src/` at that commit.

* `lib.rs:31–51,61–116` negotiates the loader interface and intercepts `vkGetInstanceProcAddr`, `vkGetDeviceProcAddr`, `vkCreateInstance`, `vkDestroyInstance`, `vkCreateDevice`, `vkDestroyDevice`, `vkGetDeviceQueue`, `vkGetDeviceQueue2`, `vkCreateSwapchainKHR`, `vkDestroySwapchainKHR` and `vkQueuePresentKHR`. There is no draw, descriptor, command buffer recording or application queue submission hook.
* `hooks.rs:352–355,389–425,491–510` checks for colour attachment and transfer source support, adds those usage flags and obtains the swapchain images. `hooks.rs:541–601` synchronizes the controls at present, takes the application's swapchain and image index pairs, then calls `render` for each. The first filter submission consumes the application's wait semaphores. The forwarded present waits on the filter's semaphores instead. Extra presentations are optional (`hooks.rs:603–613`).
* `render.rs:1193–1201,1227–1298,1408–1450` reads the selected **already composed** swapchain image, with a staging path for format handling. `vkCmdCopyImage` copies the source rectangle if the sizes match. Otherwise `vkCmdBlitImage` resamples the rectangle into a layer-owned image. Optional pixel duplication uses a second blit (`render.rs:1452–1497`). No emulator image view is passed to the filter chain.
* `render.rs:1577–1597` calls `active.chain.frame` with that source image and a viewport on the **same swapchain image**. The final pass clears the outside area and vkSlang repaints bars opaque black when possible (`render.rs:1549–1550,1599–1604,1651–1676`). It transitions back to `PRESENT_SRC_KHR` and submits the commands with `vkQueueSubmit` (`render.rs:1679–1735`). This works on the current frame, not a readback of the previous one.

`VKSLANG_SOURCE_RES` sets the size of the filter input before optional duplication. `native` means the selected region's size in swapchain pixels, not the console's resolution. `320x240` sets a fixed size. `/2`, `1/2` and `50%` divide both dimensions by two, rounding to at least one pixel. The default filter is nearest. See `config.rs:54–59,142–166,240–261,468–486` and `render.rs:357–394`. Rescaling a previously filtered or upscaled picture cannot recover the original texels.

`VKSLANG_SOURCE_RECT` chooses the region to read and `VKSLANG_DISPLAY_RECT` independently chooses where to draw. Both accept `full`, an aspect ratio or an explicit `X,Y,WxH` in swapchain pixels. Both default to `full`. Source and display scales are separate. See `config.rs:169–187,240–248,272–298,498–546`. For example, if measurements show a 960 by 720 picture at (160,0) in a 1280 by 720 window, set **both** rectangles to `160,0,960x720`. Setting only the source rectangle stretches the crop over the window.

## What a second layer could send

Protocol 15 uses `$XDG_RUNTIME_DIR/vkslang/<pid>.sock`. Each JSON line gets one reply containing the current state or an error. See `crates/vkslang-ipc/src/lib.rs:1–56,161–227,322–333` and `ipc.rs:68–123`. Gamer sets `VKSLANG_SOURCE_RES` in `procedures/launch.py:42–43`. `procedures/apply.py:54–58` sends the first three commands below. The values here are examples, not a measured layout.

```json
{"cmd":"load_presets","paths":["/example/scanlines.slangp"]}
{"cmd":"set_param","name":"strength","value":0.5}
{"cmd":"set_enabled","enabled":true}
{"cmd":"get_state"}
{"cmd":"reset_params"}
{"cmd":"set_source","source":{"rect":"160,0,960x720","display":"160,0,960x720","res":{"mode":"fixed","size":[320,240]}}}
{"cmd":"set_hdr","hdr":{"brightness_nits":200.0,"expand_gamut":0}}
{"cmd":"set_subframes","subframes":1,"black":false}
{"cmd":"capture","max_width":640}
```

`load_presets` starts a background load. `capture` requests a later snapshot, not an input image. `set_source` replaces the whole settings object, so preserve existing `filter`, `duplicate`, `source_scale` and `display_scale` values if needed. It is process-wide. A change increments `source_gen` (`ipc.rs:106–114`). At the next sync vkSlang waits for its outstanding frame fences and rebuilds the source images for **all** swapchains (`render.rs:896–907,939–943`).

A separate layer **above** vkSlang could send `set_source` on a layout change and wait for the reply before forwarding that same present, provided no other writer races it. Below vkSlang, that present is already filtered. The socket is useful for a controlled single-window experiment, not a per-draw interface. Blocking on the socket and rebuilding sources can stall presentation. Sending asynchronously risks applying the wrong rectangle. No command takes a `VkImage`, a swapchain identity, a list of regions or a request to preserve pixels outside the display. Do not run two layers that both shade the same frame.

## Which design to try

**Measure composition first. Use a measured rectangle only for a single confirmed picture with a known row count and expendable borders.** For the general solution, substitute a filtered image before composition on supported draws. Leave ambiguous frames alone rather than treating the window, the first draw or a centred aspect ratio as the game's picture.

There is a specific reason to measure the first draw, not a rule that identifies it. In `dolphin-emu/dolphin` at `a33da0457293a4eafff6f7f2aabd86c739f4b58c`, `Source/Core/VideoCommon/Present.cpp:874–902,937–972` binds the backbuffer, draws the picture if available and then draws the interface. Stereo can use two draws. `VideoCommon/PostProcessing.cpp:590–604` sets the converted destination viewport and scissor and draws three vertices. `VideoCommon/AbstractGfx.cpp:99–105` sets both from the same rectangle. `VideoBackends/Vulkan/StateTracker.cpp:406–409` emits dirty dynamic state and `VideoBackends/Vulkan/VKGfx.cpp:586–598` issues the draw. This is source evidence, not proof of the guest's build, game or layout.

For a crop experiment, match **submitted** scopes to the presented image. Compare every draw, not just the first. Normalize negative viewport heights and intersect with the scissor, render area and image bounds. A viewport describes a coordinate transform and a scissor limits drawing. Neither proves coverage. A shader can position two quads in a full-window viewport. A clear, menu, overlay, second screen, intermediate target or transfer-only presentation can defeat the inference. Check screenshots and the trace across resizes and gameplay changes. If the picture is one uninterrupted region and the rest is black, test both explicit rectangles and a known source size on stock vkSlang first. This can align rows but still shades overlaid text. A size supplied once cannot follow a game that changes video modes.

For actual substitution, the important boundary is **before the composition render pass starts**, not present time. A Vulkan draw records commands, unlike the OpenGL hook's immediate substitution. By the time a layer observes a draw, the render pass may already be recorded. A submitted command buffer cannot be edited in place. A separate submission before the emulator's buffer is too early if that same buffer produces the texture.

1. Track image creation, views and subresources, writes, layout transitions, render targets, pipeline layouts and descriptor bindings. Identify repeated producers sampled during composition. Track candidates independently so two screens can have different resolutions and separate filter histories. A 400 by 240 texture and a 320 by 240 texture need not fill their allocations. Neither allocation sizes nor update rates prove the active texture coordinates, native resolution or screen identity.
2. Start with a single primary recording on one graphics queue and immutable, fully understood bindings. Defer forwarding a supported composition scope until its draws are known, owning copies of command arguments. Record the filter after the producer and its required dependencies, outside rendering, using a separate output image. Replay the scope in order with a compatible layer-owned descriptor set for the selected draw, then restore application state. Preserve layout, synchronization, lifetimes and dynamic offsets. Keep resources alive across command buffer reuse and in-flight submissions. If the source is not ready at scope entry or any command cannot be replayed exactly, forward the original scope unchanged.
3. Recording order is not execution order. A secondary can continue a render pass and execute repeatedly under different primaries. Do not assume that the secondary inherits the primary's viewport or descriptor sets. Ordinary descriptor updates can invalidate recorded buffers. Update-after-bind descriptors can change after recording, and dynamic indexing can select a different image at execution. A descriptor write is not evidence of a sample. Do not edit the application's sets or freeze unknown bindings. Skip unsupported secondaries, mutable or bindless resources, unresolved dependencies and ambiguous draws. Replaying every Vulkan command for arbitrary applications would be a large and fragile project.

For the state and descriptor rules, see `KhronosGroup/Vulkan-Docs` at `5adf3d5f0c06dabf6c532aa263d2dcade334341a`, `chapters/cmdbuffers.adoc:29–48` and `chapters/descriptorsets.adoc:2997–3006,4700–4717`.

Keep the tracer independent. A production substitution layer would need its own librashader integration with vkSlang disabled, or an upstream vkSlang extension. A smaller upstream experiment would accept per-image regions in-process, preserve other pixels and reuse resources when only offsets change. Multiple regions require independent chains and history. Neither a rectangle API nor a private fork alone solves pre-composition substitution. Establish representative traces, same-frame tests and performance measurements before committing to either renderer. No extra frame should be queued. The uncapped target of over 130 frames per second needs measurement on the guest with tracing off.

## Running the diagnostic layer

Build in a temporary directory with GCC and `vulkan-headers`. Run from the repository root. Replace `program` and its arguments with the normal guest command for a Vulkan application. Set the environment on that command, not on the entire desktop session.

```sh
trace=$(mktemp -d)
source_dir=scripts/research/vk-draw-trace
cp "$source_dir/VkLayer_GAMER_draw_trace.json" "$trace/"
gcc -std=gnu11 -O2 -Wall -Wextra -Werror -fPIC -shared -pthread "$source_dir/vktrace.c" -o "$trace/libvktrace.so"
gcc -std=gnu11 -O2 -Wall -Wextra -Werror -pthread "$source_dir/test.c" -o "$trace/test"
"$trace/test"
DISABLE_VKSLANG=1 VK_LAYER_PATH="$trace" VK_INSTANCE_LAYERS=VK_LAYER_GAMER_draw_trace \
    VKTRACE_START=120 program 2>"$trace/stderr.log"
```

The layer prints three consecutive presentations per swapchain to standard error. The default first index is 120, counting from zero. The index restarts on swapchain recreation. Disable other overlays while measuring. The layer adds no GPU commands or waits, but locks and formats diagnostic text on the CPU even outside those three frames. Do not benchmark with the layer enabled.

The tracer follows `vkGetSwapchainImagesKHR`, views, framebuffer attachments and colour or resolve slots across subpasses. It also accepts imageless framebuffers and dynamic rendering. It saves events per command buffer, copies secondary events at `vkCmdExecuteCommands` and associates scopes with the target image at `vkQueueSubmit` or `vkQueueSubmit2`. A reused recording contributes once per submission. Presenting one image does not discard another image's pending events.

These are **host calls**, not GPU timestamps. The log assumes successful submissions and presents and does not reconstruct ordering between independent queues. It counts direct, indexed and indirect draw calls, not the GPU's indirect draw counts, mesh shader commands or generated commands. The trace groups subpasses by render pass. It prints dynamic viewport and scissor commands issued inside each scope, not static pipeline values or state set earlier. `no matching scopes` can mean a transfer to the swapchain, not a blank frame. The tracer handles the first 64 attachment indices and up to 16 swapchain images per scope. Event text stops growing after about 64 KiB per scope or presented image. It deliberately does not report sampled extents because a descriptor alone cannot establish what a shader actually sampled.

## What ran

I built and ran the layer in a temporary Debian arm64 container in the development workspace with GCC 12.2, Vulkan headers 1.3.239, Xvfb and Mesa llvmpipe. `test.c` passed with warnings as errors and separately with AddressSanitizer and UndefinedBehaviorSanitizer. The test simulates dynamic resolves, secondary reuse, submission through `vkQueueSubmit2`, independent image presentation and imageless attachments. The loader smoke test used `xvfb-run -a vkcube --width 640 --height 360 --c 125` with the layer enabled. It printed presentations 120 through 122. This is the first one:

```text
vktrace: swapchain=1 frame=120 image=0
  pass area=0,0 640x360
    viewport[0]=140,0 360x360
    scissor[0]=0,0 640x360
    CmdDraw
    draws=1
```

A separate six-frame run with `VKTRACE_START=1` printed only frames 1 through 3. These are **vkcube** results, not emulator measurements. The trace and [automatic framing layer](../../vulkan-picture/README.md) now share `vulkan-picture/layer.h`. Build the tracer from the checkout rather than copying `vktrace.c` alone.

## Dolphin on the Mac guest, 2026-12-15

I ran Dolphin 2609-380 (JITARM64, Vulkan) in the existing six-CPU Arch arm64 guest. I downloaded `apps/240pSuite/boot.dol` from the Open Shop Channel's `240pSuite` package. The SHA-256 was `ea2d8c109c3d9d05eb85d4882e887ea754bd9d0cfa215713bd9b987ec13d36bf`. The Wii 240p Test Suite showed a non-black screen with a dialogue and character. I used `-v Vulkan -C Dolphin.Analytics.PermissionAsked=True -C Graphics.Settings.AspectRatio=2 -b -e /tmp/emu/240pSuite.dol` with an isolated Dolphin user directory. I used `640x480` as the requested filter input, not as a measured native size of this screen.

### Trace and pixel edges

With vkSlang disabled and `VKTRACE_START=300`, the windowed trace was:

```text
vktrace: swapchain=2 frame=300 image=0
  pass area=0,0 1078x578
    viewport[0]=187,0 704x578
    scissor[0]=187,0 704x578
    CmdDraw
    viewport[0]=0,0 1078x578
    scissor[0]=0,0 1078x578
    CmdDrawIndexed
    scissor[0]=11,11 700x27
    CmdDrawIndexed
    draws=3
```

The last draw retained the full-window viewport. Frames 301 and 302 had the same structure. After Hyprland fullscreen, frame 301 on swapchain 3 had area `0,0 1120x620`, viewport and scissor `183,0 755x620` and just one `CmdDraw`. Stretch (`Graphics.Settings.AspectRatio=3`) made the first viewport and scissor `0,0 1078x578` in the tiled window. When I enabled both stock vkSlang and the tracer, a separate full-window filter pass followed the application's three draws. This is why the observer uses the first submitted scope.

Much of the suite's own background is black. Its non-black silhouette cannot distinguish the image edge from the bars. For the edge measurement only, I repeated the runs with a temporary Dolphin postprocessing shader that maps RGB to `0.5 * RGB + 0.4`. This makes black game pixels grey (green 102) without changing the bars. The first draw retained the same rectangle. The 2240 by 1240 desktop shows each swapchain pixel twice in each direction. The window origin was (21,21) in logical pixels. In `vk-edges.png`, `grid.py` across screenshot columns 412 through 419 at y=500 gave `0 0 0 0 102 102 102 102`. Across 1820 through 1827 it gave `102 102 102 102 0 0 0 0`. Both edges match the first draw exactly: `2*(21+187)=416` and `2*(21+187+704)=1824`. Fullscreen at origin (0,0) gave the same transitions at 366 and 1876 in `vk-edges-full.png`. Stretch filled the window in `vk-edges-stretch.png`.

### Stock vkSlang and automatic framing

With no trace layer, I manually sent `set_source` with both rectangles `187,0,704x578` and fixed size `[640,480]`. The socket reported picture `[704,578]` and input `[640,480]`. With the same grey reference background, `vk-stock-top.png` gave green 51 through screenshot row 619 and 102 from row 620 at x=500–699. Outside the display, both black bars stayed black. However, in `vk-stock-off-late.png` the FPS overlay in the right bar gave green samples 12, 24, 17 and 26. With the filter active those cells were all zero (`vk-stock-on-late.png`). The part of a startup message that crossed into the picture remained there and was tinted. This is **not** overlay preservation.

I built `vulkan-picture/` and ran its socket test in the guest with GCC 16.1.1 and Vulkan headers 1.4.363. I then enabled the automatic layer alongside vkSlang, without the tracer or manual rectangle commands. The socket reported `187,0,704x578`, then `183,0,755x620` fullscreen, then `187,0,704x578` on return. A floating resize gave `70,0,1461x1200` and stretch gave `full`. `vk-auto-top.png` and `vk-auto-full-top.png` showed the same edge positions and 51/102 split as manual framing. With the grey reference removed, `vk-plain-top.png` and `vk-plain-lines.png` showed the suite itself.

The scanline check used `grid.py` with zero rows to obtain the complete green profile of a uniform vertical strip. I counted one sample per pair of duplicated screenshot rows. The preset computes approximately `480 * 0.9995 * 1.0001` cycles per picture. A 578-row swapchain cannot resolve 480 cycles: the strongest measured frequency was **98 cycles** (578 minus about 480), not 480 distinct visible scanlines. Both the stock and automatic runs gave 79–110 green and a peak amplitude of 14.4. The unfiltered strip was a constant 102. Fullscreen gave **140 cycles** across 620 swapchain rows. Those are aliases, not proof that all native rows can be resolved at that window size.

To remove that ambiguity I resized to 1600 by 1200 at desktop origin (0,0). Only the top 600 logical rows were visible. The measured picture was `70,0,1461x1200`. On x=280–579 at screenshot row 300, both `vk-large-stock.png` and `vk-auto-large-lines.png` began `108 108 87 87 92 92 105 105 79 79`, then repeated the sequence. The strongest frequency was **240 cycles in the visible 600 logical rows**, or five screenshot rows per cycle. That matches 1200/480 logical rows per cycle at 2x scale. This verifies the configured grid, not the original console's texel alignment.

On the suite screen without the grey reference, `Dolphin.Core.EmulationSpeed=0.0` and the automatic layer with `scanline.slangp` gave three vkSlang `source_fps` readings of 387.1, 392.3 and 388.1. Those are presentation rates on this screen, not gameplay benchmarks or a latency measurement. I did not test other games, GPU vendors, real secondary or dynamic rendering paths, two screens or stream latency. The Mac screenshots are under `~/gamer-build/shots/vk-*.png`.
