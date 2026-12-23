"""Host lifecycle helpers included in boot and shutdown."""


# IMPLEMENTED: lock_arcade
def lock_arcade(root: Path):
    """Hold the host lifecycle lock in root until the signed procedure exits."""
    # Serialize admission and shutdown across all slots so a second start reads current memory and disk use.
    folder = root / "vm"
    folder.mkdir(exist_ok=True)
    lock = (folder / "boot.lock").open("a+b")
    if os.name == "nt":
        import msvcrt

        deadline = time.monotonic() + 300
        while True:
            try:
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    fail("Another environment is still starting or stopping. Retry after it finishes.")
                time.sleep(0.2)
    else:
        import fcntl

        fcntl.flock(lock, fcntl.LOCK_EX)
    return lock


# IMPLEMENTED: select_vm
def select_vm(root: Path, session_id: str | None, starting: bool):
    """Return the session endpoints and selected storage slot under root. A missing session_id selects legacy mode. Only a starting guest may allocate a slot."""
    # Keep a legacy single guest separate from the session registry. Never guess which guest a command meant.
    path = root / "environment.json"
    saved = json.loads(path.read_text()) if path.exists() else None
    if session_id is None:
        if saved is not None and "sessions" in saved:
            fail("A session ID is required while individual environments are assigned")
        return {}, 0, root, saved
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", session_id):
        fail("Invalid session ID")
    if saved is not None and set(saved) != {"sessions"}:
        fail("Finish the legacy environment before starting separate sessions")
    sessions = saved["sessions"] if saved is not None else {}
    if not isinstance(sessions, dict):
        fail("Invalid environment registry")
    used = set()
    for entry in sessions.values():
        slot = entry["slot"]
        if type(slot) is not int or slot < 0 or slot in used:
            fail("Invalid or duplicate environment slot")
        used.add(slot)

    # Match an existing session exactly or reuse the lowest idle slot. Slot zero owns the original disk.
    descriptor = sessions.get(session_id)
    if descriptor is None and not starting:
        mark("result", status="stopped", already=True)
        sys.exit(0)
    slot = descriptor["slot"] if descriptor else next(index for index in range(len(used) + 1) if index not in used)

    # Reject redirected storage before touching keys, disks or snapshots.
    directory = root if slot == 0 else root / "slots" / str(slot)
    for item in (directory, directory / "vm", directory / "data.img"):
        if item.resolve() != root.resolve() / item.relative_to(root):
            fail("Environment storage must not be redirected")
    disk = directory / "data.img"
    if disk.exists() and (not disk.is_file() or disk.stat().st_nlink != 1):
        fail("The environment needs an independent writable disk")
    if descriptor and "pinned" in descriptor:
        pinned = descriptor["pinned"]
        if (set(descriptor) != {"slot", "pid", "recovery", "pinned"} or not isinstance(pinned, dict)
                or pinned.get("slot") != slot or pinned.get("pid") != descriptor["pid"]
                or pinned.get("host") != "127.0.0.1" or pinned.get("identity_file") != str(directory / "vm" / "key")
                or not pinned.get("host_key") or not pinned.get("boot_id")):
            fail("The pending VM does not match its reservation")
    return sessions, slot, directory, descriptor


# IMPLEMENTED: publish_vm
def publish_vm(path: Path, sessions: dict, session_id: str | None, descriptor: dict | None) -> None:
    """Update one entry in sessions at path. A missing session_id selects legacy mode. A missing descriptor releases only that session."""
    # Publish a complete replacement atomically. Remove the file only when no sessions remain.
    if session_id is not None:
        if descriptor is None:
            sessions.pop(session_id)
        else:
            sessions[session_id] = descriptor
        descriptor = {"sessions": sessions} if sessions else None
    if descriptor is None:
        path.unlink(missing_ok=True)
        return
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(descriptor, indent=1))
    temporary.replace(path)
