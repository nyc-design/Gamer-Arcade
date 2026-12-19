#!/usr/bin/env python3
"""Check the direct video protocol and recorded GPU transfers independently of encoder selection."""

from pathlib import Path


# STUB: check_protocol
def check_protocol(renderer: Path, mesa: Path) -> None:
    """Compare the patched source trees in renderer and mesa against the direct video wire format."""
    # Check the capability and command numbers independently because only Mesa declares the GBM modifier query.

    # Exercise the decoder with valid fields and reject missing negotiation, malformed lengths, wrong versions and unsupported conversions.
    raise NotImplementedError


# STUB: check_frames
def check_frames(events: Path) -> None:
    """Check the complete sequence of observed capture and encode operations in events."""
    # Match the capture allocation, adapter and producer release to the actual video processor input, not just a frame number.

    # Reject raw CPU transfers, staging, intermediate copies, redundant draws and a different texture at hardware submission.

    # Require one conversion for each submitted frame and reject premature reuse of the source or encoder texture.

    # Reject missing or duplicate outcomes, unexplained drops and outstanding references after stream teardown.
    raise NotImplementedError
