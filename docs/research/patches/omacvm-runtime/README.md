# Gamer patches for OmacVM's Mac runtime

Use the [Mac builder](../../../../hosts/macos/build.sh) with a fresh output directory. Run it with `--check` first. The builder pins [OmacVM `a039f51071`](https://github.com/gillesgoetsch/OmacVM/commit/a039f51071eb8209fd4a39f43d6b8c0ad6e2d78a), applies the remaining changes and runs the upstream suites. Do not copy a driver or a second patch set into the package. Check [upstream first](../../../delivery-standard.md#use-upstream-first) before changing the series.

`virgl-gamer-encode-fence-ring.patch` applies on top of OmacVM 3.7.0's patched virglrenderer 1.3.0, which is the tree that `app/runtime/build-qemu-gpu-runtime.sh` in the OmacVM source produces. It shares the dedicated encode queue design of Windows patch `0016`, but the Mac must also wait for asynchronous decoded pictures.

A context fence alone does not identify an encode. The [B2 comparison](../../../arcade-status.md#mac-decode-synchronization-2026-12-17) showed why the original shortcut was unsafe. The candidate checks that the submission ends with `END_FRAME` and advances the encoder sequence. The first fence selects the queue for that ring. A ring that starts with decode or rendering stays on the normal path. A ring that starts with encode stays on the polling path so a later fence cannot overtake an earlier one. Both paths wait for GL, encode and decode completion. Shared fences still wait for encodes without a dedicated fence.

The patch needs guest Mesa patch `0005-virgl-video-encode-fence.patch`, which makes the guest's VA-API driver create that ring fence. Mesa `0005` without this host patch is already correct, but slower.

OmacVM supplies `qemu-virtio-gpu-async-fence-rings.patch` and runs `Tests/virgl/test-async-fence-rings.sh` on the patched QEMU source. A Venus completion must not release an unrelated OpenGL frame. This replaces the Mac copy of Windows QEMU `0035`. Keep the separate renderer patch above because choosing the encoder queue and waiting for decoded pictures are different operations.

`virgl-gamer-declare-image-access.patch` applies in the same virglrenderer tree. OmacVM's virglrenderer checks every shader a guest program sends with the SPIR-V validator, and it ends the program's graphics context when the validator refuses one. Ryujinx's shaders read and write storage images that have no format without declaring the capabilities `StorageImageReadWithoutFormat` and `StorageImageWriteWithoutFormat`. Graphics drivers accept that, but the validator refuses it, so Ryujinx aborted when a game started. With the patch, the renderer adds the missing capability to a copy of the shader when the Mac's GPU driver supports the feature, and then checks the copy in full as before. The validator still refuses every other invalid shader. On 2026-12-15 Ryujinx ran a game for 75 seconds on the M4 Mac with the patch and with enforcement on, and the renderer log had no refusal. OmacVM's own shader test (`Tests/virgl/test-venus-spirv-validate.sh`) has not been rerun with the patch.

`virgl-gamer-modifier-image-query.patch` applies in the same virglrenderer tree. A guest program that makes its own window pictures, such as Zink (Mesa's OpenGL on Vulkan), creates each picture as an image with a DRM format modifier. Before the patch, the renderer answered the guest's question about such an image from a fixed table, and it refused the memory-plane aspects that such an image uses, so Zink could not create a window. With the patch, the renderer asks the Mac's Vulkan driver about each modifier and accepts the memory-plane aspects. On 2026-12-15, with the patch, Zink on Venus reported OpenGL 4.6 on the M4 Mac and ran Azahar's OpenGL renderer, which needs OpenGL 4.3 and does not start on virgl's OpenGL 4.1.

OmacVM's `app/runtime/build-kosmickrisp.sh` builds the Metal Vulkan driver from the `liminavm/mesa` revision in [the recipe](../../../../hosts/macos/patches/omacvm-build.patch). OmacVM supplies and verifies `mesa-kosmickrisp-shared-align.patch`. OmacVM 3.7.0 ships an older KosmicKrisp without geometry shaders, tessellation and transform feedback, which several emulators and OpenGL 4.6 need. The builder packages `libvulkan_kosmickrisp.dylib` under `lib`. On the M4 Mac the guest then reported `geometryShader`, `tessellationShader` and `transformFeedback`. It still reported no `fillModeNonSolid`, `wideLines`, `depthBounds`, `pipelineStatisticsQuery` or `shaderFloat64`.

`virgl-gamer-proxy-import-metal.patch` applies in the same virglrenderer tree. It lets one guest program's graphics context read a picture that another program's context made, which a session needs when the compositor itself renders through Venus (Hyprland on Zink) and reads each client's window buffer. On the Mac a Venus picture is a Metal heap or an IOSurface, and the proxy could only pass a file descriptor to the render worker, so the compositor's import failed. With the patch the proxy passes the object by pointer. That is only compiled where the render worker is a thread of the same process (`__APPLE__` and `ENABLE_RENDER_SERVER_WORKER_THREAD`). The proxy retains the object for the message, and the worker releases that reference after its context has taken its own. On 2026-12-16 on the M4 Mac, a whole session on Zink streamed with it, and 12 rounds of opening and closing `vkcube` (Wayland and X11) and `glxgears` left Hyprland and Xwayland running with no core dump. Host memory before and after that test was not compared.

The [remaining Mac changes](../../../../hosts/macos/patches/) cover packaging, Metal heap imports, image tests, sampler handling and diagnostic labels. Retire each change when upstream passes the corresponding image, command and video tests without it. Verify both loaded libraries in a hardware stream from the resulting package.

## Metal command allocator lifetime

On `liminavm/mesa` at `544c046482`, ending a Vulkan command buffer returned its Metal allocator to the pool even if the recording had not been submitted or had not completed. Uncapped guest rendering on the M4 aborted OmacVM while releasing an allocator. The [lifetime patch](../../../../hosts/macos/patches/mesa-kosmickrisp-allocator-lifetime.patch) keeps the allocator exclusive through discard or Metal feedback. This affects the Mac driver used by Vulkan and Zink, not the guest image.

Exclusivity alone let an uncapped guest exhaust the host memory limit. When four submissions are outstanding, an acquisition gives Metal up to 8 ms to make progress. This is not a frame limit. A thread that still has to signal a semaphore must be able to proceed. Each acquisition gets its own bounded wait because disabling pacing after one timeout let hundreds of submissions accumulate. The hard allocation ceiling still applies.

Run the [Vulkan regression](../../../../hosts/macos/test-allocator-lifetime.c) with `repo` set to this checkout, `mesa` to the extracted pinned Mesa source and `runtime` to the unpacked package. The old driver reports one live allocator for eight recordings. The test also queues a wait, records another command buffer, then signals from that same thread.

```bash
set -eo pipefail
xcrun clang -Wall -Wextra -Werror -I"$mesa/include" "$repo/hosts/macos/test-allocator-lifetime.c" \
  "$runtime/lib/libvulkan.1.dylib" -o test-allocator-lifetime
DYLD_LIBRARY_PATH="$runtime/lib" VK_DRIVER_FILES="$runtime/share/vulkan/icd.d/kosmickrisp_mesa_icd.json" \
  LIMINA_KK_ALLOC_STATS=8 python3 -c 'import subprocess; subprocess.run(["./test-allocator-lifetime"], check=True, timeout=10)' 2>&1 | \
  grep -E 'begins=8 live=8 .*pending=7 '
```

Remove the patch when the maintained driver safely retires command storage and sustains the same uncapped moving scene on both APIs without a VM abort, growing backlog or loss of the graphics context. If a different ownership design needs fewer allocators, replace the counter assertion with a check of the new lifetime rule.

## Mac capture images

On the pinned OmacVM revision, `OMACVM_VK_WINDOWS=iosurface` covers window buffers but not the dedicated BGRA images used for capture. `virgl-venus-iosurface-images.patch` extends that allocation path and lets another Venus context import the same storage. Retire the patch when the upstream renderer passes the four [cross-context pixel checks](../../../../hosts/macos/patches/venus-image-content.inc) in both modes and shares the capture images without a CPU upload.

`virgl-iosurface-sampling.patch` keeps the storage row pitch but binds only the visible BGRA width when rows start at the surface origin and the strides match. The shader sees the correct texture size and clamps to the last pixel instead of the padding. Offset views, incompatible strides and complex samplers still use the GPU to rearrange the rows. The [padded-row test](../../../../hosts/macos/patches/test-iosurface-sampling.patch) checks the row boundary through a framebuffer. The guest maps the Vulkan allocation, not just the visible rows. A 2400×1504 capture needs 14,450,688 bytes of mapped storage even though the visible rows occupy only 14,438,400 bytes. Retire this patch when the upstream path passes the padded-row checks and [real gameplay](../../../arcade-status.md#direct-mac-capture-sampling-2026-12-19) without repacking or failing guest mappings.

`virgl-encoder-iosurface-planes.patch` binds the two NV12 output textures to the luma and chroma planes of one VideoToolbox pixel buffer. The guest still converts RGB to NV12 in two shader draws. The encoder receives that storage after the render fence signals. The renderer neither reads back the planes nor blits them into a second picture. VideoToolbox scales a padded picture if the session is smaller, so the session uses the full dimensions. The renderer changes only the right and bottom crop offsets in the H.264 or HEVC sequence header. Unsupported headers fail the frame.

Each texture pair has a one-buffer pool. A write requires the same IOSurface back from that pool. Destroying the video handle cannot unlock a picture that an encoder job still owns. Two consecutive complete inline uploads can replace both planes with fresh charged storage, but a partial update cannot. This distinction lets the pinned pipeline test submit three pictures before a fence without changing an earlier frame. The old textures stay alive until the last reference is released. Retire the patch when the pinned renderer supports direct submission, protects busy storage and passes the [ownership checks](#encoder-ownership-check) and gameplay without a plane copy.

For bitrate streams, the guest already sets the frame cadence. The Mac overlay follows the native Punktfunk v0.49.0 VideoToolbox settings in `crates/host/pf-encode/src/enc/macos/videotoolbox.rs`: turn off `RealTime` and prioritize encoding speed. This avoids a second pacing delay without enabling low-latency rate control, which can drop frames the guest expects back. Constant-QP sessions retain the pinned settings. Retire the override when the unmodified renderer matches the [gameplay timing](../../../arcade-status.md#mac-bitrate-encoder-latency-2026-12-19) without drops or image regressions.

## B2 regression check

Run the unmodified OmacVM video tests from the retained build directory. Set `runtime` to the absolute path of a separate signed runtime copy. The loader trace must identify that copy, not the installed renderer. The threaded case deliberately delays the picture copy beyond the decoder timeout. A valid final picture alone is not a pass.

```bash
set -eo pipefail
runtime=$(cd "${runtime:?Set runtime to the candidate directory}" && pwd -P)
unset OMACVM_TEST_THREAD_SYNC OMACVM_VIDEO_DECODE_SYNC OMACVM_VIDEO_ENCODE_BASE_QP
for mode in polled threaded; do
  if [[ $mode == threaded ]]; then export OMACVM_TEST_THREAD_SYNC=1; fi
  for test in test-video-decode-async test-video-encode; do
    echo "$test ($mode)"
    DYLD_LIBRARY_PATH="$runtime/lib" DYLD_PRINT_LIBRARIES=1 "./virgl-regressions/$test" 2>&1 |
      awk -v expected="$runtime/lib/libvirglrenderer.1.dylib" '
        index($0, expected) { loaded = 1 }
        /libvirglrenderer|picture is still being copied|checks passed|FAIL/ { print }
        END { if (!loaded) exit 1 }'
  done
done
unset OMACVM_TEST_THREAD_SYNC
```

Also run the full pinned builder before packaging. Check a hardware stream from the same runtime copy and keep the candidate measurements separate from `21-storage2`.

## Encoder ownership check

Use a fresh working directory on the Mac. Set `repo` to this checkout, `tests` to the pinned OmacVM `app/runtime/Tests/virgl` directory, `virgl` to the patched renderer source with its `build` directory and `runtime` to the unpacked candidate. Use absolute paths. The unmodified decoder test needs the `video-padding` directory beside its source. The ownership test includes the pinned encoder fixture without changing the upstream suite. The busy case deliberately loses the test context, so run each case in a separate process.

```bash
set -eo pipefail
mkdir virgl-regressions
for test in test-video-decode-async test-video-encode test-video-ownership; do
  source="$tests/$test.c"
  if [[ $test == test-video-ownership ]]; then source="$repo/hosts/macos/$test.c"; fi
  clang -I"$tests" -I"$virgl/src" -I"$virgl/build/src" -I"$virgl/build" "$source" \
    -L"$virgl/build/src" -lvirglrenderer -Wl,-rpath,"$runtime/lib" \
    -framework OpenGL -framework VideoToolbox -framework CoreMedia \
    -framework CoreVideo -framework CoreFoundation -Wno-deprecated-declarations \
    -o "virgl-regressions/$test"
done
for mode in wrong-plane wrong-size replaced busy retire edge; do
  DYLD_LIBRARY_PATH="$runtime/lib" DYLD_PRINT_LIBRARIES=1 \
    ./virgl-regressions/test-video-ownership "$mode" > "$mode.log" 2>&1
  grep -F "$runtime/lib/libvirglrenderer.1.dylib" "$mode.log"
done
grep -F 'refusing a write' busy.log
grep -F 'context error reported' busy.log
python3 - <<'PY'
import subprocess
size = subprocess.check_output([
    'ffprobe', '-v', 'error', '-show_entries', 'stream=width,height,coded_width,coded_height',
    '-of', 'csv=p=0', 'edge.hevc'], text=True).strip()
assert size == '1920,1080,1920,1088', size
pixels = subprocess.check_output([
    'ffmpeg', '-v', 'error', '-i', 'edge.hevc', '-frames:v', '1', '-pix_fmt', 'yuv420p',
    '-f', 'rawvideo', '-'])
assert len(pixels) == 1920 * 1080 * 3 // 2
rows = [sum(pixels[row*1920:(row+1)*1920]) / 1920 for row in (0, 3, 4, 1071, 1072, 1079)]
assert min(rows[:2]) > 210 and all(90 < value < 130 for value in rows[2:4]) and max(rows[4:]) < 32, rows
PY
```

Run the B2 loop above with the same binaries. The upstream crop test labels refer to the old implementation. Setting `OMACVM_VIDEO_COPY=1` does not enable a CPU encoder path. Check the submission log and the decoded picture rather than treating a label as evidence of a transfer.
