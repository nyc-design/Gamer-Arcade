#!/usr/bin/env python3
"""Check the WHPX GPU queue registration and removal against a mock partition."""
import argparse
from pathlib import Path
import subprocess
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument('qemu', type=Path)
args = parser.parse_args()
source = (args.qemu / 'accel/whpx/whpx-common.c').read_text()
callbacks = source[source.index('static WHV_NOTIFICATION_PORT_HANDLE gpu_port;'):
                   source.index('static MemoryListener whpx_memory_listener =')]
setup = source.split('void whpx_memory_init(void)', 1)[1].split('\n}', 1)[0]
fixture = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
typedef uint64_t hwaddr;
typedef int HRESULT, EventNotifier;
typedef void *WHV_NOTIFICATION_PORT_HANDLE;
typedef struct {
    int NotificationPortType;
    struct { hwaddr GuestAddress; int Length, MatchOnLength, MatchOnValue; } Doorbell;
} WHV_NOTIFICATION_PORT_PARAMETERS;
enum { WHvNotificationPortTypeDoorbell = 4 };
typedef struct {
    hwaddr offset_within_address_space, offset_within_region, size;
    const char *mr;
} MemoryRegionSection;
typedef struct MemoryListener MemoryListener;
typedef void (*Callback)(MemoryListener *, MemoryRegionSection *, bool, uint64_t, EventNotifier *);
static struct MemoryListener { Callback eventfd_add, eventfd_del; } whpx_memory_listener;
static struct { int root; } address_space_memory;
static struct { int partition; } whpx_global;
static MemoryRegionSection test_mapping = { .mr = "virtio-pci-notify-virtio-gpu", .size = 2 };
static int registrations, removals, references, warnings;
static bool fail_create, fail_delete;
static const char *test_trial;
static EventNotifier control, other;
#define getenv(name) (assert(!strcmp(name, "GAMER_GPU_DOORBELL")), test_trial)
#define int128_nz(size) ((size) != 0)
#define int128_eq(left, right) ((left) == (right))
#define int128_make64(value) (value)
#define memory_region_find(root, address, size) (assert((address) == 4096), references++, test_mapping)
#define memory_region_name(region) (region)
#define memory_region_unref(region) (references--)
#define memory_listener_register(listener, space) assert((space) == &address_space_memory)
#define event_notifier_get_handle(notifier) (notifier)
#define FAILED(result) ((result) < 0)
#define warn_report(...) (warnings++)
#define info_report(...) ((void)0)
#define error_setg(...) exit(52)
static HRESULT create_port(int partition, WHV_NOTIFICATION_PORT_PARAMETERS *params,
                           EventNotifier *event, void **port) {
    assert(partition == 0 && event == &control);
    assert(params->NotificationPortType == 4 && params->Doorbell.GuestAddress == 4096);
    assert(params->Doorbell.Length == 2 && params->Doorbell.MatchOnLength == 1);
    assert(!params->Doorbell.MatchOnValue);
    registrations++;
    *port = &registrations;
    return fail_create ? -1 : 0;
}
static HRESULT delete_port(int partition, void *port) {
    assert(partition == 0 && port == &registrations);
    removals++;
    return fail_delete ? -1 : 0;
}
static struct {
    HRESULT (*WHvCreateNotificationPort)(int, WHV_NOTIFICATION_PORT_PARAMETERS *, EventNotifier *, void **);
    HRESULT (*WHvDeleteNotificationPort)(int, void *);
} whp_dispatch;
''' + callbacks + 'static void setup(void)' + setup + r'''
}
int main(int argc, char **argv) {
    MemoryListener *listener = &whpx_memory_listener;
    MemoryRegionSection section = { .offset_within_address_space = 4096 };
    setup();
    assert(!listener->eventfd_add && !listener->eventfd_del && !warnings);
    test_trial = "1";
    whp_dispatch.WHvCreateNotificationPort = create_port;
    setup();
    assert(!listener->eventfd_add && !listener->eventfd_del && warnings == 1);
    whp_dispatch.WHvDeleteNotificationPort = delete_port;
    setup();
    assert(listener->eventfd_add && listener->eventfd_del);
    listener->eventfd_add(listener, &section, true, 1, &other);
    test_mapping.offset_within_region = 4;
    listener->eventfd_add(listener, &section, false, 0, &other);
    test_mapping.offset_within_region = 0;
    test_mapping.mr = "virtio-pci-notify-virtio-net";
    listener->eventfd_add(listener, &section, false, 0, &other);
    assert(!references && !registrations);
    test_mapping.mr = "virtio-pci-notify-virtio-gpu";
    fail_create = true;
    listener->eventfd_add(listener, &section, false, 0, &control);
    assert(warnings == 2 && !gpu_port && !gpu_notifier);
    fail_create = false;
    fail_delete = argc > 1;
    for (int round = 1; round <= 2; round++) {
        listener->eventfd_add(listener, &section, false, 0, &control);
        listener->eventfd_add(listener, &section, false, 0, &other);
        listener->eventfd_del(listener, &section, false, 0, &other);
        section.offset_within_address_space++;
        listener->eventfd_del(listener, &section, false, 0, &control);
        section.offset_within_address_space--;
        assert(gpu_port && registrations == round + 1 && removals == round - 1);
        listener->eventfd_del(listener, &section, false, 0, &control);
        listener->eventfd_del(listener, &section, false, 0, &control);
        assert(!gpu_port && !gpu_notifier && !references && removals == round);
    }
    return 0;
}
'''
with tempfile.TemporaryDirectory() as temp:
    program = Path(temp) / 'gpu-doorbell.c'
    executable = Path(temp) / 'gpu-doorbell.exe'
    program.write_text(fixture)
    subprocess.run(['gcc', '-std=c11', '-Wall', '-Wextra', '-Wno-unused-parameter',
                    '-Werror', str(program), '-o', str(executable)], check=True)
    subprocess.run([str(executable)], check=True)
    assert subprocess.run([str(executable), 'fail-delete']).returncode == 52
print('ok - WHPX notifications match the GPU control queue and detach before reuse')
