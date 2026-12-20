# The Vulkan shader layer

`vulkan-shader/` builds `libgamer_vulkan_shader.so`, an implicit Vulkan layer that the image installs in `/usr/lib/gamer/` with the manifest `VkLayer_GAMER_shader.json`. The layer draws the session's RetroArch shader presets (`.slangp`) over the game's picture in an emulator that presents with Vulkan. The [OpenGL shader hook](opengl-shader.md) does the same for an emulator that presents with OpenGL. Both use the `librashader` crate for all shader work, and both take their control socket and their rule for dividing a picture into screens from the crate in `shader-common/`.

The layer replaced two parts on 2026-12-15: stock vkSlang, and a C layer that measured one rectangle for vkSlang. vkSlang shades the finished window, so a preset saw the emulator's composed image, and two screens could not get a pass each. The new layer shades each screen before the emulator composes its window, which is what the OpenGL hook already did.

## What it does

`launch` with an `appearance` sets `ENABLE_GAMER_VULKAN_SHADER=1`, `GAMER_SHADER_PRESET` and, when given, `GAMER_SHADER_SOURCE_RES`. Nothing in the layer names an emulator. The layer follows the program's Vulkan calls and applies three general rules.

1. **Composition target.** A window image is a composition target. So is an image as large as the window that the program copies or blits whole onto the whole window, because such a copy only moves a finished window (`moves_whole_window` in `shader-common/src/areas.rs`, which the OpenGL hook uses too). A copy that enlarges its source or fills a part of the window does not make its source a composition target.
2. **Picture.** A picture is a texture that a render pass with at most 8 draws samples into a composition target, that the program writes in at least 3 frames, and that is at least 32 pixels on each side. The layer follows at most 6 pictures and forgets one that was not shown for 120 frames. Two kinds of write are not commands on the image itself, and the layer counts them too. A run of a compute shader counts as a write of every storage image bound for it: RetroArch turns a core's 16-bit picture into a 32-bit one in this way (tested with the Gambatte core on both hosts). An image with linear tiling counts as written in every frame that shows it, because the program writes such an image through mapped memory: RetroArch does this for a core with a 32-bit picture, and also for its menu, so the menu is shaded while it is open. **No test has exercised the rule for linear tiling yet.**
3. **Substitution.** When the program begins a pass into a composition target, the layer runs the presets over each picture into images of its own, inside the program's command buffer. The layer then binds copies of the program's descriptor sets in which each picture's view is exchanged for the shaded one. The program's own draws place the shaded picture, so layout, rotation, filtering and anything drawn over the picture stay the program's.

The presets run again only over a picture that the program has drawn since they last ran. Dolphin keeps three pictures and shows them in turn, and Azahar keeps two sets, so without this rule the layer would shade pictures that are not shown.

A program may sample its picture through a 2D array view, as Dolphin does for every texture. The layer then reads the first layer through a 2D view of its own and hands its result back as a 2D array view.

The preset's commands go into the command buffer the program already submits, so the layer adds no copy between GPU and CPU, no wait and no frame of delay. After its own draws the layer binds again what the program had bound: pipeline, viewport, scissor, blend constants, vertex and index buffers, push constants and descriptor sets.

## Size and turn of each screen

A preset needs to know how large a screen is shown and which way up, because a scanline preset must draw its lines along the rows that the player sees. An emulator may keep a picture turned; Azahar keeps each 3DS screen on its side. The layer cannot read this from the program's vertices and shaders in general, so the layer measures it.

About once in 60 frames for each picture, when a composition pass that showed the picture has ended, the layer repeats the program's composition draws into an image of its own, with a pattern in one screen's place whose red rises with the picture's x and whose green rises with its y. Where the pattern lands gives the shown size, and the directions in which red and green rise give one of the eight possible turns. The result is read some frames later, when the GPU has signalled an event, so nothing waits. A measurement that does not show one clean rectangle is dropped. Until a screen is measured, the screen is shaded at its own size and upright.

When one texture holds two screens, the layer measures them in turn even if only one is visible. For example, a window showing only the bottom screen gives no measurement for the top screen. The next attempt still measures the bottom screen.

### The part of a picture that is shown

An emulator can keep more in a picture than it shows. DuckStation's picture is the whole video memory of the PlayStation, 1024 by 512 texels, and the window shows only the rectangle that the game displays, such as 320 by 240. A preset must run over that rectangle and not over the whole memory, or a tint of the top half lands somewhere else.

The same measurement gives the shown part. The layer fits a straight line through the pattern's red along the middle row of the rectangle found, and through its green along the middle column. The values of the two lines at the rectangle's edges are the edges of the shown part. An edge within 0.3 texel of a texel's edge is taken to be there, and any other edge is moved outward.

