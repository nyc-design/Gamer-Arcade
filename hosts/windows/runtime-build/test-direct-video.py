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
