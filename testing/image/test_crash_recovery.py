"""Check the guest's crash policy without changing the host's systemd settings."""

import configparser
from pathlib import Path
import shutil
import subprocess
import unittest

ROOTFS = Path(__file__).resolve().parents[2] / 'image/rootfs'


@unittest.skipUnless(shutil.which('systemd-analyze'), 'requires systemd-analyze')
class CrashRecoveryTests(unittest.TestCase):
    def test_systemd_disables_both_core_storage_and_processing(self):
        settings = configparser.ConfigParser(strict=False)
        settings.read_string(subprocess.check_output(
            ['systemd-analyze', f'--root={ROOTFS}', 'cat-config', 'systemd/coredump.conf'], text=True))
        self.assertEqual(settings['Coredump']['Storage'], 'none')
        self.assertEqual(settings['Coredump']['ProcessSizeMax'], '0')
