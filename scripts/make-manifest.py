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
if not re.fullmatch(r'gamer-image-[A-Za-z0-9._-]+', release):
    parser.error('Expected a Gamer image release tag')
base = f"https://github.com/{repository}/releases/download/{release}"
assets = json.loads(subprocess.check_output(['gh', 'release', 'view', release, '-R', repository, '--json', 'assets']))['assets']
uploaded = {asset['name']: asset['digest'] for asset in assets if asset['state'] == 'uploaded'}
targets = {}
for architecture, names in (("amd64", ["windows-x86_64", "linux-x86_64"]), ("arm64", ["darwin-arm64", "linux-arm64"])):
    prefix = f"gamer-{architecture}-"
    if not any(asset['name'].startswith(prefix) for asset in assets):
        continue
    # An interrupted download must not silently turn a two-architecture release into a partial one.
    listing = subprocess.check_output(['gh', 'release', 'download', release, '-R', repository, '-p', prefix + 'sha256.txt', '-O', '-'], text=True)
    sums = {}
    for line in listing.splitlines():
        if not line.strip():
            continue
        fields = line.split()
        if len(fields) != 2 or not re.fullmatch('[a-f0-9]{64}', fields[0]) or fields[1] in sums:
            parser.error(f'Invalid or duplicate checksum in the {architecture} image')
        digest, name = fields
        if uploaded.get(name) != 'sha256:' + digest:
            parser.error(f'Missing or mismatched release asset: {name}')
        sums[name] = digest
    part_prefix = prefix + 'rootfs.qcow2.part'
    parts = sorted(name for name in uploaded if name.startswith(part_prefix))
    if (not parts or parts != [f'{part_prefix}{index:02d}' for index in range(len(parts))]
            or not {prefix + 'vmlinuz', prefix + 'initramfs.img', *parts}.issubset(sums)):
        parser.error(f'Incomplete {architecture} image in {release}')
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
if not targets:
    parser.error(f'No image assets in {release}')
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
