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

### Windows conversion check, December 20, 2026

The user approved the observer logic on December 20, 2026. The links below preserve the measured implementation at `fcd69d2`. The temporary observer was removed after the [Windows comparison](../../../../docs/arcade-status.md#windows-conversion-completion-2026-12-20).

A slow picture can wait for the GPU, or the GPU can finish before QEMU checks the result. These checks approve the measurement logic only. The observer cannot release a frame. Compare the trace with the observer off because sampling can affect timing. Remove the temporary observer after choosing which delay to address.

- [x] After the existing device checks, [start one observer] only for an explicitly requested timing trial. Keep the ordinary timing trace available as a control.
- [x] After the GPU commands are flushed, [offer the frame ID and Windows timestamp] without waiting. Count missed observations rather than delaying the stream.
- [x] Have the [independent reader] check the conversion fence immediately and then at roughly one millisecond intervals. Record actual read times. Do not treat device removal, a timeout or a late first check as evidence of slow GPU work.
- [x] Time the [normal renderer check] separately from the existing source release log. Match both readings to the same frame in the [observer timing report]. Keep all release, encoder and timer checks unchanged.
- [x] At shutdown, [stop the observer] before releasing the fence. Count cancelled and missing observations in the results. Test shutdown during a read and during a wait.

For every delay of at least 10 ms from flush return to the renderer's successful nonblocking read, compare conservative bounds. If the independent reader still saw an unfinished fence at least 70% into the delay, investigate the producer and conversion commands. If the reader confirmed completion before the first 30% elapsed, investigate why the renderer checked late. For example, confirmation after 2 ms and a renderer check starting after 12 ms establish at least 10 ms of detection delay. Report all other cases as inconclusive. Separate held pictures from new writes. These readings cannot measure GPU execution time alone.

[start one observer]: https://github.com/nyc-design/Gamer-Arcade/blob/fcd69d2dbc89ecc575cdb7474e643d9167b17530/hosts/windows/runtime-build/patches/virglrenderer/0027-observe-conversion-completion.patch#L73
[offer the frame ID and Windows timestamp]: https://github.com/nyc-design/Gamer-Arcade/blob/fcd69d2dbc89ecc575cdb7474e643d9167b17530/hosts/windows/runtime-build/patches/virglrenderer/0027-observe-conversion-completion.patch#L99
[independent reader]: https://github.com/nyc-design/Gamer-Arcade/blob/fcd69d2dbc89ecc575cdb7474e643d9167b17530/hosts/windows/runtime-build/patches/virglrenderer/0027-observe-conversion-completion.patch#L28
[normal renderer check]: https://github.com/nyc-design/Gamer-Arcade/blob/fcd69d2dbc89ecc575cdb7474e643d9167b17530/hosts/windows/runtime-build/patches/virglrenderer/0027-observe-conversion-completion.patch#L155
[stop the observer]: https://github.com/nyc-design/Gamer-Arcade/blob/fcd69d2dbc89ecc575cdb7474e643d9167b17530/hosts/windows/runtime-build/patches/virglrenderer/0027-observe-conversion-completion.patch#L120

### Held Windows pictures, December 21, 2026

The user approved skipping redundant GPU conversion for unchanged pictures while keeping all synchronization safeguards. This is a Windows renderer change, not the guest buffer retention experiment below.

- [x] Reuse only the [same converted picture] in a free slot after the hardware encoder releases the tracked sample. A new write, changed crop or color setting, or a different source allocation requires a new conversion.
- [x] Keep the [source wait and both signals] even if the pixels are unchanged. Submit a new tracked sample. Disable reuse after an encoder that can change its input or whose [input flags] cannot be read.
- [x] Report reuse separately from a blit. Have the [trace checker] reject reuse of a busy texture, an unrelated picture or an older release.

[same converted picture]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0027-reuse-held-video-conversions.patch#L49
[source wait and both signals]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0027-reuse-held-video-conversions.patch#L58
[input flags]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0027-reuse-held-video-conversions.patch#L25
[trace checker]: ../../../../hosts/windows/runtime-build/test-direct-video.py#L626

### Windows encoder effort, December 21, 2026

- [ ] Read the hardware transform's [quality versus speed setting] during qualification and streaming. Request 50 only for a valid integer above 50 and at most 100. Leave unavailable and faster defaults alone. Check the [default cases] and compare decoded output at the same requested bitrate before release.

[quality versus speed setting]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0028-balance-live-encoder-effort.patch#L19
[default cases]: ../../../../hosts/windows/runtime-build/test-direct-video.py#L555

### Windows conversion at producer release, December 21, 2026

- [ ] In the isolated trial, let [Vulkan submission] offer a released picture to [early conversion] only after the producer signal was queued. Ignore allocations that have never fed the last encoder slot. Skip busy or incompatible slots.
- [ ] Wait for the producer on the GPU and write directly into the free NV12 texture. Signal the end of the read before allowing another Vulkan write. Signal the [conversion fence] in the same submission. Fail closed if the source signal fails.
- [ ] At [the VA request], compare the allocation, exact fence value and conversion settings. Use the prepared conversion only when its fence is the newest one issued. Otherwise submit the normal GPU wait, blit and both signals. Keep VA completion and the tracked sample in both cases.
- [ ] Forget the borrowed slot before resize, encoder release or device shutdown. Keep the optimization off unless the trial explicitly requests it and the D3D11 context supports concurrent use.

[Vulkan submission]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0029-overlap-video-with-guest-notification.patch#L24
[early conversion]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0029-overlap-video-with-guest-notification.patch#L102
[conversion fence]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0029-overlap-video-with-guest-notification.patch#L120
[the VA request]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0029-overlap-video-with-guest-notification.patch#L159

### Windows HEVC output without bit stuffing, December 21, 2026

- [ ] Read the [picture request] before queuing input. Keep the guest's choice on the matching job so concurrent submissions cannot change earlier output.
- [ ] In both feedback paths, report the [coded picture size] without a final, verified HEVC filler unit only when the guest disabled stuffing. Preserve unrecognized output and every other byte. Check [filler cases] and compare decoded pictures.

[picture request]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0030-honor-hevc-no-stuffing.patch#L8
[coded picture size]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0030-honor-hevc-no-stuffing.patch#L39
[filler cases]: ../../../../hosts/windows/runtime-build/test-direct-video.py#L121

### Windows release fence trial, December 21, 2026

The [release fence comparison](../../../../docs/arcade-status.md#windows-release-fence-comparison-2026-12-21) found no sustained latency benefit from transferring a Vulkan fence between submissions. Keep the independent guest completion request and the existing worker wait.

The [WHPX comparison](../../../../docs/arcade-status.md#windows-gpu-queue-notification-comparison-2026-12-21) at `4437a2a` shortened submission calls without shortening delivery. Keep the renderer completion event but do not add a second notification port for guest submissions.

### Windows busy input trial, December 22, 2026

- [ ] During [VA reservation], try to warm one additional codec slot only for the opt-in trial. Continue with the original slot if allocation fails.
- [ ] At [producer release], try the compatible alternate only if the primary is busy. Claim the destination before changing its metadata. Reuse the primary conversion settings and keep both fence signals.
- [ ] Prefer the matching alternate on the next VA request. Keep the source, release, latest fence, dimensions and color checks. Forget borrowed slots on resize and teardown. Exercise contention and stale work in the [compiled regression].

The [alternate texture trial](../../../../docs/arcade-status.md#windows-alternate-conversion-texture-2026-12-22) at `1def25d` covered all 90 overlapping inputs in the renderer window. The tracked sample owns the texture until retirement. A feedback event alone cannot authorize a new write.

[VA reservation]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0031-prepare-busy-video-alternate.patch#L65
[producer release]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0031-prepare-busy-video-alternate.patch#L38
[compiled regression]: ../../../../hosts/windows/runtime-build/test-direct-video.py#L327

### Windows native comparison, December 22, 2026

The [native comparison](../../../../docs/arcade-status.md#windows-native-capture-and-encoder-controls-2026-12-22) did not reproduce the apparent benefit of an explicit encoder texture bind when allocation was outside the timed interval. The renderer already reuses slots. Compare the same input pictures on one transform before changing the allocation flags. Neither native test assigns a probe timestamp to a renderer frame.

### Guest capture buffer reuse

The December 20, 2026 [Windows comparison](../../../../docs/arcade-status.md#windows-guest-capture-buffer-reuse-2026-12-20) rejected retaining extra encoder references. The guest must still recognize a buffer that is already live.

- [x] When the guest imports another DMA-BUF descriptor, let the kernel identify the buffer. In [virgl_drm_winsys_resource_create_handle()], return the saved memory type on a handle match. Keep the new descriptor's plane, stride, offset and modifier for the [import checks]. Never match by descriptor number.
- [x] In [check_protocol()], exercise repeated and recycled descriptors, invalid layouts and missing handles. Keep the source, conversion and coded buffer waits for every picture.

[virgl_drm_winsys_resource_create_handle()]: ../../../../docs/research/patches/mesa/0012-direct-video-processing.patch#L361
[import checks]: ../../../../docs/research/patches/mesa/0012-direct-video-processing.patch#L90

The direct path covers the observable operations from capture through encoder submission. The hardware encoder's internal operations are not visible at that boundary. Test readbacks must stay outside the stream.

[Windows renderer]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0026-time-direct-video.patch#L259
[producer submissions]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0026-time-direct-video.patch#L20
[direct video events]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0026-time-direct-video.patch#L72
[encoder job]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0026-time-direct-video.patch#L156
[observer timing report]: https://github.com/nyc-design/Gamer-Arcade/blob/fcd69d2dbc89ecc575cdb7474e643d9167b17530/hosts/windows/runtime-build/test-direct-video.py#L560
[timing report]: ../../../../hosts/windows/runtime-build/test-direct-video.py#L680
[gamer_direct_video_supported()]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0024-process-direct-video.patch#L282
[check_protocol()]: ../../../../hosts/windows/runtime-build/test-direct-video.py#L16
[vlVaRegisterEncodeTargets()]: ../../../../docs/research/patches/mesa/0012-direct-video-processing.patch#L150
[vkr_video_import_backing()]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0023-share-video-surfaces.patch#L702
[vkr_video_record_transfer()]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0023-share-video-surfaces.patch#L155
[vkr_video_submit()]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0023-share-video-surfaces.patch#L529
[vlVaProcessEncodeTarget()]: ../../../../docs/research/patches/mesa/0012-direct-video-processing.patch#L247
[virgl_process_encode_target()]: ../../../../docs/research/patches/mesa/0012-direct-video-processing.patch#L21
[gamer_convert_direct_video()]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0024-process-direct-video.patch#L518
[gamer_submit_direct_video()]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0024-process-direct-video.patch#L581
[gamer_retire_direct_video()]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0024-process-direct-video.patch#L367
[vkr_video_retire()]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0023-share-video-surfaces.patch#L679
[check_frames()]: ../../../../hosts/windows/runtime-build/test-direct-video.py#L577
[polled renderer]: ../../../../hosts/windows/runtime-build/patches/virglrenderer/0025-wake-qemu-on-gpu-completion.patch#L95
[virtio_gpu_virgl_watch_fences()]: ../../../../hosts/windows/runtime-build/patches/qemu/0037-wake-virgl-fence-poll-on-renderer-event.patch#L73
[virtio_gpu_virgl_fence_wake()]: ../../../../hosts/windows/runtime-build/patches/qemu/0037-wake-virgl-fence-poll-on-renderer-event.patch#L54
[virtio_gpu_virgl_unwatch_fences()]: ../../../../hosts/windows/runtime-build/patches/qemu/0037-wake-virgl-fence-poll-on-renderer-event.patch#L97
