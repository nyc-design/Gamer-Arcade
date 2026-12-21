#!/usr/bin/env python3
"""Exercise Windows completion notifications without a GPU or a running VM."""
import argparse
from pathlib import Path
import subprocess
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument('qemu', type=Path)
parser.add_argument('renderer', type=Path)
args = parser.parse_args()
display = args.qemu / 'hw/display'
virgl = (display / 'virtio-gpu-virgl.c').read_text()
gl = (display / 'virtio-gpu-gl.c').read_text()
source = args.renderer / 'src'
vrend = (source / 'vrend/vrend_renderer.c').read_text()
direct = (source / 'vrend/virgl_video_win32_direct.h').read_text()
renderer = (source / 'virglrenderer.c').read_text()
server = (source / 'proxy/proxy_server.c').read_text()

# The server and video workers borrow the event until their shutdown completes.
cleanup = renderer.split('void virgl_renderer_cleanup(', 1)[1]
assert cleanup.index('proxy_renderer_fini();') < cleanup.index('vrend_renderer_fini();')
cleanup = vrend.split('vrend_renderer_fini(void)', 1)[1]
assert cleanup.index('vrend_video_fini();') < cleanup.index('CloseHandle(vrend_state.poll_event);')
reset = gl.split('static void virtio_gpu_gl_reset(', 1)[1].split('\n}', 1)[0]
assert reset.index('virtio_gpu_virgl_unwatch_fences(gl);') < reset.index('virtio_gpu_virgl_reset_scanout(g);')
unrealize = gl.split('static void virtio_gpu_gl_device_unrealize(', 1)[1]
assert unrealize.index('virtio_gpu_virgl_unwatch_fences(gl);') < unrealize.index('timer_free(gl->fence_poll);') < unrealize.index('virgl_renderer_cleanup(NULL);')
assert virgl.index('gl->fence_poll = timer_new_ms(') < virgl.index('virtio_gpu_virgl_watch_fences(gl, flags);')

fixture = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#ifdef _WIN32
#include <windows.h>
#else
#define _WIN32 1
#define TRUE 1
#define FALSE 0
#define FAILED(result) ((result) < 0)
typedef void *HANDLE;
static int signaled;
static HANDLE CreateEventA(void *security, int manual, int initial, void *name) {
    assert(!security && manual && !initial && !name);
    signaled = 0;
    return &signaled;
}
static int SetEvent(HANDLE event) { assert(event == &signaled); return signaled = 1; }
static int ResetEvent(HANDLE event) { assert(event == &signaled); signaled = 0; return 1; }
static void CloseHandle(HANDLE event) { assert(event == &signaled); }
#endif
#define warn_report(...) ((void)0)
#define info_report(...) ((void)0)
#define virgl_warn(...) ((void)0)
#define getenv(key) (assert(!strcmp(key, "GAMER_DISABLE_GPU_WAKE")), disabled)
enum { VREND_USE_VIDEO = 1, VREND_USE_THREAD_SYNC = 2, VREND_USE_ASYNC_FENCE_CB = 4,
       VIRGL_RENDERER_THREAD_SYNC = 8, VIRGL_RENDERER_ASYNC_FENCE_CB = 16,
       QEMU_CLOCK_VIRTUAL = 1, RS_INITED = 2 };
