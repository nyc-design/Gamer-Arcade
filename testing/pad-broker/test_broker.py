"""Exercise the real evdev event and effect types without opening host input devices."""

import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

import evdev
from evdev import ecodes, ff

BROKER = Path(__file__).resolve().parents[2] / 'image/rootfs/usr/lib/gamer/gamer-pad-broker'


class ControllerTests(unittest.TestCase):
    def setUp(self):
        config = Path(self.enterContext(tempfile.TemporaryDirectory())) / 'pad.json'
        module = runpy.run_path(str(BROKER))
        self.enterContext(patch('os.chmod'))
        self.enterContext(patch('subprocess.run'))
        self.enterContext(patch('builtins.print'))
        devices = Mock()
        devices.from_device.side_effect = lambda source, **options: Mock()
        self.enterContext(patch.dict(module['Broker'].__init__.__globals__, UInput=devices))
        self.broker = module['Broker'](config, 'gamer')
        self.broker.selector.close()
        self.broker.selector = Mock()
        self.config = config

    def connect(self, serial='', stick=0):
        source = Mock(uniq=serial)
        source.name = 'Gamepad'
        source.info = evdev.DeviceInfo(3, 1, 2, 1)
        axes = {ecodes.ABS_X: evdev.AbsInfo(stick, -32768, 32767, 0, 0, 0),
                ecodes.ABS_Y: evdev.AbsInfo(0, -32768, 32767, 0, 0, 0),
                ecodes.ABS_RX: evdev.AbsInfo(128, 0, 255, 0, 0, 0),
                ecodes.ABS_Z: evdev.AbsInfo(0, 0, 255, 0, 0, 0),
                ecodes.ABS_HAT0X: evdev.AbsInfo(0, -1, 1, 0, 0, 0)}
        source.capabilities.return_value = {ecodes.EV_ABS: list(axes.items())}
        source.absinfo.side_effect = axes.__getitem__
        self.broker.attach(source)
        return next(pad for pad in self.broker.pads if pad.source is source)

    def test_disconnect_releases_sticks_trigger_and_hat_only_on_departing_pad(self):
        first = self.connect()
        second = self.connect()
        first.output.reset_mock()
        second.output.reset_mock()
        self.broker.detach(first)
        for axis, neutral in [(ecodes.ABS_X, 0), (ecodes.ABS_RX, 128), (ecodes.ABS_Z, 0), (ecodes.ABS_HAT0X, 0)]:
            first.output.write.assert_any_call(ecodes.EV_ABS, axis, neutral)
        second.output.write.assert_not_called()
        self.assertIs(first, self.connect(stick=1234))
        first.output.write.assert_any_call(ecodes.EV_ABS, ecodes.ABS_X, 1234)

    def test_remapping_a_held_axis_updates_both_targets_in_one_report(self):
        pad = self.connect(stick=16000)
        pad.output.reset_mock()
        self.config.write_text('{"axes":{"ABS_X":"ABS_Y","ABS_Y":"ABS_X"}}')
        self.broker.reload()
        pad.output.write.assert_any_call(ecodes.EV_ABS, ecodes.ABS_X, 0)
        pad.output.write.assert_any_call(ecodes.EV_ABS, ecodes.ABS_Y, 16000)
        pad.output.syn.assert_called_once_with()
        pad.source.read.return_value = [evdev.InputEvent(0, 0, ecodes.EV_ABS, ecodes.ABS_X, -3200)]
        self.broker.from_source(pad)
        pad.output.write.assert_called_with(ecodes.EV_ABS, ecodes.ABS_Y, -3200)

    def test_source_disappears_during_reload(self):
        pad = self.connect(stick=16000)
        pad.output.reset_mock()
        pad.source.absinfo.side_effect = OSError('disconnected')
        self.broker.reload()
        self.assertIsNone(pad.source)
        pad.output.write.assert_any_call(ecodes.EV_ABS, ecodes.ABS_X, 0)
        self.assertIs(pad, self.connect())

    def test_reverse_reconnect_uses_the_controller_identifier(self):
        first, second = self.connect('first'), self.connect('second')
        self.broker.detach(first)
        self.broker.detach(second)
        self.assertIs(second, self.connect('second'))
        self.assertIs(first, self.connect('first'))

    def test_shared_keyboard_target_stays_down_until_the_last_release(self):
        self.config.write_text('{"buttons":{"BTN_SOUTH":"KEY_F5"}}')
        self.broker.reload()
        first, second = self.connect(), self.connect()
        for pad in (first, second):
            self.broker.button(pad, ecodes.BTN_SOUTH, 1)
        self.broker.act([ecodes.KEY_F5], None)
        self.broker.detach(first)
        keyboard = self.broker.keyboard
        keyboard.write.assert_called_once_with(ecodes.EV_KEY, ecodes.KEY_F5, 1)
        self.broker.button(second, ecodes.BTN_SOUTH, 0)
        keyboard.write.assert_called_with(ecodes.EV_KEY, ecodes.KEY_F5, 0)

    def test_modifier_does_not_swallow_release_of_a_held_button(self):
        self.config.write_text('{"modifier":"BTN_MODE","hotkeys":{"BTN_TR":{"keys":["KEY_F1"]}}}')
        self.broker.reload()
        pad = self.connect()
        pad.output.reset_mock()
        self.broker.button(pad, ecodes.BTN_TR, 1)
        self.broker.button(pad, ecodes.BTN_MODE, 1)
        self.broker.button(pad, ecodes.BTN_TR, 0)
        self.assertEqual(pad.output.write.call_args_list, [call(ecodes.EV_KEY, ecodes.BTN_TR, value)
                                                          for value in (1, 0)])
        self.broker.keyboard.write.assert_not_called()

    def test_rumble_survives_reconnect_without_replaying_a_stale_command(self):
        pad = self.connect()
        upload = ff.UInputUpload()
        upload.effect = ff.Effect(ecodes.FF_RUMBLE, 2, 0, ff.Trigger(0, 0), ff.Replay(200, 0),
                                  ff.EffectType(ff_rumble_effect=ff.Rumble(500, 100)))
        pad.output.begin_upload.return_value = upload
        pad.source.upload_effect.return_value = 8
        pad.output.read.return_value = [evdev.InputEvent(0, 0, ecodes.EV_UINPUT, ecodes.UI_FF_UPLOAD, 0)]
        self.broker.from_game(pad)
        self.assertEqual(upload.retval, 0)
        upload.effect.u.ff_rumble_effect.strong_magnitude = 0
        self.broker.detach(pad)
        self.assertIs(pad, self.connect())
        pad.source.write.assert_not_called()
        pad.output.read.return_value = [evdev.InputEvent(0, 0, ecodes.EV_FF, 2, 0)]
        self.broker.from_game(pad)
        pad.source.upload_effect.assert_not_called()
        pad.source.upload_effect.side_effect = [OSError('not ready'), 4]
        pad.output.read.return_value = [evdev.InputEvent(0, 0, ecodes.EV_FF, 2, 1)]
        self.broker.from_game(pad)
        pad.source.write.assert_not_called()
        self.broker.from_game(pad)
        pad.source.write.assert_called_once_with(ecodes.EV_FF, 4, 1)
        restored = pad.source.upload_effect.call_args.args[0]
        self.assertEqual(restored.u.ff_rumble_effect.strong_magnitude, 500)
        pad.output.begin_erase.return_value = ff.UInputErase(effect_id=2)
        pad.output.read.return_value = [evdev.InputEvent(0, 0, ecodes.EV_UINPUT, ecodes.UI_FF_ERASE, 0)]
        self.broker.from_game(pad)
        pad.source.erase_effect.assert_called_once_with(4)
        self.broker.detach(pad)
        self.connect()
        pad.output.read.return_value = [evdev.InputEvent(0, 0, ecodes.EV_FF, 2, 1)]
        self.broker.from_game(pad)
        pad.source.upload_effect.assert_not_called()
        pad.source.write.assert_not_called()
