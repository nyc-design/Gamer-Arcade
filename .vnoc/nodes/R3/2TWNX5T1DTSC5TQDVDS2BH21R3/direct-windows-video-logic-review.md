---
node: 2TWNX5T1DTSC5TQDVDS2BH21R3
hint: hosts/windows/runtime-build/test-direct-video.py::check_frames
author: Coder
---
# Direct Windows video logic review

**Purpose:** Stream a Windows game without moving raw frames through the CPU or copying converted planes between textures. The GPU converts the captured image once into the texture that the hardware encoder reads. The guest can return the capture buffer after conversion, but the encoder texture stays reserved until the encoder releases its sample.

Checks approve logic, not implementation. The draft patches are outside both build inputs until the whole flow is agreed.

- [ ] Probe the adapter, texture sharing, GPU synchronization and hardware encoder in [gamer_direct_video_supported()]. Withhold Windows encode support and report the failed requirement if any check fails.
- [ ] Match the guest and host protocol constants in [check_protocol()]. Reserve command 64 for Mesa's GBM modifier query. Use command 65 and capability bit 20 in the second capability word for version 1 of direct processing.
- [ ] In [vlVaRegisterEncodeTargets()], register the surfaces declared by the encoder context. Keep other targets and hosts on their existing processing paths.
- [ ] In [vkr_video_import_backing()], share one compatible allocation across Vulkan devices on the same adapter. Keep a separate handle alive for each GL view.
- [ ] In [vkr_video_record_transfer()], record ownership barriers against the shared allocation. In [vkr_video_submit()], signal the fence from the queue that actually wrote the frame, not the process that allocated the image.
- [ ] Use [vlVaProcessEncodeTarget()] and [virgl_process_encode_target()] to send the source, destination, regions and color description. Return an error for unsupported requests instead of retrying through the compositor.
- [ ] In [gamer_convert_direct_video()], validate the request and queue a GPU wait for that source's release. Convert into a free NV12 texture and satisfy the existing VA surface wait only after the GPU finishes reading the source.
- [ ] In [gamer_submit_direct_video()], verify the wrapped texture identity before hardware submission. Count acceptance only after the hardware transform accepts the sample.
- [ ] In [gamer_retire_direct_video()] and [vkr_video_retire()], protect resources against early reuse, late callbacks, resize and disconnect. Never recycle a texture just because another frame produced output.
- [ ] In [check_frames()], account for each capture, including explicit drops. Test distinct frames and deliberately broken traces. Verify a moving decoded game with input using the loaded renderer DLL.

The direct path covers the observable operations from capture through encoder submission. The hardware encoder's internal operations are not visible at that boundary. Test readbacks must stay outside the stream.

[gamer_direct_video_supported()]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0024-process-direct-video.patch.in#L11
[check_protocol()]: ../../../../hosts/windows/runtime-build/test-direct-video.py#L8
[vlVaRegisterEncodeTargets()]: ../../../../docs/research/patches/mesa/0011-direct-video-processing.patch.in#L11
[vkr_video_import_backing()]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0023-share-video-surfaces.patch.in#L11
[vkr_video_record_transfer()]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0023-share-video-surfaces.patch.in#L31
[vkr_video_submit()]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0023-share-video-surfaces.patch.in#L44
[vlVaProcessEncodeTarget()]: ../../../../docs/research/patches/mesa/0011-direct-video-processing.patch.in#L25
[virgl_process_encode_target()]: ../../../../docs/research/patches/mesa/0011-direct-video-processing.patch.in#L45
[gamer_convert_direct_video()]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0024-process-direct-video.patch.in#L22
[gamer_submit_direct_video()]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0024-process-direct-video.patch.in#L40
[gamer_retire_direct_video()]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0024-process-direct-video.patch.in#L55
[vkr_video_retire()]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0023-share-video-surfaces.patch.in#L59
[check_frames()]: ../../../../hosts/windows/runtime-build/test-direct-video.py#L17
