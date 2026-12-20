#!/usr/bin/env python3
"""Check the direct video protocol and recorded GPU transfers independently of encoder selection."""

import argparse
import json
import os
from pathlib import Path
import re
import shlex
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
    # Exercise both Vulkan APIs with the renderer's own submission function and Vulkan types.
    compile_and_run(host, r'''
#include <assert.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>
#include "venus/venus-protocol/vulkan_core.h"
struct vn_device_proc_table { PFN_vkQueueSubmit QueueSubmit; PFN_vkQueueSubmit2 QueueSubmit2; };
struct vkr_device { struct vn_device_proc_table proc_table; };
struct vkr_queue {
    struct vkr_device *device;
    struct { struct { VkQueue queue; } handle; } base;
    int vk_mutex;
};
struct gamer_shared_image { uint64_t serial, value; bool released, failed; };
struct vkr_image {
    struct { VkObjectType type; } base;
    struct gamer_shared_image *video;
    struct vkr_device *video_device;
    VkSemaphore video_timeline;
    uint64_t video_last_signal;
};
struct vkr_video_transfer { unsigned id; uint64_t serial; bool release; };
#define VKR_VIDEO_MAX_IMAGES 32
struct vkr_video_transfers { struct vkr_video_transfer items[VKR_VIDEO_MAX_IMAGES]; unsigned count; bool overflow; };
struct vn_command_vkQueueSubmit { unsigned submitCount; const VkSubmitInfo *pSubmits; VkFence fence; };
struct vn_command_vkQueueSubmit2 { unsigned submitCount; const VkSubmitInfo2 *pSubmits; VkFence fence; };
static struct vkr_image views_for_test[2];
static int gamer_video_lock;
#define vkr_context_get_object(ctx, id) (&views_for_test[id])
#define vkr_video_merge(dest, source) ((void)0)
#define vn_replace_vkQueueSubmit_args_handle(args) ((void)0)
#define vn_replace_vkQueueSubmit2_args_handle(args) ((void)0)
#define vkr_log(...) ((void)0)
#define mtx_lock(lock) assert(++*(lock) == 1)
#define mtx_unlock(lock) assert(--*(lock) == 0)
#define AcquireSRWLockExclusive mtx_lock
#define ReleaseSRWLockExclusive mtx_unlock
''' + submit[submit.index('struct vkr_video_batch {'):] + r'''
static struct vkr_queue queue;
static VkSubmitInfo legacy[7];
static VkSubmitInfo2 modern[7];
static unsigned calls, waits, guest_count;
static VkResult result;
static VkFence original;
static VKAPI_ATTR VkResult VKAPI_CALL submit_legacy(VkQueue handle, uint32_t count, const VkSubmitInfo *entries, VkFence fence) {
    assert(queue.vk_mutex && handle == queue.base.handle.queue && fence == original && ++calls == 1);
    if (!gamer_video_lock) {
        assert(count == guest_count && entries == legacy);
        return result;
    }
    assert(count == waits + guest_count + 1 && !memcmp(entries + waits, legacy, guest_count * sizeof(*entries)));
    if (waits) {
        const VkTimelineSemaphoreSubmitInfo *before = entries->pNext;
        assert(entries->waitSemaphoreCount == 1 && entries->pWaitSemaphores[0] == views_for_test[1].video_timeline);
        assert(entries->pWaitDstStageMask[0] == VK_PIPELINE_STAGE_ALL_COMMANDS_BIT);
        assert(before->waitSemaphoreValueCount == 1 && before->pWaitSemaphoreValues[0] == 4);
    }
    const VkSubmitInfo *last = &entries[count - 1];
    const VkTimelineSemaphoreSubmitInfo *after = last->pNext;
    assert(last->signalSemaphoreCount == 2 && after->signalSemaphoreValueCount == 2);
    for (unsigned index = 0; index < 2; index++) {
        assert(last->pSignalSemaphores[index] == views_for_test[index].video_timeline);
        assert(after->pSignalSemaphoreValues[index] == views_for_test[index].video->value + 1);
    }
    return result;
}
static VKAPI_ATTR VkResult VKAPI_CALL submit_modern(VkQueue handle, uint32_t count, const VkSubmitInfo2 *entries, VkFence fence) {
    assert(queue.vk_mutex && handle == queue.base.handle.queue && fence == original && ++calls == 1);
    if (!gamer_video_lock) {
        assert(count == guest_count && entries == modern);
        return result;
    }
    assert(count == waits + guest_count + 1 && !memcmp(entries + waits, modern, guest_count * sizeof(*entries)));
    if (waits) {
        const VkSemaphoreSubmitInfo *before = entries->pWaitSemaphoreInfos;
        assert(entries->waitSemaphoreInfoCount == 1 && before->semaphore == views_for_test[1].video_timeline);
        assert(before->stageMask == VK_PIPELINE_STAGE_2_ALL_COMMANDS_BIT && before->value == 4);
    }
    const VkSubmitInfo2 *last = &entries[count - 1];
    assert(last->signalSemaphoreInfoCount == 2);
    for (unsigned index = 0; index < 2; index++) {
        const VkSemaphoreSubmitInfo *signal = &last->pSignalSemaphoreInfos[index];
        assert(signal->semaphore == views_for_test[index].video_timeline);
        assert(signal->stageMask == VK_PIPELINE_STAGE_2_ALL_COMMANDS_BIT);
        assert(signal->value == views_for_test[index].video->value + 1);
    }
    return result;
}
int main(void) {
    static struct vkr_device device = {{submit_legacy, submit_modern}};
    queue.device = &device;
    queue.base.handle.queue = (VkQueue)&queue;
    original = (VkFence)&device;
    legacy[1].pNext = modern[1].pNext = &queue;
    for (unsigned api = 0; api < 2; api++) {
        for (unsigned scenario = 0; scenario < 5; scenario++) {
            guest_count = scenario == 4 ? 7 : 2;
            struct vn_command_vkQueueSubmit first = {guest_count, legacy, original};
            struct vn_command_vkQueueSubmit2 second = {guest_count, modern, original};
            calls = 0;
            waits = scenario >= 2;
            result = scenario == 3 ? VK_ERROR_DEVICE_LOST : VK_SUCCESS;
            struct gamer_shared_image images[] = {{.serial=1}, {.serial=2, .value=waits ? 4 : 0}};
            struct vkr_video_batch batch = {.legacy=api ? NULL : &first, .modern=api ? &second : NULL};
            for (unsigned index = 0; index < 2; index++) {
                views_for_test[index] = (struct vkr_image){{VK_OBJECT_TYPE_IMAGE}, &images[index], &device, (VkSemaphore)&images[index]};
                batch.transfers.items[index] = (struct vkr_video_transfer){index, images[index].serial, true};
            }
            batch.transfers.count = scenario ? 2 : 0;
            assert(vkr_video_submit(&queue, &batch) == result);
            assert(calls == 1 && !queue.vk_mutex && !gamer_video_lock);
            for (unsigned index = 0; index < 2; index++) {
                bool submitted = scenario && result == VK_SUCCESS;
                assert(images[index].failed == (result != VK_SUCCESS) && images[index].released == submitted);
                assert(images[index].value == (index && waits ? 4 : 0) + submitted);
                assert(views_for_test[index].video_last_signal == (submitted ? images[index].value : 0));
            }
        }
    }
}
''')
    # Reuse only the adapter verified for this device, and still reject foreign capture images.
    conversion = direct[direct.index('gamer_convert_direct_video('):direct.index('    struct gamer_video_slot *slot = gamer_reserve_slot(')]
    if ('if (ok) direct_adapter = probe->adapter;' not in direct or
            'direct_adapter = 0;' not in direct or 'gamer_video_adapter(' in conversion or
            'const uint64_t adapter = direct_adapter;' not in conversion or
            'adapter != source->adapter' not in conversion):
        raise ValueError('Conversion must check the capture adapter against the probed device')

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
typedef int CRITICAL_SECTION, CONDITION_VARIABLE, LARGE_INTEGER, IMFSample;
struct virgl_video_codec { int id; } codec;
struct virgl_video_dma_buf { int unused; };
#define EnterCriticalSection(lock) assert(++*(lock) == 1)
#define LeaveCriticalSection(lock) assert(--*(lock) == 0)
#define WakeAllConditionVariable(condition) ((void)0)
#define virgl_info(...) ((void)0)
#define virgl_error(...) ((void)0)
#define gamer_ms_since(start) (start)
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
    callbacks++;
}
struct callbacks { void (*encode_completed)(struct virgl_video_codec *, struct virgl_video_dma_buf *,
                                            void *, unsigned, const void **, const unsigned *); } hooks = {complete};
