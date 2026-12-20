#!/usr/bin/env python3
"""Exercise Windows completion notifications without a GPU or a running VM."""
import argparse
from pathlib import Path
import re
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
proxy = (source / 'proxy/proxy_context.c').read_text()
server = (source / 'proxy/proxy_server.c').read_text()

# The Windows server runs in the renderer process. Only vrend owns the shared descriptor.
assert not re.search(r'close\w*\([^)]*fence_eventfd', server)
assert server.index('atomic_store(&w->timeline_seqnos') < server.index('write_eventfd(w->fence_eventfd')
cleanup = renderer.split('void virgl_renderer_cleanup(', 1)[1]
assert cleanup.index('proxy_renderer_fini();') < cleanup.index('vrend_renderer_fini();')
cleanup = vrend.split('vrend_renderer_fini(void)', 1)[1]
assert cleanup.index('vrend_video_fini();') < cleanup.index('close(vrend_state.eventfd);')
reset = gl.split('static void virtio_gpu_gl_reset(', 1)[1].split('\n}', 1)[0]
assert reset.index('virtio_gpu_virgl_unwatch_fences(gl);') < reset.index('virtio_gpu_virgl_reset_scanout(g);')
unrealize = gl.split('static void virtio_gpu_gl_device_unrealize(', 1)[1]
assert unrealize.index('virtio_gpu_virgl_unwatch_fences(gl);') < unrealize.index('timer_free(gl->fence_poll);') < unrealize.index('virgl_renderer_cleanup(NULL);')
assert virgl.index('gl->fence_poll = timer_new_ms(') < virgl.index('virtio_gpu_virgl_watch_fences(gl, flags);')

