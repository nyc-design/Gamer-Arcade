---
node: 04SWDVB4A3YWG4QVAM6NXYDJDA
hint: procedures/boot.py::fetch_artifact
author: Coder
---
# Verified upgrade and rollback logic review

**Purpose:** Start a new game on the release selected by the backend without breaking another game or losing the previous working installation. If the update fails, report the failure and keep the previous files available for a signed rollback.

The checks approve the proposed logic, not the implementation.

- [x] [Select the release][prepare] from the signed manifest for this host. Keep explicit local directories and the administrator's Linux image outside the downloader.
- [x] [Validate the cached installation][fetch] against the selected content and the installed file hashes. Rebuild a missing or broken installation in a separate directory. Do not replace files a running or recovering guest might need.
- [x] [Download each part][download] into staging and verify its hash. [Publish complete files][fetch] on the same volume only after the contents pass verification. Recover interrupted staging on retry.
- [x] [Check both the runtime and image][prepare] before launch. Verify the guest's reported image version and existing readiness checks before [recording success][retain]. Keep the previous working release. Skip removal when another session might use the files.
- [x] On failure, keep the current game and user data intact. Report the failure instead of silently booting a different version. [Select the previous release][prepare] only when another signed boot command requests it.

[prepare]: ../../../../procedures/boot.py#L398
[fetch]: ../../../../procedures/boot.py#L443
[download]: ../../../../procedures/boot.py#L361
[retain]: ../../../../procedures/boot.py#L504
