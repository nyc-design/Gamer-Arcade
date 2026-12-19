"""Outline for the administrator-owned Linux endpoint service, not an agent procedure."""


# STUB: serve_endpoint
def serve_endpoint(uid: int) -> None:
    """Run one isolated environment for the configured non-root host account identified by uid."""
    # Require the fixed service's administrator-owned configuration and a registered client public key for uid. Reject user-writable inputs before mounting anything.

    # Verify the shared release and mount the root read-only. Prepare private writable runtime and home directories, a fresh host key and only the authorized persistent state.

    # Start systemd-nspawn with a private user mapping, separate PID, mount and network namespaces, a host-only management link and the selected GPU grants. Refuse missing isolation rather than relaxing it.

    # Boot the image's systemd, journal and gamer user manager. Start the private Cage and Hyprland desktop with the tested hardware-only settings, not the VM console login.

    # Restrict management SSH to gamer and the registered public key. Disable guest password and root login, forwarding and the image's VM-only sudo grant.

    # Publish only the verified instance identity, image version, host public key and management address in a root-owned runtime directory. Signal service readiness and supervise the child.

    # On failure, stop or interruption, withdraw the endpoint, stop the whole service group and release only the resources created for this instance.
    raise NotImplementedError
