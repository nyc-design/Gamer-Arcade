---
node: 2TWNX5T1DTSC5TQDVDS2BH21R3
hint: hosts/windows/runtime-build/test-direct-video.py::check_frames
author: Coder
---
# Direct Windows video logic review

**Purpose:** Stream a Windows game without moving raw frames through the CPU or copying converted planes between textures. The GPU converts the captured image once into the texture that the hardware encoder reads. The guest can return the capture buffer after conversion, but the encoder texture stays reserved until the encoder releases its sample.

Checks record the user's December 19, 2026 approval of the logic, not implementation or test results.

- [x] Probe the adapter, texture sharing, GPU synchronization and hardware encoder in [gamer_direct_video_supported()]. Withhold Windows encode support and report the failed requirement if any check fails.
- [x] Match the guest and host protocol constants in [check_protocol()]. Reserve command 64 for Mesa's GBM modifier query. Use command 65 and capability bit 20 in the second capability word for version 1 of direct processing.
- [x] In [vlVaRegisterEncodeTargets()], register the surfaces declared by the encoder context. Keep other targets and hosts on their existing processing paths.
- [x] In [vkr_video_import_backing()], share one compatible allocation across Vulkan devices on the same adapter. Keep a separate handle alive for each GL view.
- [x] In [vkr_video_record_transfer()], record ownership barriers against the shared allocation. In [vkr_video_submit()], signal the fence from the queue that actually wrote the frame, not the process that allocated the image.
- [x] Use [vlVaProcessEncodeTarget()] and [virgl_process_encode_target()] to send the source, destination, regions and color description. Return an error for unsupported requests instead of retrying through the compositor.
- [x] In [gamer_convert_direct_video()], validate the request and queue a GPU wait for that source's release. Convert into a free NV12 texture and satisfy the existing VA surface wait only after the GPU finishes reading the source.
- [x] In [gamer_submit_direct_video()], verify the wrapped texture identity before hardware submission. Count acceptance only after the hardware transform accepts the sample.
- [x] In [gamer_retire_direct_video()] and [vkr_video_retire()], protect resources against early reuse, late callbacks, resize and disconnect. Never recycle a texture just because another frame produced output.
- [x] In [check_frames()], account for each capture, including explicit drops. Test distinct frames and deliberately broken traces. Verify a moving decoded game with input using the loaded renderer DLL.

The user approved the Windows event loop extension on December 20, 2026. These checks record the agreed logic, not a performance result.

- [x] Have the [polled renderer] share one completion event with the Vulkan worker, the D3D11 conversion fence and the existing encoder notification. Leave threaded callbacks unchanged.
- [x] In [virtio_gpu_virgl_watch_fences()], register the borrowed event with the Windows main loop. Keep periodic polling if the event is unavailable.
- [x] In [virtio_gpu_virgl_fence_wake()], clear the event before scheduling the normal poll. The existing completion checks still decide which guest fences can retire.
- [x] In [virtio_gpu_virgl_unwatch_fences()], detach the wait before reset or teardown. The renderer retains ownership until its workers have stopped.

The December 20 Windows trial showed that the C runtime rejects a manual-reset event as a file descriptor. The registration step now borrows the native event through `virgl_renderer_get_poll_event` rather than converting the descriptor back into a handle. The renderer still owns the event.

The user approved preparing a Windows frame trace on December 20, 2026. The checks below cover the trace logic, not a latency result.

- [ ] Count shared image imports, attachments and type requests in the [Windows renderer]. Keep the counts with the capture source instead of inferring imports from texture reuse.
- [ ] Use the Windows performance counter for [producer submissions] and [direct video events]. Save the capture identity before releasing the pending slot and pass the identity to the [encoder job]. Record output collection, polling and feedback independently of texture retirement.
- [ ] In [check_frames()], keep the lifetime checks and match the [timing report] by frame ID. Require complete, ordered measurements for timed submissions. Do not treat a host observation as a GPU timestamp or subtract guest timestamps from the Windows clock.

