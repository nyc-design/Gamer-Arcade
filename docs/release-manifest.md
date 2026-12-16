# Release manifest

Use the [tested download hashes for baseline 21](../testing/baseline-21.json) with the [candidate instructions](arcade-status.md). The example below illustrates the format only. Linux currently checks a local environment before manifest handling.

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
      "runtime": {"version": "r31-g13", "folder": "rt", "files": [
        {"name": "runtime.zip", "url": "…", "sha256": "…", "extract": true}
      ]}
    }
  }
}
```

A target is `<os>-<architecture>`: `darwin-arm64`, `windows-x86_64`, `linux-x86_64` or `linux-arm64`. A file with `parts` is downloaded piece by piece and joined, because a release asset may not exceed 2 GiB. A file with `extract` is an archive that is unpacked into the version's folder, and `folder` names the folder inside it that holds `bin`.

The boot procedure downloads only when the environment is not running and a listed version is missing from `<state>/artifacts/<kind>/<version>/`. It checks each download's SHA-256, but trusts a cached `.complete` marker. Use an isolated cache or verify the cached files separately. After a successful boot it keeps that version and the one that booted before it, and removes older ones.

`scripts/make-manifest.py` writes the image part of a manifest from an image release:

```sh
python3 scripts/make-manifest.py gamer-image-2 > arcade-manifest.json
```

Add runtime entries by hand. The Windows runtime comes from `nyc-design/try-omarchy-windows`. Check the archive root before setting `folder`: r31-g14 already contains `bin/` at its root. Mac still needs a verified `runtime_dir`. A missing architecture can be silently omitted by the generator, so verify every expected target.
