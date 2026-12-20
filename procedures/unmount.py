# /// script
# requires-python = ">=3.12"
# ///
"""unmount: stops the session's rclone and removes the session's folder.

Refuses while files are still waiting to upload, because rclone's cache is then the only copy of
a save. Parameter `discard_pending` (default false) removes them anyway, for a session the user
chose to abandon.
"""

import fcntl

from gamer_lib import *
from package_store import *

values, current = parameters(), session()
if not current.folder.exists():
    mark("result", status="unmounted", already=True)
    sys.exit(0)

discard = values.get("discard_pending") is True
desktop_lock = os.open(current.folder, os.O_DIRECTORY | os.O_NOFOLLOW)
try:
    try:
        fcntl.flock(desktop_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        fail("the session still has active desktop commands")
    status = systemctl("is-active", current.rclone_unit, check=False, timeout=10)
    running = status.returncode == 0 and status.stdout.strip() == "active"
    if not running and status.stdout.strip() not in ("inactive", "failed", "unknown"):
        fail("could not verify the session mount state")
    if not discard:
        if running:
            waiting = pending_uploads(current, timeout=10)
            if waiting:
                fail("files are still waiting to upload", pending=[item["name"] for item in waiting])
            confirm_uploads(current)
        elif current.cache.exists() and any(file.is_file() for file in current.cache.rglob("*")):
            fail("the stopped mount may still hold saves; remount the session to retry")

    if any(current.folder.glob("desktop-*")):
        recorder = f"gamer-replay-{current.session_id}.service"
        stopped = systemctl("stop", recorder, check=False, timeout=15)
        if stopped.returncode not in (0, 5):  # A collected recorder unit no longer exists.
            fail("could not stop the session recorder")

    # Stop the session's mount and verify that it detached before deleting any local state. Retain uncertain or dirty data for the next authorized retry.
    if running:
        systemctl("stop", current.rclone_unit, timeout=30)
    if current.mount.is_mount():
        run("fusermount3", "-u", current.mount, timeout=10)
    if current.mount.is_mount():
        fail("the session directory is still mounted")
    if not discard:
        # A writer may have closed a file between the queue check and stopping rclone.
        for metadata in (current.cache / "vfsMeta").rglob("*"):
            if metadata.is_file() and json.loads(metadata.read_bytes()).get("Dirty") is not False:
                fail("the stopped mount still has unsaved changes; remount the session to retry")
    release_packages(current)
except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
    fail("could not verify a clean unmount; keeping the session for retry")
finally:
    os.close(desktop_lock)
mark("result", status="unmounted")