fixture = r'''
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#define _WIN32 1
#define warn_report(...) ((void)0)
#define info_report(...) ((void)0)
#define virgl_warn(...) ((void)0)
#define FAILED(result) ((result) < 0)
#define INVALID_HANDLE_VALUE ((void *)-1)
#define getenv(key) (assert(!strcmp(key, "GAMER_DISABLE_GPU_WAKE")), disabled)
enum { VREND_USE_VIDEO = 1, VREND_USE_THREAD_SYNC = 2, VREND_USE_ASYNC_FENCE_CB = 4,
       VIRGL_RENDERER_THREAD_SYNC = 8, VIRGL_RENDERER_ASYNC_FENCE_CB = 16,
       QEMU_CLOCK_VIRTUAL = 1, RS_INITED = 2 };
typedef void *HANDLE;
typedef struct { HANDLE fence_event; int renderer_state; int *fence_poll; } VirtIOGPUGL;
static struct { int flags; } state;
static struct { int eventfd; } vrend_state;
static int disabled, event_fd, registration_error, registrations, resets, removals, armed;
static int signaled, reset_error, deadline, conversion_fence;
static HANDLE event_handle = &signaled;
static int create_eventfd(int initial) { assert(!initial); return event_fd; }
static int virgl_renderer_get_poll_fd(void) { return vrend_state.eventfd; }
static HANDLE _get_osfhandle(int fd) { assert(fd == 7); return event_handle; }
static void (*wake)(void *);
static void *device;
static int qemu_add_wait_object(HANDLE handle, void (*callback)(void *), void *opaque) {
    assert(handle == &signaled && !wake);
    registrations++;
    if (registration_error) return -1;
    wake = callback;
    device = opaque;
    return 0;
}
static void qemu_del_wait_object(HANDLE handle, void (*callback)(void *), void *opaque) {
    assert(handle == &signaled && callback == wake && opaque == device);
    removals++;
    wake = NULL;
}
static int ResetEvent(HANDLE handle) {
    assert(handle == &signaled);
    resets++;
    if (reset_error) return 0;
    signaled = 0;
    return 1;
}
static int qemu_clock_get_ms(int clock) { assert(clock == QEMU_CLOCK_VIRTUAL); return 20; }
static void timer_mod(int *timer, int when) { assert(!signaled); *timer = when; }
static int ID3D11Fence_SetEventOnCompletion(int fence, int frame, HANDLE event) {
    assert(fence == conversion_fence && frame == 9 && event == &signaled);
    return ++armed == 1 ? 0 : -1;
}
void virtio_gpu_virgl_unwatch_fences(VirtIOGPUGL *gl);
'''
fixture += virgl[virgl.index('static void virtio_gpu_virgl_fence_wake('):virgl.index('\n#endif', virgl.index('void virtio_gpu_virgl_unwatch_fences('))]
fixture += renderer[renderer.index('int virgl_win32_completion_fd(void)'):renderer.index('\n#endif', renderer.index('int virgl_win32_completion_fd(void)'))]
fixture += '\nstatic int initialize(int flags) {\n    vrend_state.eventfd = -1;\n'
fixture += vrend[vrend.index('   if ((flags & VREND_USE_VIDEO)'):vrend.index('\n#endif', vrend.index('GAMER_DISABLE_GPU_WAKE'))]
fixture += r'''
    return vrend_state.eventfd;
}
static int worker_event(int owned) {
    struct { struct { int fd; } shmem; struct { int fence_eventfd; } sync_thread; } context = {{3}, {owned}}, *ctx = &context;
'''
fixture += proxy[proxy.index('   int req_fds[2]'):proxy.index('   if (!proxy_socket_send_request_with_fds', proxy.index('   int req_fds[2]'))]
fixture += r'''
    assert(ctx->sync_thread.fence_eventfd == owned);
    return req_fd_count == 2 ? req_fds[1] : -1;
}
static void convert(void) {
    struct { int frame; } pending = {9}, *slot = &pending;
'''
fixture += direct[direct.index('        int fd = virgl_win32_completion_fd();'):direct.index('        ID3D11DeviceContext_Flush', direct.index('        int fd = virgl_win32_completion_fd();'))]
fixture += r'''
}
int main(void) {
    deadline = 21;
    VirtIOGPUGL gl = {NULL, RS_INITED, &deadline};
    event_fd = 7;
    assert(initialize(0) == -1);
    assert(initialize(VREND_USE_VIDEO | VREND_USE_THREAD_SYNC) == -1);
    assert(initialize(VREND_USE_VIDEO | VREND_USE_ASYNC_FENCE_CB) == -1);
    disabled = 1;
    assert(initialize(VREND_USE_VIDEO) == -1);
    disabled = 0;
    event_fd = -1;
    assert(initialize(VREND_USE_VIDEO) == -1 && worker_event(-1) == -1);
    virtio_gpu_virgl_watch_fences(&gl, 0);
    convert();
    event_fd = 7;
    assert(initialize(VREND_USE_VIDEO) == 7);
    for (int flags = 8; flags <= 16; flags *= 2) {
        state.flags = flags;
        virtio_gpu_virgl_watch_fences(&gl, flags);
        assert(worker_event(-1) == -1 && worker_event(12) == 12);
        convert();
    }
    state.flags = 0;
    assert(worker_event(-1) == 7 && worker_event(12) == 12);
    event_handle = INVALID_HANDLE_VALUE;
    virtio_gpu_virgl_watch_fences(&gl, 0);
    convert();
    assert(!registrations && !armed);
    event_handle = &signaled;
    registration_error = 1;
    virtio_gpu_virgl_watch_fences(&gl, 0);
    virtio_gpu_virgl_unwatch_fences(&gl);
    assert(!gl.fence_event && !removals && deadline == 21);
    registration_error = 0;
    virtio_gpu_virgl_watch_fences(&gl, 0);
    virtio_gpu_virgl_watch_fences(&gl, 0);
    assert(registrations == 2 && wake && device == &gl);
    convert();
    convert();
    assert(armed == 2 && !resets && deadline == 21);
    signaled = 1;
    wake(device);
    assert(resets == 1 && !signaled && deadline == 20);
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
