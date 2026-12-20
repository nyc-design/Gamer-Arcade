"""Exercise the boot-time encoder setting without writing to the host's /run."""

from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest


SYSTEMD = Path(__file__).resolve().parents[2] / 'image/rootfs/etc/systemd'


class EncoderTests(unittest.TestCase):
    def test_only_windows_guest_collects_before_the_next_picture(self):
        state = (SYSTEMD / 'system/gamer-state.service').read_text().splitlines()
        service = (SYSTEMD / 'user/punktfunk-host.service.d/gamer.conf').read_text().splitlines()
        self.assertIn('Before=user@1000.service', state)
        self.assertIn('Environment=PUNKTFUNK_GAMESTREAM=1', service)
        self.assertIn('EnvironmentFile=-/run/gamer-encoder.env', service)
        command, = (line for line in state if line.startswith('ExecStart=') and '/run/gamer-encoder.env' in line)
        shell, flag, script = shlex.split(command.removeprefix('ExecStart='))
        for architecture, container, enabled in [('x86-64', False, True), ('x86-64', True, False), ('arm64', False, False)]:
            with self.subTest(architecture=architecture, container=container), tempfile.TemporaryDirectory() as folder:
                output = Path(folder) / 'encoder.env'
                trial = script.replace('%a', architecture).replace('/run/gamer-encoder.env', shlex.quote(str(output)))
                trial = trial.replace('systemd-detect-virt --quiet --container', 'true' if container else 'false')
                subprocess.run([shell, flag, trial], check=True)
                if enabled:
                    self.assertEqual(output.read_text(), 'PUNKTFUNK_IDD_ADAPTIVE=0\n')
                else:
                    self.assertFalse(output.exists())
