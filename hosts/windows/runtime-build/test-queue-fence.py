#!/usr/bin/env python3
"""Check the renderer's internal queue fence create info for native and translated exports."""
import argparse
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument('source', type=Path)
args = parser.parse_args()
source = (args.source / 'src/venus/vkr_queue.c').read_text(encoding='utf-8')
allocator = source.index('\nvkr_device_alloc_queue_sync(')
start = source.index('      const VkExportFenceCreateInfo ', allocator)
end = source.index('      VkResult result =', start)

harness = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#include <vulkan/vulkan.h>

struct physical_device {
   bool KHR_external_fence_fd;
   bool host_external_fence_win32;
};
struct device { struct physical_device *physical_device; };

static void check_release(void);
int main(void)
{
   struct {
      struct physical_device physical;
      bool expect_export;
   } cases[] = {
      {{true, true}, false},  /* Windows synthesizes the guest FD extension. */
      {{false, true}, false},
      {{false, false}, false},
      {{true, false}, true},
   };
   for (unsigned index = 0; index < sizeof(cases) / sizeof(cases[0]); index++) {
      struct device device = {&cases[index].physical};
      struct device *dev = &device;
'''
harness += source[start:end]
harness += r'''
      assert(create_info.sType == VK_STRUCTURE_TYPE_FENCE_CREATE_INFO);
      if (cases[index].expect_export) {
         const VkExportFenceCreateInfo *export_request = create_info.pNext;
         assert(export_request && export_request->sType == VK_STRUCTURE_TYPE_EXPORT_FENCE_CREATE_INFO);
         assert(export_request->handleTypes == VK_EXTERNAL_FENCE_HANDLE_TYPE_SYNC_FD_BIT);
      } else {
         assert(!create_info.pNext);
      }
   }
   check_release();
   puts("PASS: queue fences preserve native export and video release ownership");
}
'''
video = (args.source / 'src/venus/vkr_video_submit.h').read_text(encoding='utf-8')
release = video[video.index('      struct vkr_queue_sync *candidate'):video.index('\n   }\n\ndone:')]
request = source[source.index('   VkResult result = VK_SUCCESS;', source.index('\nvkr_queue_sync_submit(')):]
request = request[:request.index('   mtx_unlock(&queue->vk_mutex);')]
for function, operation in [('vkr_queue_submit_empty', 'QueueSubmit('),
                            ('vkr_dispatch_vkQueueBindSparse', 'QueueBindSparse(')]:
    body = source[source.index('\n' + function + '('):]
    assert body.index('mtx_lock(&queue->vk_mutex)') < body.index('queue->release_current = false;') < body.index('vk->' + operation)
assert video.index('mtx_lock(&queue->vk_mutex)') < video.index('queue->release_current = false;') < video.index('vk->QueueSubmit(')

harness += r'''
#ifndef _WIN32
#define _WIN32 1
#endif
#define ENABLE_VIDEO 1
#define mtx_lock(lock) ((void)0)
#define QueryPerformanceCounter(value) ((value)->QuadPart = 10)
typedef struct { int64_t QuadPart; } LARGE_INTEGER;
struct vkr_queue_sync { VkFence fence; int64_t producer_qpc, requested_qpc; };
struct vkr_device { struct { struct { VkDevice device; } handle; } base; };
struct queue {
   struct vkr_device *device;
   struct vkr_queue_sync *release_sync;
   bool release_current, fence_video;
   struct { struct { VkQueue queue; } handle; } base;
};
static struct vkr_queue_sync reserve, guest;
static VkResult status, submit_result;
static bool available;
static unsigned empty_submits, freed;
static VkFence submitted;
#define vkr_device_alloc_queue_sync(device, flags, index, id) (available ? &reserve : NULL)
#define vkr_device_free_queue_sync(device, item) ((void)(device), assert((item) == &reserve), freed++)
#define GetFenceStatus(device, fence) status
#define QueueSubmit(handle, count, info, fence) submit((count), (fence))
static VkResult submit(unsigned count, VkFence fence) {
   empty_submits += !count;
   submitted = fence;
   return submit_result;
}
static void issue(struct queue *queue, VkFence fence) {
   struct { int count; struct { bool release; } items[1]; } batch = {1, {{true}}}, *transfers = &batch;
   struct { unsigned last_video_slot; } image = {1}, *images[] = {&image};
   struct { VkResult status; VkResult (*submit)(unsigned, VkFence); } table = {status, submit}, *vk = &table;
   VkResult result;
   queue->release_current = false;
''' + release + r'''
}
static void request(struct queue *queue) {
   struct vkr_device *dev = queue->device;
   struct vkr_queue_sync *sync = &guest;
   struct { VkResult (*submit)(unsigned, VkFence); } table = {submit}, *vk = &table;
''' + request + r'''
   assert(result == VK_SUCCESS);
}
static void check_release(void) {
   struct vkr_device device = {0};
   struct queue queue = {.device = &device};
   reserve.fence = (VkFence)(uintptr_t)11;
   guest.fence = (VkFence)(uintptr_t)22;
   available = true;
   issue(&queue, VK_NULL_HANDLE);
   assert(!submitted && !queue.release_current);
   queue.fence_video = true;
   issue(&queue, guest.fence);
   assert(submitted == guest.fence && !queue.release_current);
   available = false;
   issue(&queue, VK_NULL_HANDLE);
   assert(!submitted && !queue.release_current);
   available = true;
   issue(&queue, VK_NULL_HANDLE);
   assert(submitted == reserve.fence && queue.release_current);
   reserve.producer_qpc = 7;
   request(&queue);
   assert(guest.fence == submitted && reserve.fence == (VkFence)(uintptr_t)22 && freed == 1);
   assert(!queue.release_sync && !queue.release_current && !empty_submits && guest.requested_qpc == 10);
   status = VK_NOT_READY;
   issue(&queue, VK_NULL_HANDLE);
   issue(&queue, VK_NULL_HANDLE);
   assert(!submitted && !queue.release_current && freed == 1);
   request(&queue);
   assert(empty_submits == 1 && queue.release_sync == &reserve);
   status = VK_SUCCESS;
   submit_result = VK_ERROR_DEVICE_LOST;
   issue(&queue, VK_NULL_HANDLE);
   assert(freed == 2 && !queue.release_current);
   submit_result = VK_SUCCESS;
   request(&queue);
   assert(empty_submits == 2);
}
'''
with tempfile.TemporaryDirectory(prefix='venus-queue-fence-') as directory:
    src = Path(directory) / 'test.c'
    exe = Path(directory) / ('test.exe' if os.name == 'nt' else 'test')
    src.write_text(harness, encoding='utf-8')
    subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=c11', '-Wall', '-Wextra',
                    '-Werror', *shlex.split(os.environ.get('CFLAGS', '')), str(src), '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
