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
   puts("PASS: internal queue fences request SYNC_FD only on the native FD path");
}
'''
with tempfile.TemporaryDirectory(prefix='venus-queue-fence-') as directory:
    src = Path(directory) / 'test.c'
    exe = Path(directory) / ('test.exe' if os.name == 'nt' else 'test')
    src.write_text(harness, encoding='utf-8')
    subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=c11', '-Wall', '-Wextra',
                    '-Werror', *shlex.split(os.environ.get('CFLAGS', '')), str(src), '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
