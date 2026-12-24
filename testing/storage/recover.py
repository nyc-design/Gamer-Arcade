"""Recover allocation from one explicitly selected, offline test disk."""

import argparse
from contextlib import contextmanager
import heapq
import json
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from host_storage import MIN_FREE, allocated, measure


def enrollment_file(state):
    """Return the current identity path in state, or the frozen agent's path for older trials."""
    current = state / 'enrollment.json'
    return current if os.path.lexists(current) else state / 'enrolment.json'


def check_state(state):
    """Require an offline test identity in state. Pending commands are not permission to discard data."""
    if not (state.name.startswith(('gamer-agent-', 'storage-test-')) or state.name == 'matrix-state' or state.parent.name == '.trial'):
        raise RuntimeError('Expected a test state directory, not installed arcade state.')
    snapshots = state / 'vm/snapshots'
    if state.is_symlink() or os.path.lexists(state / 'environment.json') or (snapshots.exists() and any(snapshots.iterdir())):
        raise RuntimeError('Stop the trial and resolve snapshots before recovery.')
    enrollment = enrollment_file(state)
    if not os.path.lexists(enrollment) and state.name.startswith('storage-test-'):
        parameters = json.loads((state / 'parameters.json').read_text())
        if parameters.get('data_disk_gb') == 8 and parameters.get('local_stream_only') is True:
            return
    identity = json.loads(enrollment.read_text())
    config = json.loads((state / 'config.json').read_text())
    key = (Path(__file__).resolve().parents[1] / 'keys/test-1.pub').read_text().strip()
    if (not re.fullmatch(r'http://127\.0\.0\.1:\d+', identity['backend']) or
            not identity['arcade_id'] or config.get('test_keys') != {'test-1': key}):
        raise RuntimeError('Expected a local mock trial with the repository test key.')


def windows_open(path, flags):
    """Open path for reading with only delete sharing so a live writer prevents replacement."""
    import ctypes
    import msvcrt
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateFileW.restype = ctypes.c_void_p
    handle = kernel.CreateFileW(path, 0x80000000, 4, None, 3, 0, None)
    if handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    return msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)


# IMPLEMENTED: replace_disk
def replace_disk(candidate, disk):
    """Atomically replace disk with the verified candidate while the original remains exclusively open."""
    # Windows requires POSIX rename semantics to replace an open destination without releasing our guard.
    if os.name != 'nt':
        os.replace(candidate, disk)
        return

    import ctypes
    from ctypes import wintypes
    destination = str(disk.absolute()).encode('utf-16-le')

    # Reserve a UTF-16 terminator even when alignment leaves no padding. FileNameLength excludes it.
    class RenameInfo(ctypes.Structure):
        _fields_ = [('flags', wintypes.DWORD), ('root', wintypes.HANDLE), ('length', wintypes.DWORD),
                    ('name', ctypes.c_ubyte * (len(destination) + 2))]

    replace_existing, posix_semantics = 1, 2
    info = RenameInfo(replace_existing | posix_semantics, None, len(destination))
    info.name[:len(destination)] = destination

    # Use the candidate handle for the rename and fail closed if the filesystem refuses the operation.
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateFileW.restype = wintypes.HANDLE
    delete_access, open_existing, rename_info_ex = 0x10000, 3, 22
    handle = wintypes.HANDLE(kernel.CreateFileW(str(candidate), delete_access, 0, None, open_existing, 0, None))
    if handle.value == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if not kernel.SetFileInformationByHandle(handle, rename_info_ex, ctypes.byref(info), ctypes.sizeof(info)):
            raise ctypes.WinError(ctypes.get_last_error())
    finally:
        kernel.CloseHandle(handle)


