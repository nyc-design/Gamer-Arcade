#!/usr/bin/env python3
"""Check the direct video protocol and recorded GPU transfers independently of encoder selection."""

import argparse
import json
import os
from pathlib import Path
import re
import shlex
import statistics
import subprocess
import tempfile


# IMPLEMENTED: check_protocol
def check_protocol(renderer: Path, mesa: Path) -> None:
    """Compare the patched source trees in renderer and mesa against the direct video wire format."""
    # Mesa reserves command 64 for the GBM modifier query.
    host = renderer / 'src'
    guest = mesa / 'src/virtio/virtio-gpu'
    if (host / 'virgl_direct_video.h').read_bytes() != (guest / 'virgl_direct_video.h').read_bytes():
        raise ValueError('Guest and host disagree on the direct video payload')
    # A recovery keyframe may read the held image again without a new Vulkan write.
    direct = (host / 'vrend/virgl_video_win32_direct.h').read_text()
    submit = (host / 'venus/vkr_video_submit.h').read_text()
    if (re.search(r'source->released\s*=(?!=)', direct) or
            'images[index]->released = transfers->items[index].release;' not in submit or
            '!source->released || source->failed' not in direct or
            'ID3D11DeviceContext4_Wait(direct_context, source->fence, release)' not in direct or
            'ID3D11DeviceContext4_Signal(direct_context, source->fence, release + 1)' not in direct or
            'source->value = release + 1;' not in direct):
        raise ValueError('Only producer transitions can change ownership between synchronized reads')
    # Reuse only the adapter verified for this device, and still reject foreign capture images.
    conversion = direct[direct.index('gamer_convert_direct_video('):direct.index('    struct gamer_video_slot *slot = gamer_reserve_slot(')]
    if ('if (ok) direct_adapter = probe->adapter;' not in direct or
            'direct_adapter = 0;' not in direct or 'gamer_video_adapter(' in conversion or
            'const uint64_t adapter = direct_adapter;' not in conversion or
            'adapter != source->adapter' not in conversion):
        raise ValueError('Conversion must check the capture adapter against the probed device')

    # The normal lifetime trace must remain readable without opting in to per-frame timing.
    trace = direct.index('static void direct_trace(')
    compile_and_run(host, r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef struct { long long QuadPart; } LARGE_INTEGER;
struct gamer_shared_image {
    uint64_t serial, producer_release;
    LARGE_INTEGER producer_qpc;
    long imports, attachments, type_requests;
};
static char message[512];
static const char *mode;
#define getenv(name) mode
#define QueryPerformanceCounter(stamp) ((stamp)->QuadPart = 100)
#define InterlockedCompareExchange(value, exchange, comparand) (*(value))
#define virgl_info(...) snprintf(message, sizeof(message), __VA_ARGS__)
''' + direct[trace:direct.index('\n}', trace) + 2] + r'''
int main(void) {
    struct gamer_shared_image source = {11, 7, {90}, 1, 4, 3};
    direct_trace("capture", 1, 2, &source, 7, 0, "");
    assert(!message[0]);
    mode = "1";
    direct_trace("capture", 1, 2, &source, 7, 0, "");
    assert(strstr(message, "\"source\":11,") && !strstr(message, "qpc"));
    mode = "timing";
    direct_trace("capture", 1, 2, &source, 7, 0, "");
    assert(strstr(message, "\"qpc\":100,\"producer_qpc\":90,\"producer_release\":7,"
                           "\"imports\":1,\"attachments\":4,\"type_requests\":3}\n"));
    direct_trace("source_done", 1, 2, NULL, 0, 5, "");
    assert(strstr(message, "\"qpc\":100}") && !strstr(message, "imports"));
}
''')
    # Polling an unfinished job needs no GL context. Feedback needs one activation per batch, before the first callback.
    encoder = (host / 'vrend/virgl_video_win32_gpu_input.h').read_text()
    queue = encoder[encoder.index('#define GAMER_ENCODE_JOBS'):encoder.index('} g_encode_jobs;') + len('} g_encode_jobs;')]
    lookup = encoder.index('static struct gamer_encode_job *gamer_job_at(')
    poll = encoder.index('void virgl_video_encode_poll(')
    compile_and_run(host, r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
typedef int CRITICAL_SECTION, CONDITION_VARIABLE, IMFSample;
typedef struct { long long QuadPart; } LARGE_INTEGER;
static long long counter = 70;
#define QueryPerformanceCounter(stamp) ((stamp)->QuadPart = ++counter)
struct virgl_video_codec { int id; } codec;
struct virgl_video_dma_buf { int unused; };
#define EnterCriticalSection(lock) assert(++*(lock) == 1)
#define LeaveCriticalSection(lock) assert(--*(lock) == 0)
#define WakeAllConditionVariable(condition) ((void)0)
static char message[512];
#define virgl_info(...) snprintf(message, sizeof(message), __VA_ARGS__)
#define virgl_error(...) ((void)0)
#define gamer_ms_since(start) ((start).QuadPart)
#define gamer_break_codec_locked(codec) abort()
''' + queue + encoder[lookup:encoder.index('\n}', lookup) + 2] + r'''
static unsigned activations, callbacks;
static void prepare(void) {
    assert(!g_encode_jobs.lock);
    activations++;
}
static void complete(struct virgl_video_codec *owner, struct virgl_video_dma_buf *buffer,
                     void *unused, unsigned count, const void **data, const unsigned *sizes) {
    assert(!g_encode_jobs.lock && owner == &codec && activations == 1);
    assert(g_encode_jobs.completed_seq == callbacks);
    assert(count == (callbacks == 0 ? 1 : 0));
    assert(sizes[0] == (callbacks == 0 ? 7 : 0));
    callbacks++;
}
struct callbacks { void (*encode_completed)(struct virgl_video_codec *, struct virgl_video_dma_buf *,
                                            void *, unsigned, const void **, const unsigned *); } hooks = {complete};
static struct { struct callbacks *callbacks; } g_vid = {&hooks};
''' + encoder[poll:encoder.index('\n}', poll) + 2] + r'''
int main(void) {
    const uint8_t padded[] = {0,0,0,1,2,1,0x80, 0,0,0,1,0x4c,1,0xff,0xff,0x80};
    assert(gamer_coded_size(padded, sizeof(padded), true) == 7);
    assert(gamer_coded_size(padded, sizeof(padded), false) == sizeof(padded));
    for (unsigned size = 0; size < sizeof(padded); size++)
        assert(gamer_coded_size(padded, size, true) == size);
    for (unsigned index = 7; index < sizeof(padded); index++) {
        uint8_t damaged[sizeof(padded)];
        memcpy(damaged, padded, sizeof(padded));
        damaged[index] ^= 1;
        assert(gamer_coded_size(damaged, sizeof(damaged), true) == sizeof(damaged));
    }
    const uint8_t escaped[] = {0,0,0,1,2,1,0x80, 0,0,3,0,1,0x4c,1,0xff,0x80};
    assert(gamer_coded_size(escaped, sizeof(escaped), true) == sizeof(escaped));
    g_encode_jobs.initialized = true;
    g_encode_jobs.count = 2;
    g_encode_jobs.frequency.QuadPart = 1000;
    *gamer_job_at(0) = (struct gamer_encode_job){.seq=1, .codec=&codec, .state=GAMER_JOB_IN_MFT,
        .coded=malloc(sizeof(padded)), .coded_size=sizeof(padded), .omit_hevc_filler=true,
        .trace_frame=48, .encode_start={20}, .enqueued={30}, .queued_at={40}, .output_event={50}, .output_ready={60}};
    memcpy(gamer_job_at(0)->coded, padded, sizeof(padded));
    *gamer_job_at(1) = (struct gamer_encode_job){.seq=2, .codec=&codec, .state=GAMER_JOB_FAILED};
    virgl_video_encode_poll(prepare);
    assert(!activations && !callbacks && !g_encode_jobs.completed_seq);
    gamer_job_at(0)->state = GAMER_JOB_DONE;
    virgl_video_encode_poll(prepare);
    assert(activations == 1 && callbacks == 2 && g_encode_jobs.completed_seq == 2);
    assert(!strcmp(message, "direct-video {\"op\":\"timing\",\"frame\":48,\"frequency\":1000,"
                   "\"encode_start\":20,\"enqueued\":30,\"dequeued\":40,\"output_event\":50,"
                   "\"output_ready\":60,\"polled\":71,\"feedback\":72}\n"));
    virgl_video_encode_poll(prepare);
    assert(activations == 1 && !g_encode_jobs.count && !g_encode_jobs.lock);
}
''')
    # Reuse only a retired conversion. A held frame still needs the source wait and both fence signals.
    windows = (host / 'vrend/virgl_video_win32.c').read_text()
    capability = windows.index('    codec->encoder_preserves_input =\n')
    decision = direct.index('    struct gamer_video_request conversion = *request;')
    accepted = direct.index('            slot->accepted = true;')
    prepare = direct.index('void gamer_prepare_released_video(')
    detach = direct.index('static void gamer_drop_codec_slot(')
    compile_and_run(host, r'''
#include <assert.h>
#include "virgl_direct_video.h"
#define HRESULT int
#define SUCCEEDED(result) ((result) >= 0)
#define MFT_INPUT_STREAM_PROCESSES_IN_PLACE 0x800
#define IMFTransform_GetInputStreamInfo(transform, stream, info) status
static struct encoder { bool encoder_preserves_input; } encoder;
static void configure(int status, unsigned flags) {
    struct encoder *codec = &encoder;
    struct { unsigned dwFlags; } input_info = {flags};
''' + windows[capability:windows.index('\ndone:', capability)] + r'''
}
static struct gamer_shared_image {
    uint64_t serial, value, adapter, last_video_slot;
    unsigned width, height;
    int fence;
    bool failed;
} image = {.serial=5, .value=7, .adapter=3, .width=80, .height=60, .fence=1};
static struct gamer_video_slot {
    uint64_t frame, serial, adapter;
    unsigned source_width, source_height;
    int busy;
    bool accepted;
''' + direct[direct.index('    bool preserved;'):direct.index('    struct gamer_video_slot *next_conversion;')] + r'''
} output = {.serial=9, .adapter=3, .source_width=80, .source_height=60};
static struct gamer_video_slot *early_slot;
static bool early_video;
static uint64_t direct_frame, last_wait;
static int conversion_fence = 2, expected_fence, failed_fence;
static int waits, signals, blits, failure, blit_failure, flushes, errors, locked;
static int signal_fence(int fence, uint64_t value) {
    assert(fence == expected_fence++);
    assert(value == (fence == 1 ? image.value + 1 : output.frame));
    signals++;
    return fence == failed_fence ? -1 : 0;
}
#define S_OK 0
#define direct_trace(op,frame,adapter,source,tick,texture,reason) assert((tick) == (prepared ? last_wait : image.value))
#define InterlockedIncrement64(ptr) (++*(ptr))
#define FAILED(result) ((result) < 0)
#define ID3D11DeviceContext4_Wait(context,fence,tick) (assert((tick) == image.value), last_wait = (tick), expected_fence = 1, ++waits, failure)
#define ID3D11DeviceContext4_Signal(context,fence,value) signal_fence(fence,value)
#define ID3D11DeviceContext_Flush(context) (++flushes)
#define gamer_blt(source,slot,request) (++blits, blit_failure)
#define virgl_error(...) (++errors)
#define InterlockedCompareExchange(ptr,new,expected) (*(ptr) == (expected) ? (*(ptr) = (new), (expected)) : *(ptr))
#define InterlockedExchange(ptr,value) (*(ptr) = (value))
#define AcquireSRWLockExclusive(lock) (++locked)
#define ReleaseSRWLockExclusive(lock) (--locked)
#define gamer_slot_release(slot) assert(!locked && early_slot != (slot))
''' + direct[prepare:direct.index('\n}', prepare) + 2] + '\n' + direct[detach:direct.index('\n}', detach) + 2] + r'''
static int submit(struct gamer_video_request *request, bool accept) {
    struct gamer_shared_image *source = &image;
    struct gamer_video_slot *slot = &output;
    struct encoder *codec = &encoder;
    uint64_t release = source->value;
''' + direct[decision:direct.index('        /* This wake is advisory.', decision)] + r'''
        if (accept) {
''' + direct[accepted:direct.index('            direct_trace("accepted"', accepted)] + r'''
        }
        return prepared ? 2 : reuse;
    }
    return -1;
}
int main(void) {
    struct gamer_video_request request = {1, 3, 4, 5, 0, 0, 80, 60, 80, 60, 1, 2, 1};
    configure(0, 0);
    assert(submit(&request, true) == 0);
    request.source++;
    request.target++;
    assert(submit(&request, true) == 1);
    assert(submit(&request, true) == 1);
    assert(waits == 3 && signals == 6 && blits == 1 && image.value == 10);
    image.value++;
    assert(submit(&request, true) == 0);
    image.serial++;
    assert(submit(&request, true) == 0);
    request.left = 2;
    assert(submit(&request, true) == 0);
    request.output_range = 2;
    assert(submit(&request, false) == 0);
    assert(submit(&request, true) == 0);
    configure(0, MFT_INPUT_STREAM_PROCESSES_IN_PLACE);
    assert(submit(&request, true) == 1);
    assert(submit(&request, true) == 0);
    configure(-1, 0);
    assert(submit(&request, true) == 0);
    configure(0, 0);
    assert(submit(&request, true) == 0);
    assert(waits == 12 && signals == 24 && blits == 9);
    failure = -1;
    assert(submit(&request, true) == -1);
    assert(waits == 13 && signals == 24 && blits == 9 && !output.preserved);
    assert(!early_slot && !image.last_video_slot);
    failure = 0;
    early_video = true;
    assert(submit(&request, true) == 0 && early_slot == &output);
    image.value++;
    output.busy = 1;
    gamer_prepare_released_video(&image);
    assert(!output.prepared_release && output.busy && !flushes);
    output.busy = 0;
    image.width++;
    gamer_prepare_released_video(&image);
    assert(!output.prepared_release && !flushes);
    image.width--;
    gamer_prepare_released_video(&image);
    assert(output.prepared_release && !output.busy && flushes == 1 && !image.last_video_slot);
    assert(submit(&request, true) == 2);
    assert(waits == 15 && signals == 28 && blits == 11);
    assert(submit(&request, true) == 1);
    image.value++;
    gamer_prepare_released_video(&image);
    request.output_range = 1;
    assert(submit(&request, true) == 0);
    image.value++;
    gamer_prepare_released_video(&image);
    image.value++;
    assert(submit(&request, true) == 0);
    image.value++;
    blit_failure = -1;
    gamer_prepare_released_video(&image);
    assert(!output.prepared_release && !image.failed && flushes == 4);
    blit_failure = 0;
    assert(submit(&request, true) == 0);
    image.value++;
    gamer_prepare_released_video(&image);
    direct_frame++;
    assert(submit(&request, true) == 0 && output.frame == direct_frame);
    image.value++;
    failed_fence = 2;
    gamer_prepare_released_video(&image);
    assert(!output.prepared_release && !image.failed && flushes == 6);
    failed_fence = 0;
    assert(submit(&request, true) == 0);
    image.value++;
    failed_fence = 1;
    gamer_prepare_released_video(&image);
    assert(!output.prepared_release && !output.busy && image.failed && errors == 1);
    gamer_drop_codec_slot(&output);
    assert(!early_slot);
}
''')
    # A slot can keep its processor across frames, but each blit must bind its own capture texture.
    setup = direct[direct.index('    HRESULT hr = S_OK;', direct.index('static HRESULT gamer_blt(')):
                   direct.index('    ID3D11VideoProcessor *processor = slot->processor;')]
    resize = direct[direct.index('        if (slot && (slot->width'):direct.index('            gamer_drop_codec_slot(slot);', direct.index('static struct gamer_video_slot *gamer_reserve_slot('))]
    compile_and_run(host, r'''
#include <assert.h>
#include <stddef.h>
#define HRESULT int
#define S_OK 0
#define SUCCEEDED(status) ((status) >= 0)
struct slot { unsigned width, height, source_width, source_height; int caps, processor, output; };
static int enumerations, processors, outputs, inputs;
#define ID3D11VideoDevice_CreateVideoProcessorEnumerator(d,desc,out) (*(out) = ++enumerations, 0)
#define ID3D11VideoDevice_CreateVideoProcessor(d,c,index,out) (*(out) = ++processors, 0)
#define ID3D11VideoDevice_CreateVideoProcessorOutputView(d,t,c,desc,out) (*(out) = ++outputs, 0)
#define ID3D11VideoDevice_CreateVideoProcessorInputView(d,t,c,desc,out) (*(out) = ++inputs, 0)
static int bind_frame(struct slot *slot, unsigned width, unsigned height, unsigned source_width, unsigned source_height) {
    int input = 0;
''' + resize + r'''
        return -1;
    }
''' + setup + r'''
    assert(SUCCEEDED(hr));
    return input;
}
int main(void) {
    struct slot slot = {1920, 1080, 2400, 1504};
    assert(bind_frame(&slot, 1920, 1080, 2400, 1504) == 1);
    assert(bind_frame(&slot, 1920, 1080, 2400, 1504) == 2);
    assert(enumerations == 1 && processors == 1 && outputs == 1);
    assert(bind_frame(&slot, 1920, 1080, 2400, 1440) == -1);
    assert(bind_frame(&slot, 1920, 1080, 2560, 1504) == -1);
    assert(bind_frame(&slot, 1280, 720, 2400, 1504) == -1);
}
''')
    # Reimport the same kernel buffer through different descriptors and reject invalid layouts even on a match.
    gallium = mesa / 'src/gallium'
    driver = gallium / 'drivers/virgl'
    winsys = (gallium / 'winsys/virgl/drm/virgl_drm_winsys.c').read_text()
    resource = (driver / 'virgl_resource.c').read_text()
    lookup = winsys.index('static struct virgl_hw_res *\nvirgl_drm_winsys_resource_create_handle(')
    allocate = winsys.index('   res = CALLOC_STRUCT(virgl_hw_res);', lookup)
    done = winsys.index('\ndone:', allocate)
    imported = resource.index('   res->imported_image =', resource.index('virgl_resource_from_handle('))
    compile_and_run(guest, r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#define UNUSED
#define VIRGL_MAX_PLANE_COUNT 4
#define _debug_printf(...) ((void)0)
#define p_atomic_inc_return(ptr) (++*(ptr))
#define mtx_lock(ptr) assert(++*(ptr) == 1)
#define mtx_unlock(ptr) assert(--*(ptr) == 0)
#define virgl_drm_winsys(ws) ((struct virgl_drm_winsys *)(ws))
#define util_hash_table_get(table, key) (table[(uintptr_t)(key)])
enum { WINSYS_HANDLE_TYPE_FD, WINSYS_HANDLE_TYPE_SHARED };
struct pipe_resource;
struct virgl_winsys { int unused; };
struct winsys_handle { uint32_t handle, type, plane, stride, offset; uint64_t modifier; };
struct drm_gem_open { int unused; };
struct drm_virtgpu_resource_info { int unused; };
struct virgl_hw_res { struct { int count; } reference; int needed_references; uint32_t blob_mem; };
struct virgl_drm_winsys {
    struct virgl_winsys base;
    int fd, bo_handles_mutex;
    struct virgl_hw_res *bo_names[2], *bo_handles[2];
};
static unsigned kernel_handle;
static int drmPrimeFDToHandle(int fd, int descriptor, uint32_t *handle) {
    assert(descriptor == 11 || descriptor == 15);
    *handle = kernel_handle;
    return 0;
}
''' + winsys[lookup:allocate] + r'''
   /* A miss must reach allocation rather than alias a recycled descriptor. */
   assert(!res);
   (void)open_arg;
   (void)info_arg;
''' + winsys[done:winsys.index('\n}', done) + 2] + r'''
static bool reimport(struct virgl_drm_winsys *device, struct winsys_handle input) {
    struct { uint32_t blob_mem; bool imported_image; } image = {0}, *res = &image;
    uint32_t plane = 0, stride = 0, plane_offset = 0;
    uint64_t modifier = 0;
    struct virgl_hw_res *buffer = virgl_drm_winsys_resource_create_handle(&device->base, &input,
        NULL, &plane, &stride, &plane_offset, &modifier, &res->blob_mem);
    assert(!device->bo_handles_mutex && buffer == device->bo_handles[kernel_handle]);
    assert(stride == input.stride && modifier == input.modifier);
    if (!buffer) return false;
    assert(res->blob_mem == buffer->blob_mem);
''' + resource[imported:resource.index('\n', imported)] + r'''
    return res->imported_image;
}
int main(void) {
    struct virgl_hw_res buffer = {.reference.count=1, .blob_mem=2};
    struct virgl_hw_res classic = {.reference.count=1, .blob_mem=0};
    struct virgl_drm_winsys device = {.bo_handles={&buffer, &classic}};
    struct winsys_handle input = {.handle=11, .type=WINSYS_HANDLE_TYPE_FD, .stride=128, .modifier=42};
    assert(reimport(&device, input));
    input.handle = 15;
    input.stride = 256;
    assert(reimport(&device, input) && buffer.reference.count == 3);
    input.plane = 1;
    assert(!reimport(&device, input));
    input.plane = 0;
    input.offset = 64;
    assert(!reimport(&device, input));
    input.offset = 0;
    kernel_handle = 1;
    assert(!reimport(&device, input) && buffer.reference.count == 5 && classic.reference.count == 2);
    device.bo_handles[1] = NULL;
    assert(!reimport(&device, input));
}
''')

    # Exercise the VA frontend itself with a new surface that already has a clear fence.
    frontend = (mesa / 'src/gallium/frontends/va/postproc.c').read_text()
    start = frontend.index('static VAStatus\nvlVaProcessEncodeTarget(')
    end = frontend.index('\n}', start) + 2
    surface_test = r'''
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
typedef int VAStatus;
enum { VA_STATUS_SUCCESS, VA_STATUS_ERROR_OPERATION_FAILED };
struct pipe_fence_handle { int refs; } clear, conversion;
struct pipe_video_buffer { int unused; } output;
struct pipe_vpp_desc {
    struct pipe_video_buffer *dst;
    struct { struct pipe_fence_handle *in_fence, **out_pipe_fence; } base;
};
struct pipe_screen {
    void (*fence_reference)(struct pipe_screen *, struct pipe_fence_handle **, struct pipe_fence_handle *);
};
struct pipe_context { struct pipe_screen *screen; };
struct pipe_video_codec {
    struct pipe_context *context;
    int (*process_frame)(struct pipe_video_codec *, struct pipe_video_buffer *, const struct pipe_vpp_desc *);
};
struct vlVaEncodeTarget { struct pipe_video_codec *encoder; bool pending; };
typedef struct {
    struct vlVaEncodeTarget *encode_target;
    struct pipe_video_buffer *buffer;
    struct pipe_fence_handle *pipe_fence;
} vlVaSurface;
static void reference(struct pipe_screen *screen, struct pipe_fence_handle **dst, struct pipe_fence_handle *src) {
    if (src) src->refs++;
    if (*dst) (*dst)->refs--;
    *dst = src;
}
static int calls, fail, missing;
static int process(struct pipe_video_codec *codec, struct pipe_video_buffer *src, const struct pipe_vpp_desc *request) {
    calls++;
    assert(request->dst == &output);
    if (!missing) reference(codec->context->screen, request->base.out_pipe_fence, &conversion);
    return fail;
}
''' + frontend[start:end] + r'''
int main(void) {
    struct pipe_screen screen = {reference};
    struct pipe_context context = {&screen};
    struct pipe_video_codec encoder = {&context, process};
    struct vlVaEncodeTarget target = {&encoder, false};
    vlVaSurface dst = {&target, &output, &clear};
    struct pipe_video_buffer source = {0};
    struct pipe_vpp_desc request = {0};
    clear.refs = 1;
    missing = 1;
    assert(vlVaProcessEncodeTarget(&dst, &source, &request) == VA_STATUS_ERROR_OPERATION_FAILED);
    assert(calls == 1 && dst.pipe_fence == &clear && clear.refs == 1 && !target.pending);
    missing = 0;
    fail = 1;
    assert(vlVaProcessEncodeTarget(&dst, &source, &request) == VA_STATUS_ERROR_OPERATION_FAILED);
    assert(calls == 2 && dst.pipe_fence == &clear && clear.refs == 1 && !conversion.refs);
    fail = 0;
    assert(vlVaProcessEncodeTarget(&dst, &source, &request) == VA_STATUS_SUCCESS);
    assert(calls == 3 && dst.pipe_fence == &conversion && conversion.refs == 1 && !clear.refs);
    assert(vlVaProcessEncodeTarget(&dst, &source, &request) == VA_STATUS_ERROR_OPERATION_FAILED);
    assert(calls == 3 && target.pending);
    reference(&screen, &dst.pipe_fence, NULL);
    target.pending = false;
    request.base.in_fence = &clear;
    assert(vlVaProcessEncodeTarget(&dst, &source, &request) == VA_STATUS_ERROR_OPERATION_FAILED);
    assert(calls == 3 && !conversion.refs);
    request.base.in_fence = NULL;
    assert(vlVaProcessEncodeTarget(&dst, &source, &request) == VA_STATUS_SUCCESS);
    assert(calls == 4 && conversion.refs == 1);
    return 0;
}
'''
    compile_and_run(guest, surface_test)
    for root in (host, guest):
        protocol = (root / 'virgl_protocol.h').read_text()
        commands = re.search(r'enum virgl_context_cmd\s*\{.*?\};', protocol, re.S)
        capability = re.search(r'^#define VIRGL_CAP_V2_DIRECT_VIDEO\s+[^\n]+',
                               (root / 'virgl_hw.h').read_text(), re.M)
        if not commands or not capability:
            raise ValueError(f'Missing direct video negotiation in {root}')

        # Exercise the decoder with valid fields and reject missing negotiation, malformed lengths, wrong versions and unsupported conversions.
        source = commands[0] + '\n' + capability[0] + r'''
#include <assert.h>
#include "virgl_direct_video.h"
_Static_assert(VIRGL_CCMD_GET_PIPE_RESOURCE_LAYOUT == 63, "layout");
_Static_assert(VIRGL_CCMD_QUERY_GBM_FORMAT_MODIFIER == 64, "GBM");
_Static_assert(VIRGL_CCMD_DIRECT_VIDEO == 65, "direct");
_Static_assert(VIRGL_CAP_V2_DIRECT_VIDEO == (1u << 20), "capability");
int main(void) {
    struct gamer_video_request request = {1, 3, 7, 4, 16, 8, 2416, 1512, 1920, 1080, 1, 2, 1};
    struct gamer_video_request decoded;
    uint32_t words[13];
    memcpy(words, &request, sizeof(words));
    assert(!virgl_direct_video_decode(false, words, 13, &decoded));
    assert(!virgl_direct_video_decode(true, words, 12, &decoded));
    assert(!virgl_direct_video_decode(true, words, 14, &decoded));
    assert(virgl_direct_video_decode(true, words, 13, &decoded));
    assert(virgl_direct_video_valid(&decoded, 2432, 1512, 1920, 1088));
    assert(!virgl_direct_video_valid(&decoded, 2400, 1512, 1920, 1088));
    assert(!virgl_direct_video_valid(&decoded, 2432, 1512, 1920, 1078));
    for (unsigned i = 0; i < 13; i++) {
        uint32_t saved = words[i];
        words[i] = (i >= 1 && i <= 3) ? 0 : UINT32_MAX;
        assert(!virgl_direct_video_decode(true, words, 13, &decoded) ||
               !virgl_direct_video_valid(&decoded, 2432, 1512, 1920, 1088));
        words[i] = saved;
    }
    return 0;
}
'''
        compile_and_run(root, source)

    # An unreadable or faster hardware default must not become a different encoder preset.
    effort = encoder.index('        VARIANT effort;')
    compile_and_run(host, r'''
#include <assert.h>
typedef struct { unsigned vt, ulVal; } VARIANT;
#define VT_UI4 19
#define SUCCEEDED(status) ((status) >= 0)
#define VariantInit(value) (*(value) = (VARIANT){0})
#define VariantClear(value) (++cleared)
#define ICodecAPI_GetValue(api,property,out) (*(out) = current, status)
#define gamer_codec_api_set(codec,property,value) (++writes, current.ulVal = value)
#define virgl_info(...) (++logs)
static int writes, logs, cleared;
static unsigned configure(int status, VARIANT current) {
''' + encoder[effort:encoder.index('        /* CODECAPI_AVLowLatencyMode', effort)] + r'''
    return current.ulVal;
}
int main(void) {
    assert(configure(-1, (VARIANT){VT_UI4, 100}) == 100);
    assert(configure(0, (VARIANT){11, 100}) == 100);
    assert(configure(0, (VARIANT){VT_UI4, 101}) == 101);
    assert(configure(0, (VARIANT){VT_UI4, 50}) == 50);
    assert(configure(0, (VARIANT){VT_UI4, 0}) == 0);
    assert(!writes && !logs && cleared == 5);
    assert(configure(0, (VARIANT){VT_UI4, 100}) == 50);
    assert(writes == 1 && logs == 1 && cleared == 6);
}
''')

    # A guest fence must cover the release, even when there was no previous reader.
    start = submit.index('   VkTimelineSemaphoreSubmitInfo acquire =')
    compile_and_run(host, r'''
#include <assert.h>
#include <stdbool.h>
#include "venus/venus-protocol/vulkan_core.h"
static unsigned calls, requests, fences;
static bool fail;
static VkSubmitInfo guest[2];
static VkResult record(VkQueue handle, unsigned count, const VkSubmitInfo *records, VkFence fence) {
    calls++;
    assert(!fences);
    for (unsigned index = 0; index < count; index++) {
        const VkSubmitInfo *record = &records[index];
        const VkTimelineSemaphoreSubmitInfo *timeline = record->pNext;
        if (record->pNext == guest) {
            assert(record->commandBufferCount == 1);
            requests = requests * 10 + 2;
        } else if (record->waitSemaphoreCount) {
            assert(record->waitSemaphoreCount == 1 && timeline->waitSemaphoreValueCount == 1);
            assert(record->pWaitDstStageMask[0] == VK_PIPELINE_STAGE_ALL_COMMANDS_BIT);
            assert(timeline->pWaitSemaphoreValues[0] == 7);
            requests = requests * 10 + 1;
        } else {
            assert(record->signalSemaphoreCount == 1 && timeline->signalSemaphoreValueCount == 1);
            assert(timeline->pSignalSemaphoreValues[0] == 8);
            requests = requests * 10 + 3;
        }
    }
    fences += fence != VK_NULL_HANDLE;
    return fail ? VK_ERROR_DEVICE_LOST : VK_SUCCESS;
}
static VkResult run(unsigned count, unsigned wait_count, unsigned images, bool modern) {
    calls = requests = fences = 0;
    struct { unsigned count; } transfer = {images}, *transfers = &transfer;
    struct request { unsigned submitCount; VkSubmitInfo *pSubmits; } request = {count, guest};
    struct { struct request *legacy, *modern; } input = {modern ? NULL : &request, &request}, *batch = &input;
    struct { PFN_vkQueueSubmit QueueSubmit, QueueSubmit2; } driver = {record, record}, *vk = &driver;
    VkQueue handle = VK_NULL_HANDLE;
    VkFence fence = (VkFence)(uintptr_t)1;
    VkSemaphore waits[1] = {0}, signals[1] = {0};
    VkPipelineStageFlags stages[] = {VK_PIPELINE_STAGE_ALL_COMMANDS_BIT};
    uint64_t values[] = {7}, next[] = {8};
    VkResult result = VK_SUCCESS;
''' + submit[start:submit.index('done:', start)] + r'''
done:
    assert(fences == 1);
    return result;
}
int main(void) {
    guest[0].pNext = guest;
    guest[0].commandBufferCount = 1;
    guest[1] = guest[0];
    assert(run(1, 0, 0, false) == VK_SUCCESS && calls == 1 && requests == 2);
    assert(run(1, 0, 1, false) == VK_SUCCESS && calls == 1 && requests == 23);
    assert(run(1, 1, 1, false) == VK_SUCCESS && calls == 1 && requests == 123);
    assert(run(2, 1, 1, false) == VK_SUCCESS && calls == 3 && requests == 1223);
    assert(run(1, 1, 1, true) == VK_SUCCESS && calls == 3 && requests == 123);
    fail = true;
    assert(run(1, 1, 1, false) == VK_ERROR_DEVICE_LOST && calls == 1);
}
''')


def compile_and_run(root: Path, program: str) -> None:
    """Compile and execute program with headers from root."""
    with tempfile.TemporaryDirectory() as temp:
        binary = Path(temp) / 'video.exe'
        subprocess.run([*shlex.split(os.getenv('CC', 'cc')), '-std=c11', '-Wall', '-Werror',
                        '-I', root, '-x', 'c', '-', '-o', binary], input=program, text=True, check=True)
        subprocess.run([binary], check=True)


# IMPLEMENTED: check_frames
def check_frames(events: Path, require_timings: bool = False) -> None:
    """Validate events and reject untimed sessions when require_timings is set."""
    captures = {}
    timings = {}
    active = {}
    sources = {}
    outputs = {}
    retired = {}
    reused = 0
    releases = {}
    seen = set()
    submitted = 0
    with events.open(encoding='utf-8') as stream:
        for number, line in enumerate(stream, 1):
            event = json.loads(line)
            frame = event['frame']
            operation = event['op']
            error = ValueError(f'Invalid {operation} for frame {frame} at line {number}')
            # Feedback and tracked-sample retirement are independent. Neither can release the other's obligation.
            if operation == 'timing':
                if frame in timings or frame not in seen:
                    raise error
                timings[frame] = event
                continue
            # Match the capture allocation, adapter and producer release to the actual video processor input, not just a frame number.
            if operation == 'capture':
                key = (event['adapter'], event['source'])
                if (not all(key) or frame in seen or key in sources or
                        event['release'] <= releases.get(key, 0)):
                    raise error
                seen.add(frame)
                sources[key] = frame
                releases[key] = event['release']
                active[frame] = event
                if 'qpc' in event:
                    captures[frame] = event | {'capture': event['qpc']}
                continue
            if frame not in active:
                raise error
            capture = active[frame]
            key = (capture['adapter'], capture['source'])
            # Reject raw CPU transfers, staging, intermediate copies, redundant draws and a different texture at hardware submission.
            if operation in ('convert', 'reuse'):
                if (capture['op'] != 'capture' or event['adapter'] != key[0] or event['source'] != key[1]
                        or event['release'] != capture['release'] or not event['texture']
                        or event['texture'] in outputs or event['format'] != 'NV12'):
                    raise error
                # Only the preceding retired use of this texture can supply a held picture.
                previous = retired.pop(event['texture'], None)
                if operation == 'reuse':
                    if (previous != (key, capture['release']) or
                            capture.get('producer_release') == capture['release']):
                        raise error
                    reused += 1
                    # The timing stage marks submission of the same GPU fences on both paths.
                    operation = 'convert'
                outputs[event['texture']] = frame
                capture['texture'] = event['texture']
            elif operation == 'source_done':
                if capture['op'] != 'convert' or sources.get(key) != frame:
                    raise error
                del sources[key]
            # Each submission needs a conversion or verified reuse, followed by source and encoder retirement.
            elif operation == 'accepted':
                if (capture['op'] != 'source_done' or event['texture'] != capture['texture']
                        or event['adapter'] != key[0] or event['hardware'] is not True):
                    raise error
                submitted += 1
            elif operation == 'retired':
                if capture['op'] != 'accepted' or event['texture'] != capture['texture']:
                    raise error
                del outputs[capture['texture']]
                retired[capture['texture']] = (key, capture['release'] + 1)
                del active[frame]
            elif operation == 'drop':
                if not event['reason'].strip() or capture['op'] not in ('capture', 'source_done'):
                    raise error
                if capture['op'] == 'capture':
                    del sources[key]
                else:
                    del outputs[capture['texture']]
                del active[frame]
            else:
                raise error
            if frame in captures:
                if operation == 'drop':
                    del captures[frame]
                else:
                    captures[frame][operation] = event.get('qpc')
            capture['op'] = operation

    # Reject missing or duplicate outcomes, unexplained drops and outstanding references after stream teardown.
    if active or outputs or sources or submitted < 2:
        raise ValueError('Incomplete direct video trace or fewer than two submissions')
    if require_timings or captures or timings:
        if len(captures) != submitted:
            raise ValueError('Missing Windows capture timestamps')
        report_timings(captures, timings)
    if reused:
        print(f'Reused {reused} retired conversions without another GPU blit.')


# IMPLEMENTED: report_timings
def report_timings(captures: dict, timings: dict) -> None:
    """Report Windows renderer intervals for accepted captures and their asynchronous job timings."""
    # Require one completed job per accepted frame, even if the encoder returned its texture before output arrived.
    if captures.keys() != timings.keys():
        raise ValueError('Missing or unexpected encoder feedback')
    frequency = next(iter(timings.values())).get('frequency')
    if type(frequency) is not int or frequency <= 0:
        raise ValueError('Invalid performance counter frequency')

    # Check clock frequency, counter ordering and per-source reuse before reporting any intervals.
    stages = ('producer_qpc', 'capture', 'convert', 'source_done', 'encode_start', 'enqueued', 'dequeued',
              'output_event', 'output_ready', 'polled', 'feedback')
    intervals = {pair: [] for pair in zip(stages, stages[1:])}
    intervals['dequeued', 'accepted'] = []
    counters = ('imports', 'attachments', 'type_requests')
    previous = {}
    changes = dict.fromkeys(counters, 0)
    for frame, capture in captures.items():
        job = timings[frame]
        if type(job.get('frequency')) is not int or job['frequency'] != frequency:
            raise ValueError(f'Clock changed at frame {frame}')
        ticks = {name: capture.get(name) for name in (*stages[:4], 'accepted')}
        ticks.update({name: job.get(name) for name in stages[4:]})
        if any(type(tick) is not int or tick <= 0 for tick in ticks.values()):
            raise ValueError(f'Invalid Windows timeline for frame {frame}')
        key = capture['adapter'], capture['source']
        producer = capture.get('producer_release')
        if type(producer) is not int or not 0 < producer <= capture['release']:
            raise ValueError(f'Invalid producer release for frame {frame}')
        if key in previous and producer <= previous[key]['release'] and (
                producer != previous[key]['producer_release'] or ticks['producer_qpc'] != previous[key]['producer_qpc']):
            raise ValueError(f'Inconsistent held picture for frame {frame}')
        for (start, end), values in intervals.items():
            if ticks[end] < ticks[start]:
                raise ValueError(f'{end} preceded {start} for frame {frame}')
            # A second read of an old picture has no new producer submission to time.
            if end != 'capture' or producer == capture['release']:
                values.append((ticks[end] - ticks[start]) * 1000 / frequency)
        for name in counters:
            value = capture.get(name)
            if type(value) is not int or value < 1 or (key in previous and value < previous[key][name]):
                raise ValueError(f'Invalid {name} for frame {frame}')
            if key in previous:
                changes[name] += value - previous[key][name]
        previous[key] = capture

    # Report the median and slow tail of each interval without adding percentiles or mixing guest and Windows clocks.
    print(f'{len(captures)} timed frames on {len(previous)} sources. Counter increases after first use: {changes}')
    for (start, end), values in intervals.items():
        if len(values) < 2:
            print(f'{start} to {end}: fewer than two samples')
            continue
        tail = statistics.quantiles(values, n=100, method='inclusive')[94]
        print(f'{start} to {end} ({len(values)}): median {statistics.median(values):.3f} ms, p95 {tail:.3f} ms')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('renderer', type=Path)
    parser.add_argument('mesa', type=Path)
    parser.add_argument('--events', type=Path)
    parser.add_argument('--timings', action='store_true', help='Require a complete Windows timing trace')
    args = parser.parse_args()
    if args.timings and not args.events:
        parser.error('--timings requires --events')
    check_protocol(args.renderer, args.mesa)
    if args.events:
        check_frames(args.events, args.timings)