static struct { struct callbacks *callbacks; } g_vid = {&hooks};
''' + encoder[poll:encoder.index('\n}', poll) + 2] + r'''
int main(void) {
    g_encode_jobs.initialized = true;
    g_encode_jobs.count = 2;
    *gamer_job_at(0) = (struct gamer_encode_job){.seq=1, .codec=&codec, .state=GAMER_JOB_IN_MFT};
    *gamer_job_at(1) = (struct gamer_encode_job){.seq=2, .codec=&codec, .state=GAMER_JOB_FAILED};
    virgl_video_encode_poll(prepare);
    assert(!activations && !callbacks && !g_encode_jobs.completed_seq);
    gamer_job_at(0)->state = GAMER_JOB_DONE;
    virgl_video_encode_poll(prepare);
    assert(activations == 1 && callbacks == 2 && g_encode_jobs.completed_seq == 2);
    virgl_video_encode_poll(prepare);
    assert(activations == 1 && !g_encode_jobs.count && !g_encode_jobs.lock);
}
''')
    # A slot can keep its processor across frames, but each frame must bind its own capture texture.
    setup = direct[direct.index('    HRESULT hr = S_OK;', direct.index('static HRESULT gamer_blt(')):
                   direct.index('    ID3D11VideoProcessor *processor = slot->processor;')]
    resize = direct[direct.index('        if (slot && (slot->width'):direct.index('            gamer_slot_release(slot);', direct.index('static struct gamer_video_slot *gamer_reserve_slot('))]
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


def compile_and_run(root: Path, program: str) -> None:
    """Compile and execute program with headers from root."""
    with tempfile.TemporaryDirectory() as temp:
        binary = Path(temp) / 'video.exe'
        subprocess.run([*shlex.split(os.getenv('CC', 'cc')), '-std=c11', '-Wall', '-Werror',
                        '-I', root, '-x', 'c', '-', '-o', binary], input=program, text=True, check=True)
        subprocess.run([binary], check=True)


# IMPLEMENTED: check_frames
def check_frames(events: Path) -> None:
    """Check the complete sequence of observed capture and encode operations in events."""
    active = {}
    sources = {}
    outputs = {}
    releases = {}
    seen = set()
    submitted = 0
    with events.open(encoding='utf-8') as stream:
        for number, line in enumerate(stream, 1):
            event = json.loads(line)
            frame = event['frame']
            operation = event['op']
            error = ValueError(f'Invalid {operation} for frame {frame} at line {number}')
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
                continue
            if frame not in active:
                raise error
            capture = active[frame]
            key = (capture['adapter'], capture['source'])
            # Reject raw CPU transfers, staging, intermediate copies, redundant draws and a different texture at hardware submission.
            if operation == 'convert':
                if (capture['op'] != 'capture' or event['adapter'] != key[0] or event['source'] != key[1]
                        or event['release'] != capture['release'] or not event['texture']
                        or event['texture'] in outputs or event['format'] != 'NV12'):
                    raise error
                outputs[event['texture']] = frame
                capture['texture'] = event['texture']
            elif operation == 'source_done':
                if capture['op'] != 'convert' or sources.get(key) != frame:
                    raise error
                del sources[key]
            # Require one conversion for each submitted frame and reject premature reuse of the source or encoder texture.
            elif operation == 'accepted':
                if (capture['op'] != 'source_done' or event['texture'] != capture['texture']
                        or event['adapter'] != key[0] or event['hardware'] is not True):
                    raise error
                submitted += 1
            elif operation == 'retired':
                if capture['op'] != 'accepted' or event['texture'] != capture['texture']:
                    raise error
                del outputs[capture['texture']]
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
            capture['op'] = operation

    # Reject missing or duplicate outcomes, unexplained drops and outstanding references after stream teardown.
    if active or outputs or sources or submitted < 2:
        raise ValueError('Incomplete direct video trace or fewer than two submissions')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('renderer', type=Path)
    parser.add_argument('mesa', type=Path)
    parser.add_argument('--events', type=Path)
    args = parser.parse_args()
    check_protocol(args.renderer, args.mesa)
    if args.events:
        check_frames(args.events)
