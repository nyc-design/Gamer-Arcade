# Release manifest

Use the [storage2 pins](../testing/21-storage2.json) with the [candidate instructions](arcade-status.md). The example below illustrates the format only. Linux uses the [administrator-pinned shared image](runtime-architecture.md#linux-endpoint) instead of downloading a VM runtime. A session cannot supply a path to a privileged mount.

A release manifest tells an arcade which Gamer image and which VM runtime to run. It is one JSON file, published as a release asset of this repository. The backend puts the manifest's URL and SHA-256 into the boot command's signed values (`manifest_url`, `manifest_sha256`), so the backend decides which version an arcade runs and a changed manifest is refused.

```json
{
  "targets": {
    "windows-x86_64": {
      "image": {"version": "gamer-image-2", "files": [
        {"name": "vmlinuz", "url": "https://…/gamer-amd64-vmlinuz", "sha256": "…"},
        {"name": "initramfs.img", "url": "…", "sha256": "…"},
        {"name": "rootfs.qcow2", "parts": [{"url": "…part00", "sha256": "…"}]}
      ]},
      "runtime": {"version": "gamer-runtime-windows-fec7df5", "files": [
        {"name": "runtime.zip", "url": "…", "sha256": "…", "extract": true}
      ]}
    }
  }
}
```

A target is `<os>-<architecture>`: `darwin-arm64`, `windows-x86_64`, `linux-x86_64` or `linux-arm64`. A file with `parts` is downloaded piece by piece and joined, because a release asset may not exceed 2 GiB. A file with `extract` is an archive that is unpacked into the version's folder, and `folder` names the folder inside it that holds `bin`.

### Upgrades and rollback

The backend selects an upgrade by sending a new signed manifest URL and digest. The host never polls for the latest release. A running VM stays on its current release. Stop that session before requesting a different manifest for it. An explicit `image_dir` or `runtime_dir` bypasses download and verification for that component only.

For each managed component, `boot` checks the cached file hashes and link targets against a local inventory made from verified downloads. This detects disk corruption, not malicious changes by someone who controls the agent account. An empty legacy `.complete` marker does not qualify. Cleanup keeps legacy folders and installations with missing or unreadable inventories because it cannot verify ownership. A first upgrade or repair can therefore leave an extra copy on disk.

Downloads go into a private staging directory under `<state>/artifacts/<kind>/`. The host verifies each part before extracting a runtime or publishing a complete installation. Repairs use a new directory rather than changing files under a running guest. The host checks the guest image version against the manifest and runs the normal readiness checks before recording success in `<state>/artifacts/booted.json`. It preserves the previous working version of each component. Cleanup waits for a successful boot without another registered guest.

If an update fails, the host reports failure. It never starts another release automatically. To roll back, send a new signed boot command with the previous manifest URL and digest. The previous manifest must be accessible. Verified files can be reused without downloading the installation again.

### Windows first-draw check

Leave `GAMER_WINDOWS_VULKAN_MANIFEST` unset for normal driver discovery. Before reporting a new Windows VM ready, `boot` checks a fresh hardware Zink process through Venus. One point must produce one sample, a white center and 24 unchanged blue neighbours. Failure stops the new VM without retrying on another driver. Shut down an older VM before switching procedures or changing driver selection.

For a machine with the [verified first-draw failure](arcade-status.md#first-draw-and-layered-rendering-2026-12-19), an operator can separately obtain the matching signed AMD 25.8.1 x64 package. Verify the publisher and GPU support and keep the extracted package in a trusted local folder. Set `GAMER_WINDOWS_VULKAN_MANIFEST` only in the agent's launch environment to the absolute path of `amd-vulkan64.json` beside `amdvlk64.dll`. Do not set system loader variables. The boot procedure pins both file hashes and passes `VK_DRIVER_FILES` and `DISABLE_LAYER_AMD_SWITCHABLE_GRAPHICS_1=1` only to QEMU. It rejects a missing, different or duplicate AMD driver module. Gamer neither downloads nor installs this driver.

### Generate the manifest

`scripts/make-manifest.py` checks the image checksums against the uploaded assets and requires consecutive disk parts starting at `part00`. A checksum download failure stops generation. An architecture with no assets is omitted. The selected runtime archive must also have a published SHA-256 digest:

```sh
python3 scripts/make-manifest.py gamer-image-21 --windows-runtime gamer-runtime-windows-fec7df5 > arcade-manifest.json
```

Use `--macos-runtime TAG` once a verified `gamer-runtime-darwin-arm64.tar.gz` release exists. Until then use the pinned Mac `runtime_dir`. Verify that the selected archive puts `bin/` at the root. Verify all expected architectures because image releases can be partial. The generator rejects requested runtimes without a matching image or published digest.
