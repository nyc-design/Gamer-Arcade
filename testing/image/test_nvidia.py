"""Test the headless NVIDIA adapter without loading a host driver or creating devices."""

import json
import stat
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from hosts.linux import nvidia


class NvidiaAdapterTests(unittest.TestCase):
    def setUp(self):
        self.version = '580.196.07'
        self.vendor_files = {nvidia.LIBRARY / f'libnvidia-{name}.so.{self.version}' for name in nvidia.COMPONENTS}
        self.links = {}
        self.contents = {Path('/sys/module/nvidia/version'): self.version}
        for manifest, prefix in [(nvidia.EGL, 'libEGL_nvidia'), (nvidia.VULKAN, 'libGLX_nvidia')]:
            soname = nvidia.LIBRARY / (prefix + '.so.0')
            target = nvidia.LIBRARY / (prefix + '.so.' + self.version)
            self.vendor_files.update([manifest, target, soname])
            self.links[soname] = target
            self.contents[manifest] = json.dumps({'ICD': {'library_path': soname.name}})
        self.enterContext(patch.object(Path, 'stat', return_value=SimpleNamespace(st_uid=0, st_mode=stat.S_IFREG | 0o644)))
        self.enterContext(patch.object(Path, 'resolve', lambda path, strict: self.links.get(path, path)))
        self.enterContext(patch.object(Path, 'read_text', lambda path: self.contents[path]))

    def test_only_vendor_files_and_selected_nodes_are_mounted(self):
        inventory = '\n'.join(map(str, self.vendor_files | {nvidia.LIBRARY / 'libc.so.6', nvidia.LIBRARY / 'libGL.so.1'}))
        with (patch.object(nvidia.subprocess, 'check_output', return_value=inventory) as query,
              patch.object(nvidia, 'device_nodes', return_value=[Path('/dev/nvidia1')])):
            arguments = nvidia.arguments()
        self.assertEqual(query.call_args.args[0][-1], 'libnvidia-gl-580-server:amd64')
        self.assertIn('/dev/nvidia1', arguments)
        self.assertNotIn('/dev/nvidia0', arguments)
        self.assertNotIn(str(nvidia.LIBRARY), arguments)
        for index, flag in enumerate(arguments):
            if flag == '--ro-bind':
                self.assertIn(Path(arguments[index + 1]), self.vendor_files)
                self.assertEqual(Path(arguments[index + 2]).parent, nvidia.RUNTIME)
            if flag == '--setenv':
                self.assertTrue(Path(arguments[index + 2]).is_relative_to(nvidia.RUNTIME))
        self.assertIn(str(nvidia.RUNTIME / 'libGLX_nvidia.so.0'), arguments)
        self.assertIn(str(nvidia.RUNTIME / '10_nvidia.json'), arguments)
        self.assertIn('--remount-ro', arguments)

    def test_wrong_version_missing_ownership_and_escaped_symlinks_are_rejected(self):
        with self.assertRaises(ValueError):
            nvidia.driver_files('580.111.01', self.vendor_files)
        with self.assertRaises(ValueError):
            nvidia.driver_files(self.version, self.vendor_files - {nvidia.EGL})
        for target in ('/tmp/libGLX_nvidia.so.580.196.07', str(nvidia.LIBRARY / 'libGLX_nvidia.so.580.111.01')):
            self.links[nvidia.LIBRARY / 'libGLX_nvidia.so.0'] = Path(target)
            with self.assertRaises(ValueError):
                nvidia.driver_files(self.version, self.vendor_files)

    def test_foreign_manifest_and_writable_files_are_rejected(self):
        self.contents[nvidia.EGL] = '{"ICD":{"library_path":"/tmp/vendor.so"}}'
        with self.assertRaisesRegex(ValueError, 'Unexpected NVIDIA'):
            nvidia.driver_files(self.version, self.vendor_files)
        with patch.object(Path, 'stat', return_value=SimpleNamespace(st_uid=0, st_mode=stat.S_IFREG | 0o666)):
            with self.assertRaisesRegex(ValueError, 'Untrusted'):
                nvidia.driver_files(self.version, self.vendor_files)

    def test_device_selection_uses_the_matching_pci_address(self):
        card = Path('/proc/driver/nvidia/gpus/0000:00:05.0/information')
        self.contents[card] = 'Device Minor:       1\n'
        devices = [Path('/sys/class/drm/renderD128'), Path('/sys/class/drm/renderD129')]
        with (patch.object(Path, 'glob', side_effect=[[card], devices]),
              patch.object(Path, 'exists', return_value=False), patch.object(Path, 'is_char_device', return_value=True),
              patch.object(Path, 'resolve', lambda path, strict=False: card.parent if path == devices[1] / 'device' else path)):
            self.assertEqual(nvidia.device_nodes(), [Path('/dev/nvidiactl'), Path('/dev/nvidia1'), Path('/dev/dri/renderD129')])

    def test_multiple_gpus_do_not_expose_every_device(self):
        with patch.object(Path, 'glob', return_value=[Path('first'), Path('second')]):
            with self.assertRaisesRegex(ValueError, 'single dedicated'):
                nvidia.device_nodes()
