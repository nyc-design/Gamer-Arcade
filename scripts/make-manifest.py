"""Writes the image part of a release manifest (docs/release-manifest.md) from an image release
of this repository, using the checksums the image workflow published.

    python3 scripts/make-manifest.py gamer-image-2 > arcade-manifest.json
"""

import json
import subprocess
import sys

release = sys.argv[1]
repository = "nyc-design/Gamer-Arcade"
base = f"https://github.com/{repository}/releases/download/{release}"
targets = {}
for architecture, names in (("amd64", ["windows-x86_64", "linux-x86_64"]), ("arm64", ["darwin-arm64", "linux-arm64"])):
    listing = subprocess.run(["gh", "release", "download", release, "-R", repository, "-p", f"gamer-{architecture}-sha256.txt", "-O", "-"], capture_output=True, text=True)
    if listing.returncode != 0:
        continue  # this release has no build for the architecture
    sums = {line.split()[1]: line.split()[0] for line in listing.stdout.splitlines() if line.strip()}
    prefix = f"gamer-{architecture}-"
    parts = sorted(name for name in sums if name.startswith(prefix + "rootfs.qcow2.part"))
    image = {
        "version": release,
        "files": [
            {"name": "vmlinuz", "url": f"{base}/{prefix}vmlinuz", "sha256": sums[prefix + "vmlinuz"]},
            {"name": "initramfs.img", "url": f"{base}/{prefix}initramfs.img", "sha256": sums[prefix + "initramfs.img"]},
            {"name": "rootfs.qcow2", "parts": [{"url": f"{base}/{name}", "sha256": sums[name]} for name in parts]},
        ],
    }
    for name in names:
        targets[name] = {"image": image}
json.dump({"targets": targets}, sys.stdout, indent=1)
