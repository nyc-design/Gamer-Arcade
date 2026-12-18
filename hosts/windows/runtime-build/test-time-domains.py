#!/usr/bin/env python3
"""Exercise the renderer's physical-device lookup with an instance that exposes both aliases."""
import argparse
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument('source', type=Path)
args = parser.parse_args()
source = (args.source / 'src/venus/vkr_physical_device.c').read_text(encoding='utf-8')

harness = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <vulkan/vulkan.h>

struct vkr_instance {
   struct { struct { VkInstance instance; } handle; } base;
   PFN_vkGetInstanceProcAddr get_proc_addr;
};
struct vkr_physical_device {
   VkExtensionProperties *extensions;
   uint32_t extension_count;
   struct { PFN_vkGetPhysicalDeviceCalibrateableTimeDomainsKHR GetPhysicalDeviceCalibrateableTimeDomainsKHR; } proc_table;
};
static VKAPI_ATTR void VKAPI_CALL khr(void) {}
static VKAPI_ATTR void VKAPI_CALL ext(void) {}
static VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL lookup(VkInstance instance, const char *name)
{
   if (!instance) return NULL;
   if (!strcmp(name, "vkGetPhysicalDeviceCalibrateableTimeDomainsKHR")) return khr;
   assert(!strcmp(name, "vkGetPhysicalDeviceCalibrateableTimeDomainsEXT"));
   return ext;
}
'''
for function in ('vkr_physical_device_has_extension', 'vkr_physical_device_init_time_domains'):
    signature = source.index('\n' + function + '(')
    harness += source[source.rindex('static ', 0, signature):source.index('\n}', signature) + 2] + '\n'

harness += r'''
int main(void)
{
   VkExtensionProperties extensions[] = {{"VK_EXT_calibrated_timestamps", 2}, {"VK_KHR_calibrated_timestamps", 1}};
   struct vkr_instance instance = {.get_proc_addr = lookup};
   instance.base.handle.instance = (VkInstance)&instance;
   struct vkr_physical_device device = {.extensions = extensions, .extension_count = 2};
   #define COMMAND ((PFN_vkVoidFunction)device.proc_table.GetPhysicalDeviceCalibrateableTimeDomainsKHR)
   vkr_physical_device_init_time_domains(&device, &instance);
   assert(COMMAND == khr);
   device.extension_count = 1;
   vkr_physical_device_init_time_domains(&device, &instance);
   assert(COMMAND == ext);
   device.extensions = &extensions[1];
   vkr_physical_device_init_time_domains(&device, &instance);
   assert(COMMAND == khr);
   device.extension_count = 0;
   vkr_physical_device_init_time_domains(&device, &instance);
   assert(!COMMAND);
   instance.base.handle.instance = VK_NULL_HANDLE;
   device.extension_count = 1;
   vkr_physical_device_init_time_domains(&device, &instance);
   assert(!COMMAND);
   puts("PASS: calibrated time domains with both aliases, EXT only, KHR only, neither and missing lookup");
}
'''
with tempfile.TemporaryDirectory(prefix='venus-time-domains-') as directory:
    src = Path(directory) / 'test.c'
    exe = Path(directory) / ('test.exe' if os.name == 'nt' else 'test')
    src.write_text(harness, encoding='utf-8')
    subprocess.run([*shlex.split(os.environ.get('CC', 'cc')), '-std=c11', '-Wall', '-Wextra',
                    '-Werror', *shlex.split(os.environ.get('CFLAGS', '')), str(src), '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
