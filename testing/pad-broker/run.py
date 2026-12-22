#!/usr/bin/python3
"""Test of the Gamer pad broker, run as root inside the Gamer environment.

Usage: run.py <path of gamer-pad-broker> [--client-pad]

Stop the system broker first. The test checks udev permissions before starting its own broker.
The test makes its own source pad with uinput, so it needs no stream. With --client-pad it also
checks the pad of a connected Punktfunk client, which must be pressing A and B (the probe's
--pad-soak does this): the mapping applies to that pad, and a rumble effect played on the broker's
pad is accepted. Whether the rumble reached the client is read from the client's own log.
Prints one line per check and exits 1 when a check fails.
"""
import json
import os
import select
import signal
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path

import evdev
from evdev import UInput, ecodes, ff

BROKER_MARK = "gamer-pad-broker"
CONFIG = "/run/gamer/pad-test.json"
failures = []


def check(name, passed, detail=""):
    print(f"{'ok  ' if passed else 'FAIL'} {name} {detail}", flush=True)
    if not passed:
        failures.append(name)


def broker_devices():
    devices = [evdev.InputDevice(path) for path in sorted(evdev.list_devices())]
    return [device for device in devices if device.phys == BROKER_MARK]


def collect(devices, seconds):
    """Returns the (device name, code, value) of every key event the devices give in that time."""
    seen, end = [], time.time() + seconds
    while time.time() < end:
        ready, _, _ = select.select(devices, [], [], 0.05)
        for device in ready:
            seen += [(device.name, event.code, event.value, event.timestamp())
                     for event in device.read() if event.type == ecodes.EV_KEY]
    return seen


def write_mapping(broker, mapping):
    with open(CONFIG, "w") as config_file:
        json.dump(mapping, config_file)
    broker.send_signal(signal.SIGHUP)
    time.sleep(0.8)


def make_source():
    return UInput({ecodes.EV_KEY: [ecodes.BTN_SOUTH, ecodes.BTN_EAST, ecodes.BTN_MODE, ecodes.BTN_TR],
                   ecodes.EV_ABS: [(axis, evdev.AbsInfo(0, -32768, 32767, 0, 0, 0))
                                   for axis in (ecodes.ABS_X, ecodes.ABS_Y)] + [
                                       (ecodes.ABS_Z, evdev.AbsInfo(0, 0, 255, 0, 0, 0)),
                                       (ecodes.ABS_HAT0X, evdev.AbsInfo(0, -1, 1, 0, 0, 0))]},
                  name="Test source pad", vendor=0x045E, product=0x028E)


def press(source, *codes):
    for code in codes:
        source.write(ecodes.EV_KEY, code, 1)
        source.syn()
    time.sleep(0.02)
    for code in reversed(codes):
        source.write(ecodes.EV_KEY, code, 0)
        source.syn()


