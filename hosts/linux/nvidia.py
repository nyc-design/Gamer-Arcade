"""Print NUL-separated bubblewrap arguments for one Ubuntu NVIDIA GPU in a headless image."""

import json
import re
import stat
import subprocess
import sys
from pathlib import Path

LIBRARY = Path('/usr/lib/x86_64-linux-gnu')
VULKAN = Path('/usr/share/vulkan/icd.d/nvidia_icd.json')
EGL = Path('/usr/share/glvnd/egl_vendor.d/10_nvidia.json')
RUNTIME = Path('/run/gamer/host-gpu')
COMPONENTS = ('eglcore', 'glcore', 'glsi', 'glvkspirv', 'gpucomp', 'rtcore', 'tls')


# IMPLEMENTED: driver_files
def driver_files(version, package_files):
    """Select the NVIDIA files matching the loaded version from the installed package_files."""
    # Accept only driver components from the matching Ubuntu graphics package and trusted library directory.
    if not re.fullmatch(r'\d{3,4}\.\d+\.\d+', version):
        raise ValueError('Invalid NVIDIA driver version')
    names = [f'libnvidia-{component}.so.{version}' for component in COMPONENTS]
    names.extend([f'libGLX_nvidia.so.{version}', f'libEGL_nvidia.so.{version}'])
    files = {name: LIBRARY / name for name in names}
    for path in [*files.values(), EGL, VULKAN]:
        if path not in package_files or path.resolve(strict=True) != path or not path.is_file():
            raise ValueError(f'Expected a regular NVIDIA package file at {path}')
        for entry in (path, *path.parents):
            metadata = entry.stat()
            if metadata.st_uid != 0 or metadata.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
                raise ValueError(f'Untrusted NVIDIA driver path: {entry}')

    # Resolve each vendor soname to a package file that matches the kernel module version.
    for name in ('libGLX_nvidia.so', 'libEGL_nvidia.so'):
        soname = LIBRARY / (name + '.0')
        target = files[f'{name}.{version}']
        if soname not in package_files or soname.resolve(strict=True) != target:
            raise ValueError(f'{soname} does not match the loaded NVIDIA driver')
        files[soname.name] = target

    # Check the EGL and Vulkan manifests before exposing them to the image loaders.
    for path, library in [(EGL, 'libEGL_nvidia.so.0'), (VULKAN, 'libGLX_nvidia.so.0')]:
        manifest = json.loads(path.read_text())
        if manifest.get('ICD', {}).get('library_path') != library:
            raise ValueError(f'Unexpected NVIDIA driver in {path}')
        files[path.name] = path
    return files


# IMPLEMENTED: device_nodes
def device_nodes():
    """Return the character devices for one dedicated GPU without exposing other graphics devices."""
    # Identify the only NVIDIA GPU and match its PCI address to the DRM render node.
    cards = list(Path('/proc/driver/nvidia/gpus').glob('*/information'))
    if len(cards) != 1:
        raise ValueError('A single dedicated NVIDIA GPU is required')
    card = cards[0]
    minor = re.search(r'^Device Minor:\s*(\d+)\s*$', card.read_text(), re.MULTILINE)
    if not minor:
        raise ValueError('NVIDIA did not report a GPU device number')
    nodes = [Path('/dev/nvidiactl'), Path('/dev/nvidia' + minor[1])]
    for node in (Path('/dev/nvidia-modeset'), Path('/dev/nvidia-uvm')):
        if node.exists():
            nodes.append(node)
    for render in Path('/sys/class/drm').glob('renderD[0-9]*'):
        if (render / 'device').resolve().name == card.parent.name:
            nodes.append(Path('/dev/dri') / render.name)

    # Reject missing control or GPU devices before launching the image.
    for node in nodes:
        if not node.is_char_device() or node.resolve(strict=True) != node:
            raise ValueError(f'Invalid NVIDIA device: {node}')
    return nodes


# IMPLEMENTED: arguments
def arguments():
    """Return bubblewrap arguments for the installed NVIDIA kernel driver and its matching userspace."""
    # Locate the graphics package for the loaded driver without trusting a session search path.
    version = Path('/sys/module/nvidia/version').read_text().strip()
    branch = version.partition('.')[0]
    if not branch.isdecimal():
        raise ValueError('Invalid NVIDIA driver branch')
    package = f'libnvidia-gl-{branch}-server:amd64'
    inventory = subprocess.check_output(['/usr/bin/dpkg-query', '-L', package], text=True, env={'LC_ALL': 'C'})
    files = driver_files(version, set(map(Path, inventory.splitlines())))

    # Bind only the selected devices and read-only vendor files beneath the image's private runtime directory.
    options = ['--tmpfs', str(RUNTIME)]
    for node in device_nodes():
        options.extend(['--dev-bind', str(node), str(node)])
    for name, source in files.items():
        options.extend(['--ro-bind', str(source), str(RUNTIME / name)])

    # Restrict driver discovery to the selected vendor for this process and its children.
    options.extend(['--remount-ro', str(RUNTIME), '--setenv', 'LD_LIBRARY_PATH', str(RUNTIME),
                    '--setenv', 'VK_DRIVER_FILES', str(RUNTIME / VULKAN.name),
                    '--setenv', '__EGL_VENDOR_LIBRARY_FILENAMES', str(RUNTIME / EGL.name)])
    return options


if __name__ == '__main__':
    try:
        sys.stdout.write('\0'.join(arguments()) + '\0')
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(f'NVIDIA preflight failed: {error}')
