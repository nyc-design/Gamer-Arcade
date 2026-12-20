"""Shared package retention for the cache and unmount procedures."""

import shutil
import tempfile
from contextlib import contextmanager

from gamer_lib import *


@contextmanager
def package_lock(current: Session):
    """Serialize admission and release in the package store used by `current`."""
    import fcntl

    store = current.folder.parent.parent / "packages"
    store.mkdir(exist_ok=True)
    if store.is_symlink():
        fail("the package store must not be redirected")
    descriptor = os.open(store, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield store
    finally:
        os.close(descriptor)


def package_references(current: Session) -> tuple[set[str], set[str]]:
    """Return hashes pinned by `current` and by all other sessions, including sessions awaiting recovery."""
    own, others = set(), set()
    for folder in current.folder.parent.iterdir():
        record = folder / "packages.json"
        if not record.exists():
            continue
        hashes = json.loads(record.read_text())
        if not isinstance(hashes, list) or not all(isinstance(item, str) and re.fullmatch("[0-9a-f]{64}", item) for item in hashes):
            fail("invalid session package references; keeping the store unchanged")
        (own if folder == current.folder else others).update(hashes)
    return own, others


def write_record(path: Path, value) -> None:
    """Publish `value` as JSON at `path` without exposing a partial record after interruption."""
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as temporary:
        json.dump(value, temporary)
    Path(temporary.name).replace(path)


# IMPLEMENTED: trim_packages
def trim_packages(store: Path, budget: int, protected: set[str]) -> int:
    """Return retained bytes in `store` after applying `budget` in bytes without removing `protected` package hashes."""
    # Measure only package directories. Never follow an alias into the session folders.
    total = 0
    inactive = []
    for folder in store.iterdir():
        if not re.fullmatch("[0-9a-f]{64}", folder.name) or folder.is_symlink() or not folder.is_dir():
            continue
        size = sum(file.stat().st_size for file in folder.rglob("*") if not file.is_symlink() and file.is_file())
        total += size
        if folder.name not in protected:
            marker = folder / ".complete"
            # A game larger than the entire budget cannot be retained, even if it was the last file used.
            inactive.append((size <= budget, marker.stat().st_mtime_ns if marker.exists() else 0, folder, size))

    # Remove least recently used inactive packages first. Active packages can exceed the retention limit until unmount.
    for _, _, folder, size in sorted(inactive):
        if total <= budget:
            break
        shutil.rmtree(folder)
        total -= size
    return total


# IMPLEMENTED: release_packages
def release_packages(current: Session) -> None:
    """Release only the package references belonging to the stopped session `current`."""
    # Under the same lock as admission, protect every other session before trimming and releasing this session's references.
    with package_lock(current) as store:
        record = current.folder / "packages.json"
        if record.exists():
            _, others = package_references(current)
            budget = json.loads((store.parent / "package-budget.json").read_text())
            if type(budget) is not int or budget < 0:
                fail("invalid package budget; keeping the store unchanged")
            trim_packages(store, budget, others)
            record.unlink()
        shutil.rmtree(current.folder)
