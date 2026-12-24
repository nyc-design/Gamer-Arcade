"""Measure host storage around local tests, including failed runs."""

import atexit
from contextlib import contextmanager, ExitStack
import ctypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import time


MIN_FREE = 32 * 2**30  # Offline recovery must remain available below the trial reserve.
TRIAL_RESERVE = 100_000_000_000 if sys.platform in ('darwin', 'win32') else MIN_FREE
BUILD = Path.home() / 'gamer-build'
LIMITS = {'total': 180_000_000_000, 'recordings': 40_000_000_000, 'builds': 28_000_000_000}
CACHE_LIMIT = 6_000_000_000
VIDEO = ('.hevc', '.mp4', '.mkv', '.webm', '.h264')
BUILD_FILES = ('.qcow2', '.exe', '.dll', '.dylib', '.so', '.vhdx', '.zip', '.tar.zst')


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


# IMPLEMENTED: inventory
def inventory():
    """Return allocated totals and disk paths across the host's shared trial trees."""
    # Count hard links once and skip link targets, including Windows subsystem reparse points.
    totals = dict.fromkeys(LIMITS, 0)
    seen = set()
    disks = set()
    pending = [BUILD, BUILD.with_name('gamer-shader-test')]
    while pending:
        folder = pending.pop()
        try:
            directory = folder.lstat()
        except FileNotFoundError:
            continue
        if linked(directory):
            raise RuntimeError(f'Expected a local artifact directory: {folder}')
        with os.scandir(folder) as entries:
            for entry in entries:
                info = entry.stat(follow_symlinks=False)
                if linked(info):
                    continue
                path = Path(entry.path)
                if stat.S_ISDIR(info.st_mode):
                    pending.append(path)
                    continue
                if not stat.S_ISREG(info.st_mode) or path == BUILD / '.trial-pending.json':
                    continue
                if entry.name.lower() == 'data.img':
                    disks.add(path)
                # Windows directory entries can omit link counts and file IDs.
                if os.name == 'nt':
                    info = path.lstat()
                if info.st_nlink > 1:
                    identity = (info.st_dev, info.st_ino)
                    if identity in seen:
                        continue
                    seen.add(identity)
                # Report recordings and build inputs separately so either can stop the next trial.
                size = allocated(path)
                totals['total'] += size
                name = entry.name.lower()
                if name.endswith(VIDEO):
                    totals['recordings'] += size
                elif (name.endswith(BUILD_FILES) or '.qcow2.part' in name or '.so.' in name
                      or path.parent == BUILD / 'trial-cache'):
                    totals['builds'] += size
    return totals, disks


def linked(info):
    return stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT


def check_budget(totals, volume):
    for category, limit in LIMITS.items():
        if totals[category] >= limit:
            raise RuntimeError(f'{category} allocation reached {limit} bytes. Review retained artifacts.')
    for location in (BUILD, volume):
        if snapshot(location, None)['free_bytes'] < TRIAL_RESERVE:
            raise RuntimeError(f'Need at least {TRIAL_RESERVE} free bytes on the trial volume.')


# IMPLEMENTED: trial
@contextmanager
def trial(volume, label, *, reusable=None):
    """Reserve the host for label on volume. Only reusable may remain as a new persistent disk."""
    # Reserve one slot across checkouts before scanning. An interrupted run must leave a visible recovery record.
    BUILD.mkdir(mode=0o700, exist_ok=True)
    if linked(BUILD.lstat()):
        raise RuntimeError('Expected a local gamer-build directory.')
    marker = BUILD / '.trial-pending.json'
    try:
        receipt = marker.open('x', encoding='utf8')
    except FileExistsError:
        raise RuntimeError(f'Active or unresolved trial. Inspect {marker} before starting another.') from None
    # Check the host and state volumes before admitting work and give the driver a fresh disposable directory.
    try:
        with receipt:
            before, existing = inventory()
            print(json.dumps(dict(trial=label, before=before)), file=sys.stderr, flush=True)
            check_budget(before, volume)
            scratch = Path(tempfile.mkdtemp(prefix='trial-scratch-', dir=BUILD))
            original = scratch.lstat()
            json.dump(dict(pid=os.getpid(), label=label, started_ns=time.time_ns(), volume=str(volume),
                           before=before, scratch=scratch.name, disks=sorted(map(str, existing))), receipt)
            receipt.flush()
            os.fsync(receipt.fileno())
    except BaseException:
        marker.unlink()
        raise
    completed = False
    try:
        yield scratch
        # Clean only scratch outputs from successful trials. Keep unknown files, new disks and failed trials for review.
        if linked(scratch.lstat()) or not os.path.samestat(original, scratch.lstat()):
            raise RuntimeError('Trial scratch directory was replaced.')
        outputs = list(scratch.iterdir())
        for output in outputs:
            info = output.lstat()
            if (linked(info) or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                    or not output.name.lower().endswith(VIDEO)):
                raise RuntimeError(f'Unexpected scratch output. Review {scratch}.')
        for output in outputs:
            output.unlink()
        scratch.rmdir()
        completed = True
    finally:
        # Measure again even on failure and release the slot only after the final checks succeed.
        try:
            after, disks = inventory()
            retained = disks - existing - {reusable}
            print(json.dumps(dict(trial=label, after=after, new_disks=len(retained),
                                  allocation_delta_bytes=after['total'] - before['total'])), file=sys.stderr, flush=True)
            if completed:
                check_budget(after, volume)
                if retained:
                    raise RuntimeError('A new trial disk remains. Verify shutdown and recovery before continuing.')
        except (OSError, RuntimeError):
            if completed:
                raise
            print('Final artifact inventory failed. Review the pending trial.', file=sys.stderr)
    marker.unlink()