def fingerprint(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise RuntimeError('Expected a regular disk without hard links.')
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def mac_holders(disk):
    # A VM can hold the file without taking the advisory lock.
    result = subprocess.run(['lsof', '-Fpf', str(disk)], capture_output=True, text=True, timeout=10)
    holders = result.stdout.splitlines()
    if result.returncode or result.stderr or len(holders) != 2 or holders[0] != f'p{os.getpid()}':
        raise RuntimeError('Cannot confirm exclusive access to the test disk.')


@contextmanager
def linux_lease_signals():
    # An opener breaking our lease must abort recovery, not terminate Python with a staging file left behind.
    if sys.platform != 'linux':
        yield
        return

    def interrupted(signum, frame):
        raise RuntimeError('Another process requested access to the trial disk.')

    previous = signal.signal(signal.SIGIO, interrupted)
    try:
        yield
    finally:
        signal.signal(signal.SIGIO, previous)


@contextmanager
def exclusive(disk):
    """Hold disk open through replacement and reject active or changing files."""
    identity = fingerprint(disk)
    with linux_lease_signals(), open(disk, 'rb' if os.name == 'nt' else 'r+b', opener=windows_open if os.name == 'nt' else None) as source:
        if os.name != 'nt':
            import fcntl
            fcntl.flock(source, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if sys.platform == 'linux':
                fcntl.fcntl(source, fcntl.F_SETLEASE, fcntl.F_WRLCK)
            elif sys.platform == 'darwin':
                mac_holders(disk)
            else:
                raise RuntimeError('Cannot verify disk ownership on this host.')
        if fingerprint(disk) != identity or not os.path.samestat(os.fstat(source.fileno()), disk.lstat()):
            raise RuntimeError('The trial disk changed while opening.')
        yield source


def finish_trial(state, arcade):
    """Release a fresh, successfully flushed and stopped test disk. Pass arcade=None for the unenrolled storage fixture."""
    disk = state / 'data.img'
    if not disk.exists():
        return
    check_state(state)
    if any((state / folder).exists() and any((state / folder).iterdir()) for folder in ('commands', 'sessions')):
        raise RuntimeError('Trial has commands or sessions. Keeping the disk.')
    enrollment = enrollment_file(state)
    if arcade is None:
        if not state.name.startswith('storage-test-') or os.path.lexists(enrollment):
            raise RuntimeError('Not a fresh storage fixture.')
    else:
        if not state.name.startswith(('gamer-agent-', 'storage-test-')) or json.loads(enrollment.read_text())['arcade_id'] != arcade:
            raise RuntimeError('Unexpected trial identity.')
        backup = state / 'identity-backup'
        backup.mkdir(mode=0o700)
        for name in (enrollment.name, 'config.json'):
            shutil.copy2(state / name, backup / name)
            if (backup / name).read_bytes() != (state / name).read_bytes():
                raise RuntimeError('Could not verify the test identity backup.')
    with measure(state, 'fresh disk cleanup', disk, cleanup=True), exclusive(disk):
        check_state(state)
        disk.unlink()


# IMPLEMENTED: ranges
def ranges(stream, size):
    """Yield the byte ranges of stream that may contain data before the logical end at size."""
    # On NTFS, ask the filesystem for allocated ranges through the already locked handle. Other hosts compare the whole file.
    if os.name != 'nt':
        yield 0, size
        return

    import ctypes
    import msvcrt
    from ctypes import wintypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    handle = wintypes.HANDLE(msvcrt.get_osfhandle(stream.fileno()))
    query_allocated_ranges, more_data = 0x940CF, 234
    extent = ctypes.c_int64 * 2
    entries = (extent * 256)()
    returned = wintypes.DWORD()
    position = 0

    # Continue a partial query at the first unchecked byte. Never interpret an error or an incomplete response as a hole.
    while position < size:
        request = extent(position, size - position)
        done = kernel.DeviceIoControl(handle, query_allocated_ranges, ctypes.byref(request), ctypes.sizeof(request),
                                      entries, ctypes.sizeof(entries), ctypes.byref(returned), None)
        if not done and ctypes.get_last_error() != more_data:
            raise ctypes.WinError(ctypes.get_last_error())
        count, remainder = divmod(returned.value, ctypes.sizeof(extent))
        if remainder or (not done and not count):
            raise RuntimeError('Incomplete NTFS allocation map.')
        for offset, length in entries[:count]:
            if offset < position or length <= 0 or offset >= size:
                raise RuntimeError('Invalid NTFS allocation map.')
            position = min(size, offset + length)
            yield offset, position
        if done:
            return


def chunks(source, copy=None):
    """Read source over the union of both allocation maps. When copy is None, use only the source map."""
    size = os.fstat(source.fileno()).st_size
    regions = ranges(source, size)
    if copy is not None:
        if os.fstat(copy.fileno()).st_size != size:
            raise RuntimeError('Sparse copy has a different length.')
        regions = heapq.merge(regions, ranges(copy, size))
    position = 0
    for start, end in regions:
        position = max(start, position)
        source.seek(position)
        while position < end:
            data = source.read(min(2**20, end - position))
            if not data:
                raise RuntimeError('The source disk ended unexpectedly.')
            yield position, data
            position += len(data)


def sparse_copy(source, candidate):
    """Write source into candidate without allocating aligned zero ranges."""
    if os.name == 'nt':
        subprocess.run(['fsutil', 'sparse', 'setflag', candidate], check=True)
    zero_chunk = bytes(2**20)
    zero_block = bytes(16384)
    size = os.fstat(source.fileno()).st_size
    remaining = 0
    with candidate.open('r+b') as target:
        # Extending a sparse file with truncate can allocate the entire trailing gap on Windows.
        if size:
            target.seek(size - 1)
            target.write(b'\0')
        for position, chunk in chunks(source):
            if remaining <= 0:
                if shutil.disk_usage(candidate.parent).free < MIN_FREE:
                    raise RuntimeError('Recovery reached the 32 GiB reserve. Keeping the original.')
                remaining = 128 * 2**20
            remaining -= len(chunk)
            if chunk == zero_chunk[:len(chunk)]:
                continue
            for offset in range(0, len(chunk), len(zero_block)):
                block = chunk[offset:offset + len(zero_block)]
                if block != zero_block[:len(block)]:
                    target.seek(position + offset)
                    target.write(block)
        target.flush()
        os.fsync(target.fileno())


def compare(source, candidate):
    # Only a hole in both equal-length files is known to be zero without reading either file.
    with candidate.open('rb') as copy:
        for position, chunk in chunks(source, copy):
            copy.seek(position)
            if copy.read(len(chunk)) != chunk:
                raise RuntimeError('Sparse copy differs from the original.')


# IMPLEMENTED: compact
def compact(state):
    """Compact the offline test disk in state without changing any logical bytes."""
    # Refuse unknown identities, live state, snapshots and shared files before staging anything.
    state = state.parent.resolve(strict=True) / state.name
    check_state(state)
    disk = state / 'data.img'
    original = fingerprint(disk)
    size = allocated(disk)
    if shutil.disk_usage(state).free < MIN_FREE + size:
        raise RuntimeError('Recovery needs room for a copy above the 32 GiB reserve.')
    with measure(state, 'offline recovery', disk, cleanup=True), exclusive(disk) as source:
        # Stage a private sparse file beside the original so replacement cannot cross volumes.
        with tempfile.TemporaryDirectory(dir=state, prefix='.recover-') as folder:
            candidate = Path(folder) / 'data.img'
            candidate.touch(mode=0o600)
            sparse_copy(source, candidate)
            shutil.copystat(disk, candidate)
            if allocated(candidate) >= size:
                raise RuntimeError('Sparse copy does not reduce allocation. Kept the original.')
            # Compare all logical bytes and recheck both files before committing a smaller allocation.
            staged = fingerprint(candidate)
            compare(source, candidate)
            check_state(state)
            if sys.platform == 'darwin':
                mac_holders(disk)
            if fingerprint(disk) != original or fingerprint(candidate) != staged:
                raise RuntimeError('A disk changed during recovery. Refusing replacement.')
            # Release the old allocation before measuring the host. Remove only our staging file on failure.
            replace_disk(candidate, disk)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('state', type=Path)
    compact(parser.parse_args().state.absolute())
