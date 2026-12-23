# /// script
# requires-python = ">=3.12"
# ///
"""stream: makes Punktfunk ready for the session's player to connect.

Arms pairing and reports the PIN, which the backend hands to the player's client. Parameter:
`pairing_seconds`, how long the PIN stays valid (default 600).
"""

import re

from gamer_lib import *

values, current = parameters(), desktop_session()
if systemctl("is-active", "--quiet", "punktfunk-host.service", check=False).returncode != 0:
    fail("Punktfunk is not running")
armed = run("punktfunk-host", "ctl", "pair", "arm", "--ttl", str(values.get("pairing_seconds", 600)), check=False)
pin = re.search(r"^pin\s+(\S+)", armed.stdout + armed.stderr, re.MULTILINE)
if armed.returncode != 0 or pin is None:
    fail("Punktfunk did not arm pairing", detail=(armed.stdout + armed.stderr)[-500:])
# Tailnet clients reach the guest directly, without the host's UDP forward.
mark("result", status="ready", pin=pin.group(1), port=int(os.environ.get("GAMER_STREAM_PORT", "9777")), guest_port=9777)
