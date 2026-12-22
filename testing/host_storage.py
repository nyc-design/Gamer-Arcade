"""Measure host storage around local tests, including failed runs."""

import atexit
from contextlib import contextmanager, ExitStack
import ctypes
import json
import os
from pathlib import Path
import shutil
import sys
import time


MIN_FREE = 32 * 2**30


def allocated(disk):
    """Return physical bytes allocated to disk, or zero if the disk does not exist."""
    try:
        info = disk.stat()
    except FileNotFoundError:
        return 0
    if os.name != 'nt':
        return info.st_blocks * 512
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    high = ctypes.c_uint32()
    ctypes.set_last_error(0)
    low = kernel.GetCompressedFileSizeW(str(disk), ctypes.byref(high))
    if low == -1 and ctypes.get_last_error():
        raise ctypes.WinError(ctypes.get_last_error())
    return high.value << 32 | (low & 0xffffffff)


def snapshot(volume, disk):
    # A failed preflight can leave the entire test directory missing.
    while not volume.exists() and volume != volume.parent:
        volume = volume.parent
    return {'free_bytes': shutil.disk_usage(volume).free,
            'allocated_bytes': allocated(disk) if disk is not None else None}


# IMPLEMENTED: measure
@contextmanager
def measure(volume, label, disk=None, *, cleanup=False):
    """Report free space on volume and allocation of disk, if supplied, for the named label. Set cleanup to require a measured gain."""
    # Record the starting values before the test can create a disk or fail.
    before = snapshot(volume, disk)
    record = {'storage': label, 'started_ns': time.time_ns(), 'before': before}
    print(json.dumps(record), file=sys.stderr, flush=True)
    completed = False
    try:
        yield
        completed = True
    finally:
        # Measure after cleanup even if the test raised an exception, without replacing the original failure.
        try:
            after = snapshot(volume, disk)
            gain = after['free_bytes'] - before['free_bytes']
            record.update(after=after, free_delta_bytes=gain)
            if disk is not None:
                record['allocation_delta_bytes'] = after['allocated_bytes'] - before['allocated_bytes']
            if sys.platform == 'darwin' and after['free_bytes'] <= 100_000_000_000:
                record['warning'] = 'Mac free space is at or below 100 GB. Check retained test and build data.'
            print(json.dumps(record), file=sys.stderr, flush=True)
        except OSError:
            print('Host storage measurement failed.', file=sys.stderr)
            if completed:
                raise
        else:
            # A smaller file or a successful Docker command does not prove the host regained space.
            if completed and cleanup and gain <= 0:
                raise RuntimeError('No increase in host free space was measured. Do not count this as reclamation.')


def watch(volume, label, disk=None):
    """Measure a script until interpreter exit, after its later shutdown callbacks run."""
    stack = ExitStack()
    stack.enter_context(measure(volume, label, disk))
    atexit.register(stack.close)


if __name__ == '__main__':
    import argparse
    import subprocess

    parser = argparse.ArgumentParser(description='Measure a private test against its actual state directory.')
    parser.add_argument('state', type=Path)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    options = parser.parse_args()
    if not options.command:
        parser.error('Supply a test command after the state directory.')
    with measure(options.state, 'private test', options.state / 'data.img'):
        sys.exit(subprocess.call(options.command))