typedef struct { HANDLE fence_event; int renderer_state; int *fence_poll; } VirtIOGPUGL;
static struct { HANDLE poll_event; int eventfd; } vrend_state = {NULL, -1};
static int disabled, registration_error, registrations, removals, armed, written;
static int reset_error, deadline, conversion_fence, creation_error;
static int write_eventfd(int fd, int value) { assert(fd == 7); written += value; return 0; }
static void (*wake)(void *);
static void *device;
static int qemu_add_wait_object(HANDLE handle, void (*callback)(void *), void *opaque) {
    assert(handle == vrend_state.poll_event && !wake);
    registrations++;
    if (registration_error) return -1;
    wake = callback;
    device = opaque;
    return 0;
}
static void qemu_del_wait_object(HANDLE handle, void (*callback)(void *), void *opaque) {
    assert(handle == vrend_state.poll_event && callback == wake && opaque == device);
    removals++;
    wake = NULL;
}
static int ready(void) {
#ifdef WAIT_TIMEOUT
    DWORD status = WaitForSingleObject(vrend_state.poll_event, 0);
    assert(status == WAIT_OBJECT_0 || status == WAIT_TIMEOUT);
    return status == WAIT_OBJECT_0;
#else
    return signaled;
#endif
}
static int qemu_clock_get_ms(int clock) { assert(clock == QEMU_CLOCK_VIRTUAL); return 20; }
static void timer_mod(int *timer, int when) { assert(!ready()); *timer = when; }
static int ID3D11Fence_SetEventOnCompletion(int fence, int frame, HANDLE event) {
    assert(fence == conversion_fence && frame == 9 && event == vrend_state.poll_event);
    return ++armed == 1 ? 0 : -1;
}
void virtio_gpu_virgl_unwatch_fences(VirtIOGPUGL *gl);
'''
fixture += vrend[vrend.index('void *virgl_renderer_get_poll_event(void)'):vrend.index('\n#endif', vrend.index('void *virgl_renderer_get_poll_event(void)'))]
fixture += '\n' + vrend[vrend.index('void vrend_renderer_video_wake(void)'):vrend.index('void vrend_renderer_poll(void)')]
fixture += '\n#define ResetEvent(handle) (!reset_error && ResetEvent(handle))\n'
fixture += virgl[virgl.index('static void virtio_gpu_virgl_fence_wake('):virgl.index('\n#endif', virgl.index('void virtio_gpu_virgl_unwatch_fences('))]
fixture += r'''
#define CreateEventA(...) (creation_error ? NULL : CreateEventA(__VA_ARGS__))
static HANDLE initialize(int flags) {
'''
fixture += vrend[vrend.index('   if ((flags & VREND_USE_VIDEO)'):vrend.index('\n#endif', vrend.index('GAMER_DISABLE_GPU_WAKE'))]
fixture += '\n    return virgl_renderer_get_poll_event();\n}\nstatic void finish(void) {\n'
fixture += cleanup[cleanup.index('   if (vrend_state.poll_event)'):cleanup.index('\n#endif', cleanup.index('CloseHandle(vrend_state.poll_event)'))]
fixture += r'''
}
static void retire_vulkan(int owned) {
    struct { int fence_eventfd; } worker = {owned}, *w = &worker;
'''
retire = server.split('atomic_store(&w->timeline_seqnos[ring_idx], seqno);', 1)[1]
fixture += retire[:retire.index('\n   }')]
fixture += r'''
}
static int flushes;
#define ID3D11DeviceContext_Flush(context) (++flushes)
static void convert(int prepared) {
    struct { int frame; } pending = {9}, *slot = &pending;
'''
arm = direct.index('        HANDLE event = virgl_renderer_get_poll_event();')
fixture += direct[arm:direct.index('        conversion_sequence = slot->frame;', arm)]
fixture += r'''
}
int main(void) {
    deadline = 21;
    VirtIOGPUGL gl = {NULL, RS_INITED, &deadline};
    assert(!initialize(0));
    assert(!initialize(VREND_USE_VIDEO | VREND_USE_THREAD_SYNC));
    assert(!initialize(VREND_USE_VIDEO | VREND_USE_ASYNC_FENCE_CB));
    disabled = 1;
    assert(!initialize(VREND_USE_VIDEO));
    disabled = 0;
    creation_error = 1;
    assert(!initialize(VREND_USE_VIDEO));
    virtio_gpu_virgl_watch_fences(&gl, 0);
    retire_vulkan(-1);
    convert(0);
    assert(!registrations && !armed && !written && flushes == 1);
    creation_error = 0;
    assert(initialize(VREND_USE_VIDEO));
    assert(!ready());
    virtio_gpu_virgl_watch_fences(&gl, VIRGL_RENDERER_THREAD_SYNC);
    virtio_gpu_virgl_watch_fences(&gl, VIRGL_RENDERER_ASYNC_FENCE_CB);
    assert(!registrations);
    registration_error = 1;
    virtio_gpu_virgl_watch_fences(&gl, 0);
    virtio_gpu_virgl_unwatch_fences(&gl);
    assert(!gl.fence_event && !removals && deadline == 21);
    registration_error = 0;
    virtio_gpu_virgl_watch_fences(&gl, 0);
    virtio_gpu_virgl_watch_fences(&gl, 0);
    assert(registrations == 2 && wake && device == &gl);
    convert(0);
    convert(1);
    assert(armed == 2 && flushes == 2 && !ready() && deadline == 21);
    retire_vulkan(7);
    assert(!ready() && written == 1);
    retire_vulkan(-1);
    assert(ready() && ready());
    vrend_renderer_video_wake();
    wake(device);
    assert(!ready() && deadline == 20);
    vrend_renderer_video_wake();
    assert(ready());
    wake(device);
    virtio_gpu_virgl_unwatch_fences(&gl);
    virtio_gpu_virgl_unwatch_fences(&gl);
    assert(!wake && removals == 1);
    virtio_gpu_virgl_watch_fences(&gl, 0);
    gl.renderer_state = 0;
    deadline = 21;
    wake(device);
    assert(deadline == 21);
    gl.renderer_state = RS_INITED;
    reset_error = 1;
    wake(device);
    assert(!wake && removals == 2 && deadline == 21);
    finish();
    assert(!virgl_renderer_get_poll_event());
    return 0;
}
'''
with tempfile.TemporaryDirectory() as temp:
    program = Path(temp) / 'gpu-wake.c'
    executable = Path(temp) / 'gpu-wake.exe'
    program.write_text(fixture)
    subprocess.run(['gcc', '-std=c11', '-Wall', '-Wextra', '-Werror', str(program), '-o', str(executable)], check=True)
    subprocess.run([str(executable)], check=True)
print('ok - Windows completion wakes advance the poll without replacing fence checks or timer fallback')