A game that draws into two rectangles in turn makes the emulator show a different part in every other frame. The layer therefore keeps up to three **regions** for each screen. A measurement close to a known region refreshes that region. A measurement that overlaps known regions replaces them, because the program then changed what it displays. A region that no measurement has seen for 1200 frames is dropped. Every region is shaded in every frame, each with its own run of the presets, because the layer shades before the program's composition pass begins and cannot know yet which region that pass will show.

To find a second region quickly, the layer hashes the composition draws that show a picture: the pipeline, the push constants, the viewport, the scissor and the vertex count. When the hash is new, the layer measures in the next six frames in a row instead of waiting for the usual interval. A program that gives more than 16 new hashes within 600 frames is no longer followed in this way and is measured at the usual interval only. The interval varies between 60 and 66 frames, so that a measurement does not always meet the same one of two alternating frames.

`GAMER_SHADER_SOURCE_RES` is the size of **one screen** of the system, such as `256x192`. With it the layer divides a picture that holds two screens, and reduces a picture that the emulator enlarged, by the same rule as the OpenGL hook (`shader-common/src/areas.rs`).

## Control socket

The layer opens `$XDG_RUNTIME_DIR/gamer-shader/vulkan-<pid>.sock` and answers `load_presets` with `paths`, `set_param` with `name` and `value`, and `set_enabled` with `enabled`. The `apply` procedure uses these requests for every program, whichever library answers.

Both renderers report `applied` for the settings used by a completed frame, not the settings selected for the next one. Loading a new preset clears the old status. If the renderer cannot confirm the load before the two-second deadline, `applied` stays false. An error can be reported with `applied` true and `ok` false. Check both fields before accepting a change. Neither field verifies which pixels the preset shaded.

## Known gaps

These are general Vulkan features that the layer does not follow yet. None is a rule about one emulator.

- A program whose picture is not recognised is not shaded at all. vkSlang shaded the whole window in that case.
- A program that copies or blits its picture into the window, enlarged or into a part of it, is not shaded: the layer has no step that shades the source of such a copy, as the OpenGL hook has. No emulator tested presents in this way on Vulkan.
- The measurement uses the pattern alone, without the black, grey and white references that the OpenGL hook adds. A program that exchanges colour channels or mixes the picture with another one on Vulkan gives no measurement and is shaded whole and upright.
- RetroArch keeps one picture for each window image and shows them in turn, so the layer holds three copies of the presets for it.
- A compute shader that gets its storage images through pushed descriptors is not followed, only one that gets them through a bound descriptor set.
- RetroArch does not pass on what the layer prints to standard error, so `GAMER_VULKAN_SHADER_DEBUG` shows nothing for it. Use the trace file, which also says for each sampled texture why it is not a picture.
- The measurement runs only for a composition pass with one sample per pixel and colour attachments only, which is either a classic render pass with one subpass or dynamic rendering without flags or a view mask. A program that composes with multisampling, several subpasses or a depth attachment is shaded at the picture's own size, whole and upright.
- A game that draws into two rectangles of one picture in turn costs two runs of the presets in each frame, of which only one is shown. Measured only as a count of runs, not as frame time.
- While DuckStation shows a message over the game, it draws the game into an image of the window's size first, and that image becomes the picture. The presets then run at the window's resolution until the message is gone, so a scanline preset is wrong for those seconds. The layer does not follow a picture back through such a step, because the same rule would pick the wrong texture in Dolphin and Azahar.
- The image that holds the shaded regions of a picture is at most 8192 texels on a side, so a picture that the emulator enlarged beyond that is softened.
- Push descriptors (`vkCmdPushDescriptorSetKHR`) and descriptor update templates are followed since 2026-12-16. A slot of a command buffer holds either a bound descriptor set or the descriptors that the program pushed, and the layer exchanges the picture's view in the pushed descriptors themselves, with no copy of a set. PCSX2, Ryujinx and RetroArch's Vulkan driver use these calls. Only unit tests have run so far; no emulator has been run with the change. The Vulkan 1.4 core names of the push calls, and the `2KHR` variants that take a struct, are not followed.
- Not followed: imageless framebuffers, descriptor set layouts with update-after-bind or mutable types, secondary command buffers, `vkCmdBindVertexBuffers2` and the other extended dynamic state, and indirect draws in the measurement.
- A picture that the program shows in two places at once gives no measurement.
- Of a 2D array view only the first layer is shaded, so a program that keeps the two eyes of a stereo picture in two layers shows the second eye unshaded or wrong. Cube and 3D views are not shaded.
- A preset that animates stands still while the program does not draw its picture anew, for example while the emulator is paused.
- The measurement draws with the program's own render pass into the layer's image. When that pass ends in the layout for presenting, the layer's image is put in a layout meant for window images only. The drivers tested accept this; the Khronos validation layer has not been run on such a program. A program that composes with dynamic rendering does not have this case.

