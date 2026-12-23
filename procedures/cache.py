# /// script
# requires-python = ">=3.12"
# ///
"""Cache immutable packages from the session WebDAV by SHA-256.

`packages` lists paths and digests, with optional `extract` or `executable` flags.
`store_budget_gb` limits retained packages, not active games. Null or missing means 40 GiB.
"""

import hashlib
import tempfile

from gamer_lib import *
from package_store import *

# Reserve real blocks during staging because archive expansion is not known in advance.
SAVE_RESERVE = 256 * 2**20


def stage_package(package: dict, folder: Path, current: Session) -> None:
    """Verify `package` from the WebDAV of `current` before publishing its files in `folder`."""
    name = Path(package["path"]).name
    with tempfile.TemporaryDirectory(dir=current.folder, prefix="package-") as temporary:
        staging = Path(temporary)
        source = staging / name
        copied = run("rclone", "--config", current.rclone_config, "copyto", "dav:" + package["path"][1:],
                     source, "--multi-thread-streams", "4", check=False)
        if copied.returncode:
            fail(f"{name} could not be downloaded; check the connection and free space")
        with source.open("rb") as file:
            digest = hashlib.file_digest(file, "sha256").hexdigest()
        if digest != package["sha256"]:
            fail(f"{name} does not match its SHA-256", expected=package["sha256"], got=digest)
        if package.get("extract"):
            mark("progress", stage="extracting", package=name)
            content = staging / "content"
            content.mkdir()
            if run("bsdtar", "-xf", source, "-C", content, check=False).returncode:
                fail(f"{name} could not be extracted; check the archive and free space")
            source.unlink()
        elif package.get("executable"):
            source.chmod(0o755)
        (staging / ".complete").touch()
        staging.rename(folder)


# IMPLEMENTED: cache_packages
def cache_packages() -> None:
    """Prepare this session's immutable packages without evicting another session's files."""
    # Reject invalid hashes, mutable inputs and unsafe paths before changing the package store.
    values, current = parameters(), session()
    wanted = values["packages"]
    limit = values.get("store_budget_gb")
    if limit is not None and (type(limit) is not int or limit < 0):
        fail("store_budget_gb must be a nonnegative integer or null")
    budget = (40 if limit is None else limit) * 2**30
    # Only the primary disk retains inactive packages. Extra guests release their working sets at unmount.
    if os.environ.get("GAMER_VM_SLOT", "0") != "0":
        budget = 0
    for package in wanted:
        path = package["path"]
        parts = path.split("/")
        if (not re.fullmatch("[0-9a-f]{64}", package["sha256"]) or len(parts) < 3 or parts[0]
                or parts[1].lower() not in {"emulators", "tools", "games", "firmware", "bios", "runners"}
                or any(part in ("", ".", "..") for part in parts[1:]) or "\\" in path
                or parts[-1] == ".complete" or (parts[-1] == "content" and package.get("extract"))):
            fail("expected a hashed immutable package under a supported WebDAV directory")

    # Serialize package changes, preserve earlier requests for this session and record the retention limit.
    with package_lock(current) as store:
        own, others = package_references(current)
        requested = {item["sha256"] for item in wanted}
        protected = own | others | requested
        write_record(store.parent / "package-budget.json", budget)
        # Even a cancelled batch can leave completed packages. Unmount must know to release them.
        write_record(current.folder / "packages.json", sorted(own | requested))

        # Reuse complete packages or stage and verify new content without consuming the space reserved for saves.
        with tempfile.TemporaryFile(dir=store) as reserve:
            reserved = False
            for number, package in enumerate(wanted, start=1):
                digest = package["sha256"]
                folder = store / digest
                marker = folder / ".complete"
                if folder.is_symlink() or marker.is_symlink():
                    fail("a cached package must not be redirected")
                if marker.is_file():
                    marker.touch()
                    continue
                if folder.exists():
                    if digest in own or digest in others:
                        fail("an active package is incomplete")
                    shutil.rmtree(folder)
                if not reserved:
                    trim_packages(store, budget, protected)
                    os.posix_fallocate(reserve.fileno(), 0, SAVE_RESERVE)
                    reserved = True
                mark("progress", stage="caching", package=Path(package["path"]).name, number=number, of=len(wanted))
                stage_package(package, folder, current)

        # Publish only complete packages. Retain oversized active files until the session releases them.
        if shutil.disk_usage(store).free < SAVE_RESERVE:
            fail("too little free space for saves")
        total = trim_packages(store, budget, protected)
        mark("result", status="cached", packages=len(wanted), store_bytes=total, excess_bytes=max(0, total - budget))


try:
    cache_packages()
except OSError as error:
    fail("could not prepare the package store or reserve space for saves", errno=error.errno)
