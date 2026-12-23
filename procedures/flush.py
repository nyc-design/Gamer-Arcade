# /// script
# requires-python = ">=3.12"
# ///
"""flush: makes every waiting upload of the session due now and waits until rclone has sent them.

Parameter: `timeout_seconds` (default 600). Fails, and changes nothing, when files are still
waiting at the end, so the unmount procedure keeps them on disk.
"""

from gamer_lib import *

values, current = parameters(), session()
deadline = time.monotonic() + values.get("timeout_seconds", 600)


def remaining_seconds() -> float:
    """Bound every mount call by the same flush deadline."""
    return max(0, min(60, deadline - time.monotonic()))


def expire_and_count() -> int:
    """Makes each waiting upload due now and returns how many files are waiting or uploading."""
    waiting = pending_uploads(current, timeout=remaining_seconds())
    for item in waiting:
        if not item.get("uploading"):
            rclone_rc(current, "vfs/queue-set-expiry", id=item["id"], expiry=-1, timeout=remaining_seconds())
    return len(waiting)


try:
    if systemctl("is-active", "--quiet", current.rclone_unit, check=False, timeout=remaining_seconds()).returncode != 0:
        fail("the session is not mounted")
    total = remaining = expire_and_count()
    while remaining:
        mark("progress", stage="flushing", pending=remaining)
        time.sleep(min(1, remaining_seconds()))
        if not remaining_seconds():
            fail("files are still waiting to upload", pending_count=remaining)
        remaining = expire_and_count()
    confirm_uploads(current, timeout=remaining_seconds())
    check_write_cache(current, deadline)
except (OSError, subprocess.SubprocessError, ValueError):
    fail("could not confirm uploads; keeping the session for retry")
mark("result", status="flushed", files=total)