def main():
    broker_path, client_pad = sys.argv[1], "--client-pad" in sys.argv
    os.makedirs("/run/gamer", exist_ok=True)
    if os.path.exists(CONFIG):
        os.remove(CONFIG)
    marker = "/tmp/pad-broker-hotkey"
    if os.path.exists(marker):
        os.remove(marker)
    # A game can open either interface before the broker grabs the pad. Later chmod cannot revoke that handle.
    if broker_devices():
        sys.exit("Stop the system pad broker before running this test")
    with make_source() as early_pad:
        subprocess.run(["udevadm", "settle", "--timeout=5"], check=True)
        event = Path(early_pad.device.path)
        parent = Path("/sys/class/input") / event.name / "device"
        joysticks = [event.parent / child.name for child in parent.glob("js[0-9]*")]
        for node in [event, *joysticks]:
            hidden = subprocess.run(["sudo", "-u", "gamer", "test", "-r", node]).returncode == 1
            check("udev hides the source before the broker starts", node.exists() and hidden, str(node))
    if client_pad:
        for path in evdev.list_devices():
            with closing(evdev.InputDevice(path)) as device:
                if not device.name.startswith("Punktfunk DualSense "):
                    continue
                event = Path(path)
                if ecodes.BTN_GAMEPAD not in device.capabilities().get(ecodes.EV_KEY, []):
                    visible = subprocess.run(["sudo", "-u", "gamer", "test", "-r", event]).returncode == 0
                    check("the separate DualSense inputs remain readable", visible, device.name)
                    continue
                parent = (Path("/sys/class/input") / event.name / "device").resolve()
                raw = list((parent.parent.parent / "hidraw").glob("hidraw*"))
                check("the DualSense has a raw HID interface", bool(raw))
                nodes = [event, *(event.parent / child.name for child in parent.glob("js[0-9]*")),
                         *(Path("/dev") / child.name for child in raw)]
                for node in nodes:
                    hidden = subprocess.run(["sudo", "-u", "gamer", "test", "-r", node]).returncode == 1
                    check("udev hides the DualSense source before the broker starts", node.exists() and hidden, str(node))
    with UInput({ecodes.EV_KEY: [ecodes.BTN_TRIGGER]}, name="Test non-gamepad") as other:
        subprocess.run(["udevadm", "settle", "--timeout=5"], check=True)
        visible = subprocess.run(["sudo", "-u", "gamer", "test", "-r", other.device.path]).returncode == 0
        check("udev leaves other virtual input readable", visible)

    broker = subprocess.Popen([sys.executable, broker_path, "--config", CONFIG])
    try:
        source = make_source()
        time.sleep(1.5)
        outputs = broker_devices()
        keyboard = next(device for device in outputs if "keyboard" in device.name)
        test_pad = next(device for device in outputs if device.name == "Test source pad")
        check("the broker presents a pad for the source", True, test_pad.path)
        hidden = subprocess.run(["sudo", "-u", "gamer", "test", "-r", source.device.path]).returncode != 0
        check("the source pad is not readable by the gamer user", hidden)
        visible = subprocess.run(["sudo", "-u", "gamer", "test", "-r", test_pad.path]).returncode == 0
        check("the broker's pad is readable by the gamer user", visible)

        sent = time.time()
        press(source, ecodes.BTN_SOUTH)
        events = collect([test_pad, keyboard], 0.3)
        check("a button passes through unchanged",
              [event[1:3] for event in events] == [(ecodes.BTN_SOUTH, 1), (ecodes.BTN_SOUTH, 0)])
        if events:
            print(f"     the press arrived {1000 * (events[0][3] - sent):.2f} ms after it was written")

        monitor = subprocess.Popen(["udevadm", "monitor", "-u", "-s", "input"], stdout=subprocess.PIPE, text=True)
        time.sleep(0.5)
        write_mapping(broker, {"buttons": {"BTN_SOUTH": "BTN_EAST", "BTN_EAST": "KEY_F5"},
                               "modifier": "BTN_MODE",
                               "hotkeys": {"BTN_TR": {"keys": ["KEY_F1"], "run": ["/usr/bin/touch", marker]}}})
        monitor.terminate()
        udev_lines = [line for line in monitor.communicate()[0].splitlines() if " add " in line or " remove " in line]
        check("changing the mapping adds or removes no device", not udev_lines, str(udev_lines[:2]))

        press(source, ecodes.BTN_SOUTH)
        press(source, ecodes.BTN_EAST)
        events = [event[:3] for event in collect([test_pad, keyboard], 0.3)]
        check("a button maps to another button", (test_pad.name, ecodes.BTN_EAST, 1) in events
              and not any(event[1] == ecodes.BTN_SOUTH for event in events))
        check("a button maps to a key", (keyboard.name, ecodes.KEY_F5, 1) in events)

        press(source, ecodes.BTN_MODE, ecodes.BTN_TR)
        events = [event[:3] for event in collect([test_pad, keyboard], 0.4)]
        check("modifier and button press the hotkey's key", (keyboard.name, ecodes.KEY_F1, 1) in events)
        check("neither button of the hotkey reaches the game", not [e for e in events if e[0] == test_pad.name], str(events))
        owner = os.stat(marker).st_uid if os.path.exists(marker) else None
        check("the hotkey's command ran as the gamer user", owner == 1000, f"owner {owner}")

        press(source, ecodes.BTN_MODE)
        events = [event[1:3] for event in collect([test_pad], 0.3)]
        check("the modifier alone reaches the game as a press",
              events == [(ecodes.BTN_MODE, 1), (ecodes.BTN_MODE, 0)], str(events))

        source.write(ecodes.EV_ABS, ecodes.ABS_X, 16000)
        source.write(ecodes.EV_ABS, ecodes.ABS_Z, 192)
        source.write(ecodes.EV_ABS, ecodes.ABS_HAT0X, -1)
        source.syn()
        time.sleep(0.1)
        check("a partial stick and trigger press reach the game",
              test_pad.absinfo(ecodes.ABS_X).value == 16000 and test_pad.absinfo(ecodes.ABS_Z).value == 192)
        write_mapping(broker, {"axes": {"ABS_X": "ABS_Y", "ABS_Y": "ABS_X"}})
        check("a held stick moves to its new axis without another input event",
              test_pad.absinfo(ecodes.ABS_X).value == 0 and test_pad.absinfo(ecodes.ABS_Y).value == 16000)
        with make_source() as second:
            time.sleep(1.2)
            peer = next(device for device in broker_devices()
                        if device.name == test_pad.name and device.path != test_pad.path)
            second.write(ecodes.EV_ABS, ecodes.ABS_X, -12000)
            second.syn()
            source.write(ecodes.EV_KEY, ecodes.BTN_TR, 1)
            source.syn()
            time.sleep(0.1)
            check("identical pads have independent analog input",
                  test_pad.absinfo(ecodes.ABS_Y).value == 16000 and peer.absinfo(ecodes.ABS_Y).value == -12000)
            source.close()
            events = [event[1:3] for event in collect([test_pad], 1.0)]
            check("disconnect centers only the departing pad",
                  all(test_pad.absinfo(axis).value == 0 for axis in
                      (ecodes.ABS_X, ecodes.ABS_Y, ecodes.ABS_Z, ecodes.ABS_HAT0X))
                  and peer.absinfo(ecodes.ABS_Y).value == -12000)
            peer.close()
        check("a held button is released when the source goes away", events[-1:] == [(ecodes.BTN_TR, 0)], str(events))
        source = make_source()
        time.sleep(1.2)
        press(source, ecodes.BTN_TR)
        events = [event[1:3] for event in collect([test_pad], 0.3)]
        check("a source that comes back feeds the same pad", (ecodes.BTN_TR, 1) in events)
        check("reconnecting does not create a third pad", len([d for d in broker_devices() if d.name == "Test source pad"]) == 2)

        if client_pad:
            write_mapping(broker, {"buttons": {"BTN_SOUTH": "BTN_EAST", "BTN_EAST": "KEY_F5"}})
            client = next((device for device in broker_devices() if device.name != test_pad.name
                           and ecodes.BTN_GAMEPAD in device.capabilities().get(ecodes.EV_KEY, [])), None)
            check("the broker presents a pad for the client's pad", client is not None)
            if client:
                codes = {event[1] for event in collect([client, keyboard], 4)}
                check("the client's A arrives as B and its B as F5",
                      ecodes.BTN_EAST in codes and ecodes.KEY_F5 in codes and ecodes.BTN_SOUTH not in codes, str(codes))
                effect = ff.Effect(ecodes.FF_RUMBLE, -1, 0, ff.Trigger(0, 0), ff.Replay(1000, 0),
                                   ff.EffectType(ff_rumble_effect=ff.Rumble(strong_magnitude=0xC000, weak_magnitude=0x4000)))
                try:
                    effect_id = client.upload_effect(effect)
                    client.write(ecodes.EV_FF, effect_id, 1)
                    time.sleep(1.2)
                    client.erase_effect(effect_id)
                    check("a rumble effect is accepted on the broker's pad", True)
                except OSError as error:
                    check("a rumble effect is accepted on the broker's pad", False, str(error))
        source.close()
    finally:
        broker.terminate()
        broker.wait()
    print(f"{len(failures)} failed")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