The user approved guest buffer reuse on December 20, 2026. The encoder keeps the guest attachment alive, not the picture or permission to read it. These checks approve logic, not a speed claim.

- [x] When the guest imports another DMA-BUF descriptor, let the kernel identify the buffer. In [virgl_drm_winsys_resource_create_handle()], return the saved memory type on a handle match. Keep the new descriptor's plane, stride, offset and modifier for the [import checks]. Never match by descriptor number.
- [x] In [virgl_process_encode_target()], retain a reference to the source hardware resource only after obtaining the conversion fence. Use one reference per existing encoder ring slot. A rejected request or failed flush must leave the slot unchanged.
- [x] Release the previous reference on slot replacement and all remaining references in [virgl_video_destroy_codec()]. Keep the [source wait], [conversion fence] and coded buffer wait for every picture. Never reuse an old surface, texture or fence in place of the new request.
- [x] In [check_protocol()], exercise repeated and recycled descriptors, invalid layouts, a failed submission, ring wrap and teardown. Require fewer attachments and type requests in a new [timing report]. Compare capture to send separately without timing instrumentation.

[virgl_drm_winsys_resource_create_handle()]: ../../../../docs/research/patches/mesa/0012-direct-video-processing.patch#L385
[virgl_video_destroy_codec()]: ../../../../docs/research/patches/mesa/0012-direct-video-processing.patch#L117
[import checks]: ../../../../docs/research/patches/mesa/0012-direct-video-processing.patch#L94
[source wait]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0024-process-direct-video.patch#L518
[conversion fence]: ../../../../docs/research/patches/mesa/0012-direct-video-processing.patch#L283

The direct path covers the observable operations from capture through encoder submission. The hardware encoder's internal operations are not visible at that boundary. Test readbacks must stay outside the stream.

[Windows renderer]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0026-time-direct-video.patch#L259
[producer submissions]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0026-time-direct-video.patch#L20
[direct video events]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0026-time-direct-video.patch#L72
[encoder job]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0026-time-direct-video.patch#L156
[timing report]: ../../../../hosts/windows/runtime-build/test-direct-video.py#L551
[gamer_direct_video_supported()]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0024-process-direct-video.patch#L282
[check_protocol()]: ../../../../hosts/windows/runtime-build/test-direct-video.py#L16
[vlVaRegisterEncodeTargets()]: ../../../../docs/research/patches/mesa/0012-direct-video-processing.patch#L174
[vkr_video_import_backing()]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0023-share-video-surfaces.patch#L702
[vkr_video_record_transfer()]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0023-share-video-surfaces.patch#L155
[vkr_video_submit()]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0023-share-video-surfaces.patch#L529
[vlVaProcessEncodeTarget()]: ../../../../docs/research/patches/mesa/0012-direct-video-processing.patch#L271
[virgl_process_encode_target()]: ../../../../docs/research/patches/mesa/0012-direct-video-processing.patch#L21
[gamer_convert_direct_video()]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0024-process-direct-video.patch#L518
[gamer_submit_direct_video()]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0024-process-direct-video.patch#L581
[gamer_retire_direct_video()]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0024-process-direct-video.patch#L367
[vkr_video_retire()]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0023-share-video-surfaces.patch#L679
[check_frames()]: ../../../../hosts/windows/runtime-build/test-direct-video.py#L462
[polled renderer]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0025-wake-qemu-on-gpu-completion.patch#L95
[virtio_gpu_virgl_watch_fences()]: ../../../../hosts/windows/runtime-build/patches/qemu/0037-wake-virgl-fence-poll-on-renderer-event.patch#L73
[virtio_gpu_virgl_fence_wake()]: ../../../../hosts/windows/runtime-build/patches/qemu/0037-wake-virgl-fence-poll-on-renderer-event.patch#L54
[virtio_gpu_virgl_unwatch_fences()]: ../../../../hosts/windows/runtime-build/patches/qemu/0037-wake-virgl-fence-poll-on-renderer-event.patch#L97