# IMPLEMENTED: cache_artifact
def cache_artifact(source, digest):
    """Reuse a verified image or runtime from source by its expected SHA-256 digest."""
    # Share digest-addressed files across runs and never evict rollback images or external inputs.
    if len(digest) != 64 or not set(digest) <= set('0123456789abcdef'):
        raise ValueError('Expected a lowercase SHA-256 digest.')
    cache = BUILD / 'trial-cache'
    cache.mkdir(mode=0o700, exist_ok=True)
    if linked(cache.lstat()):
        raise RuntimeError('Cache must be a local directory.')
    target = cache / digest
    if os.path.lexists(target):
        if linked(target.lstat()) or not target.is_file() or target.stat().st_nlink != 1:
            raise RuntimeError('Unsafe cache entry.')
        with target.open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != digest:
                raise RuntimeError('Corrupt cached artifact.')
        return target

    # Verify new content before publishing it and refuse a full cache without deleting retained evidence.
    size = source.stat().st_size
    used = 0
    for path in cache.iterdir():
        if linked(path.lstat()) or not path.is_file():
            raise RuntimeError('Unexpected object in trial cache.')
        used += allocated(path)
    if not source.is_file() or size + used > CACHE_LIMIT:
        raise RuntimeError('Trial cache full or source is not a file.')
    if shutil.disk_usage(cache).free - size < TRIAL_RESERVE:
        raise RuntimeError('Insufficient cache space above the trial reserve.')
    with tempfile.TemporaryDirectory(dir=cache) as folder:
        candidate = Path(folder) / 'download'
        shutil.copyfile(source, candidate)
        with candidate.open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != digest:
                raise RuntimeError('Artifact digest mismatch.')
        if allocated(candidate) + used > CACHE_LIMIT:
            raise RuntimeError('Trial cache full.')
        candidate.rename(target)
    return target


def watch(volume, label, disk=None):
    """Measure a script until interpreter exit, after its later shutdown callbacks run."""
    stack = ExitStack()
    stack.enter_context(measure(volume, label, disk))
    atexit.register(stack.close)


def begin_trial(volume, label):
    """Return the success callback and scratch path for a top-level script using volume and label."""
    stack = ExitStack()
    scratch = stack.enter_context(trial(volume, label))
    # Only an explicit close after successful shutdown releases the marker. Exit alone is not a receipt.
    atexit.register(stack.__exit__, RuntimeError, RuntimeError('Trial did not finish.'), None)
    return stack.close, scratch


if __name__ == '__main__':
    import argparse
    import subprocess

    parser = argparse.ArgumentParser(description='Measure a private test against its actual state directory.')
    parser.add_argument('--cache', nargs=2, action='append', default=[], metavar=('SHA256', 'SOURCE'))
    parser.add_argument('state', type=Path)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    options = parser.parse_args()
    if not options.command:
        parser.error('Supply a test command after the state directory.')
    state = options.state.resolve()
    if not state.is_relative_to(BUILD.resolve()):
        parser.error('Keep private state under ~/gamer-build so all trials share the same budget.')
    with measure(state, 'private test', state / 'data.img'), trial(state, 'private test') as scratch:
        environment = dict(os.environ, GAMER_TRIAL_SCRATCH=str(scratch))
        for index, (digest, source) in enumerate(options.cache):
            environment[f'GAMER_TRIAL_INPUT_{index}'] = str(cache_artifact(Path(source), digest))
        if options.cache:
            check_budget(inventory()[0], state)
        status = subprocess.call(options.command, env=environment)
        if status:
            sys.exit(status)
