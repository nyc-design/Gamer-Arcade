"""Build a release manifest from verified Gamer-Arcade release assets.

    python3 scripts/make-manifest.py gamer-image-21 --windows-runtime gamer-runtime-windows-fec7df5
"""

import argparse
import json
import re
import subprocess
import sys

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('image')
parser.add_argument('--windows-runtime')
parser.add_argument('--macos-runtime')
options = parser.parse_args()
release = options.image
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
for target, tag, archive in (
    ('windows-x86_64', options.windows_runtime, 'winq-emu-alpha10-portable.zip'),
    ('darwin-arm64', options.macos_runtime, 'gamer-runtime-darwin-arm64.tar.gz'),
):
    if tag is None:
        continue
    if target not in targets or not re.fullmatch(r'gamer-runtime-[A-Za-z0-9._-]+', tag):
        parser.error(f'Missing image or invalid runtime tag for {target}')
    assets = json.loads(subprocess.check_output(['gh', 'release', 'view', tag, '-R', repository, '--json', 'assets']))['assets']
    hashes = [asset['digest'] for asset in assets if asset['name'] == archive and asset['state'] == 'uploaded']
    if len(hashes) != 1 or not re.fullmatch('sha256:[a-f0-9]{64}', hashes[0] or ''):
        parser.error(f'Expected one verified {archive} in {tag}')
    targets[target]['runtime'] = {'version': tag, 'files': [{
        'name': 'runtime.zip' if target == 'windows-x86_64' else 'runtime.tar.gz',
        'url': f'https://github.com/{repository}/releases/download/{tag}/{archive}',
        'sha256': hashes[0].split(':')[1], 'extract': True,
    }]}
json.dump({'targets': targets}, sys.stdout, indent=1)