## Diagnostics

`GAMER_VULKAN_SHADER_DEBUG=1` prints each composition target, each picture and each measurement to standard error. `GAMER_VULKAN_TRACE=<file>` writes one report for each new shape of frame: the passes, their draws and the textures they sample. `GAMER_VULKAN_TRACE_START=<frame>` skips the frames in which the emulator starts. Send the trace of an emulator that is not shaded; it shows which of the rules above did not hold.

## Checks and tests

`cargo fmt --check && cargo clippy --release --all-targets -- -D warnings && cargo test --release` in `vulkan-shader/` and in `shader-common/`. The tests cover how a measurement is read, how the shown part is found, how regions are kept and forgotten, and how a picture is divided. `shaders/copy.vert` and `shaders/copy.frag` are committed with their SPIR-V; rebuild a changed one with `glslangValidator -V`.

What the layer does to a picture can only be tested with a running emulator. Judge by where pixels changed, never by average colour: `testing/opengl-shader/top-half.slangp` tints the top half of each screen, and a scanline preset must change brightness from row to row and not from column to column.

| Program | Where | Result |
| --- | --- | --- |
| Azahar 2127.1 (community arm64 AppImage), Vulkan renderer, homebrew menu | Dev container, Mesa lavapipe (software Vulkan), 2026-12-15 | Two pictures of 240x400 and 240x320, measured as 400x240 and 320x240 on their side, and as 620x372 and 496x372 after the window was resized. The tint covers the top half of each screen. Scanlines run along the rows. The Khronos validation layer with synchronisation checks reports the same 8 messages as without the layer. |
| DuckStation preview (arm64 AppImage, in place of a stable release), Vulkan renderer, OpenBIOS (in place of a Sony BIOS), 240p Test Suite PS1 | Dev container, Mesa lavapipe, 2026-12-15, layer of the branch `vulkan-shader-shown-part` | DuckStation composes with dynamic rendering. The picture is the 1024x512 video memory. Measured: 640x449 from (0, 15) during start, then two regions of 318x225 from (2, 7) and (2, 263), shown as 792x600. The tint covers the top half of the visible picture in each of 14 screenshots taken over 15 seconds; before this change it showed in every other frame only. Edges in the picture stay within one pixel of where they are without the layer. Scanlines run along the rows. The Khronos validation layer reports one message, which it also reports without the layer. **Not run on a GPU.** |
| Azahar 2127.1 (same AppImage), Vulkan renderer, homebrew menu | Dev container, Mesa lavapipe, 2026-12-15, same layer | Run again after the change above: each of the four pictures is still measured whole, and the tint covers the top half of each screen. Dolphin was **not** run again with this layer. |
| Azahar 2127.1 (same AppImage), Vulkan renderer, homebrew menu | Mac guest (Venus on KosmicKrisp), layer built from `32fa7cb`, 2026-12-15 | Both sets of pictures measured: 876x526 and 701x526, on their side. The tint covers the top half of each screen. With the scanline preset, brightness alternates from row to row. |
| Dolphin 2609-380 (AppImage), Vulkan backend, 240p Test Suite GX | Same guest and build | Three 640x240 pictures behind 2D array views, each measured as 938x578 upright. The tint covers the top half of the picture, and the text Dolphin draws over the picture is not tinted. Before the array views were handled, the picture was black. |

Frame rate in the same guest, Dolphin with the speed limit and vertical sync off, from Dolphin's own `render_times.txt`, 15 seconds each, run twice:

| Run | Frames per second |
| --- | --- |
| Without the layer | 398, 397 |
| Layer enabled, no preset | 395, 394 |
| `top-half.slangp` | 392, 394 |
| `scanline.slangp` | 393, 390 |

So the layer with a light preset keeps 98 to 99% of the frame rate on this light scene. A heavy game and a heavy preset are not measured.

Results of 2026-12-16 on both hosts, for nine emulators, are in the table of [image 19 evidence](evidence-through-image-19.md#shader-presets-by-emulator).

Not tested: frame rate with a preset on any other emulator than Dolphin, a heavy preset, and the validation layer on Dolphin. Azahar on OpenGL could not be tested with this AppImage in the Mac guest: its bundled Mesa cannot create an OpenGL context there, with or without the hook.
