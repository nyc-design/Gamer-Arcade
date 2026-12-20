#!/usr/bin/env python3
"""Run the Win32 shim registry against overlapping Vulkan device lifetimes."""
import argparse
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument('source', type=Path)
args = parser.parse_args()
venus = args.source / 'src/venus'
shim = (venus / 'vkr_win32_shim.c').read_text(encoding='utf-8')
header = (venus / 'vkr_device.h').read_text(encoding='utf-8')
device = (venus / 'vkr_device.c').read_text(encoding='utf-8')

# Replace the Vulkan dispatch assignments with one sentinel. Keep the real
# registration, lookup, removal and table restore code on both platforms.
entry = header.index('struct vkr_win32_device_entry {')
registry = shim.index('static SRWLOCK vkr_win32_devices_lock')
install = shim.index('void\nvkr_win32_device_install_shim(')
publish = shim.index('   AcquireSRWLockExclusive(', install)
remove = shim.index('void\nvkr_win32_device_remove_shim(')
queue_setup = device.index('args->ret = vkr_device_create_queues(')
cleanup = device[queue_setup:device.index('free(dev);', queue_setup)]
if cleanup.index('vkr_win32_device_remove_shim(dev);') > cleanup.index('vk->DestroyDevice('):
    raise SystemExit('Queue setup failure must unregister the device before driver destruction')

harness = r'''
#include <assert.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#ifdef _WIN32
#include <windows.h>
#else
#define SRWLOCK pthread_rwlock_t
#define SRWLOCK_INIT PTHREAD_RWLOCK_INITIALIZER
#define AcquireSRWLockShared pthread_rwlock_rdlock
#define AcquireSRWLockExclusive pthread_rwlock_wrlock
#define ReleaseSRWLockShared pthread_rwlock_unlock
#define ReleaseSRWLockExclusive pthread_rwlock_unlock
#endif
#include "util/list.h"

typedef uintptr_t VkDevice;
struct vn_device_proc_table { VkDevice original; };
'''
harness += header[entry:header.index('\n};', entry) + 3]
harness += r'''
struct vkr_device {
   struct { struct { VkDevice device; } handle; } base;
   struct vn_device_proc_table proc_table;
   struct vkr_win32_device_entry shim;
};
'''
harness += shim[registry:shim.index('/*', shim.index('return found;', registry))]
harness += shim[install:shim.index('   /* --- External', install)]
harness += '   vk->original = 0;\n'
harness += shim[publish:shim.index('\n}', remove) + 2]
harness += r'''

int main(void)
{
   struct vkr_device devices[32] = {0};
   struct vkr_win32_device_entry *entries[32];
   for (unsigned index = 0; index < 32; index++) {
      struct vkr_device *device = &devices[index];
      device->base.handle.device = device->proc_table.original = index + 1;
      vkr_win32_device_install_shim(device);
      entries[index] = vkr_win32_lookup_device(index + 1);
      assert(entries[index] && entries[index]->dev == device);
      assert(device->proc_table.original == 0);
   }
   /* Retiring a different device must not invalidate a borrowed entry. */
   for (unsigned index = 0; index < 32; index += 2) {
      vkr_win32_device_remove_shim(&devices[index]);
      assert(devices[index].proc_table.original == index + 1);
      assert(!vkr_win32_lookup_device(index + 1));
   }
   for (unsigned index = 1; index < 32; index += 2) {
      assert(vkr_win32_lookup_device(index + 1) == entries[index]);
      assert(entries[index]->saved_proc_table.original == index + 1);
      vkr_win32_device_remove_shim(&devices[index]);
      assert(devices[index].proc_table.original == index + 1);
   }
   devices[0].base.handle.device = 32;
   vkr_win32_device_install_shim(&devices[0]);
   assert(vkr_win32_lookup_device(32)->dev == &devices[0]);
   vkr_win32_device_remove_shim(&devices[0]);
   assert(!vkr_win32_lookup_device(32));
   puts("PASS: 32 simultaneous devices, stable entries, table restoration and handle reuse");
}
'''
with tempfile.TemporaryDirectory(prefix='venus-device-registry-') as directory:
    src = Path(directory) / 'test.c'
    exe = Path(directory) / ('test.exe' if os.name == 'nt' else 'test')
    src.write_text(harness, encoding='utf-8')
    subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=gnu11', '-Wall', '-Wextra',
                    '-Werror', '-pthread', '-I', str(args.source / 'src/mesa'), str(src), '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
