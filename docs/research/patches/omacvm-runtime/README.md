# Gamer patches for OmacVM's Mac runtime

`virgl-gamer-encode-fence-ring.patch` applies on top of OmacVM 3.7.0's patched virglrenderer 1.3.0, which is the tree that `app/runtime/build-qemu-gpu-runtime.sh` in the OmacVM source produces. It shares the dedicated encode queue design of Windows patch `0016`, but the Mac must also wait for asynchronous decoded pictures.

A context fence alone does not identify an encode. The [B2 comparison](../../../arcade-status.md#mac-decode-synchronization-2026-12-17) showed why the original shortcut was unsafe. The candidate checks that the submission ends with `END_FRAME` and advances the encoder sequence. The first fence selects the queue for that ring. A ring that starts with decode or rendering stays on the normal path. A ring that starts with encode stays on the polling path so a later fence cannot overtake an earlier one. Both paths wait for GL, encode and decode completion. Shared fences still wait for encodes without a dedicated fence.

The patch needs guest Mesa patch `0005-virgl-video-encode-fence.patch`, which makes the guest's VA-API driver create that ring fence. Mesa `0005` without this host patch is already correct, but slower.

To build it, run OmacVM's pinned build with `OMACVM_RUNTIME_KEEP_WORK=1`, apply the patch with `patch -p1` in `source/virglrenderer-1.3.0` of the kept tree, and run `ninja` in that tree's `build` directory. Then replace `lib/libvirglrenderer.1.dylib` in a copy of the runtime, point its libepoxy reference at `@loader_path/libepoxy.0.dylib` with `install_name_tool`, and sign it with `codesign -f -s -`. The exact commands are in the Mac section of `../../gpu-substrate-checkpoint.md`, together with the results.

`qemu-gamer-ring-fence-timeline.patch` is QEMU patch `0035` of the Windows fork, unchanged. OmacVM's QEMU 11.1.1 has the same code in `virtio_gpu_virgl_async_fence_bh`, where a signalled ring fence also answers waiting commands of the shared timeline. The patch applies with `patch -p1` in the kept tree's QEMU source, and `ninja -C build qemu-system-aarch64` rebuilds it. The unsigned binary's library references then need pointing at `@executable_path/../lib/`, and the binary needs `codesign --force --sign - --entitlements app/runtime/qemu-hvf.entitlements`.

`virgl-gamer-declare-image-access.patch` applies in the same virglrenderer tree. OmacVM's virglrenderer checks every shader a guest program sends with the SPIR-V validator, and it ends the program's graphics context when the validator refuses one. Ryujinx's shaders read and write storage images that have no format without declaring the capabilities `StorageImageReadWithoutFormat` and `StorageImageWriteWithoutFormat`. Graphics drivers accept that, but the validator refuses it, so Ryujinx aborted when a game started. With the patch, the renderer adds the missing capability to a copy of the shader when the Mac's GPU driver supports the feature, and then checks the copy in full as before. The validator still refuses every other invalid shader. On 2026-12-15 Ryujinx ran a game for 75 seconds on the M4 Mac with the patch and with enforcement on, and the renderer log had no refusal. OmacVM's own shader test (`Tests/virgl/test-venus-spirv-validate.sh`) has not been rerun with the patch.

`virgl-gamer-modifier-image-query.patch` applies in the same virglrenderer tree. A guest program that makes its own window pictures, such as Zink (Mesa's OpenGL on Vulkan), creates each picture as an image with a DRM format modifier. Before the patch, the renderer answered the guest's question about such an image from a fixed table, and it refused the memory-plane aspects that such an image uses, so Zink could not create a window. With the patch, the renderer asks the Mac's Vulkan driver about each modifier and accepts the memory-plane aspects. On 2026-12-15, with the patch, Zink on Venus reported OpenGL 4.6 on the M4 Mac and ran Azahar's OpenGL renderer, which needs OpenGL 4.3 and does not start on virgl's OpenGL 4.1.

`build-kosmickrisp.sh` builds KosmicKrisp, the Vulkan driver on Metal that the renderer uses, from a pinned commit of `liminavm/mesa`, and applies `mesa-kosmickrisp-shared-align.patch` to it. OmacVM 3.7.0 ships an older KosmicKrisp without geometry shaders, tessellation and transform feedback, which several emulators and OpenGL 4.6 need. The script writes `libvulkan_kosmickrisp.dylib` to the directory given as its argument, and that file replaces the one in the runtime's `lib` directory. On the M4 Mac the guest then reported `geometryShader`, `tessellationShader` and `transformFeedback`. It still reported no `fillModeNonSolid`, `wideLines`, `depthBounds`, `pipelineStatisticsQuery` or `shaderFloat64`.

`virgl-gamer-proxy-import-metal.patch` applies in the same virglrenderer tree. It lets one guest program's graphics context read a picture that another program's context made, which a session needs when the compositor itself renders through Venus (Hyprland on Zink) and reads each client's window buffer. On the Mac a Venus picture is a Metal heap or an IOSurface, and the proxy could only pass a file descriptor to the render worker, so the compositor's import failed. With the patch the proxy passes the object by pointer. That is only compiled where the render worker is a thread of the same process (`__APPLE__` and `ENABLE_RENDER_SERVER_WORKER_THREAD`). The proxy retains the object for the message, and the worker releases that reference after its context has taken its own. On 2026-12-16 on the M4 Mac, a whole session on Zink streamed with it, and 12 rounds of opening and closing `vkcube` (Wayland and X11) and `glxgears` left Hyprland and Xwayland running with no core dump. Host memory before and after that test was not compared.

The five patches are applied by hand in a kept build tree, and the KosmicKrisp library is copied in by hand. That is a development recipe and not yet a reproducible build step. The upstream video tests and hardware stream must pass with the same renderer before promotion.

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
