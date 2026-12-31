"""PodHardware itself, with fake modules in place of the CircuitPython libraries."""
import os
import re
import sys
import unittest
from types import SimpleNamespace as Fake
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim
import hardware
import pod
import protocol
import settings


class Libraries:
    """The controller with a USB cable. register: works, missing (address refused) or no_module."""

    def __init__(self, computer=False, charging=False, vbus=False, register="works", charge_pin=True):
        self.computer, self.charging, self.vbus = computer, charging, vbus
        self.transfers = 0
        self.sent = []
        libraries = self

        class Runtime:
            usb_connected = property(lambda _: libraries.computer)

        class Pin:
            value = property(lambda _: not libraries.charging)      # low while charging

            def __init__(self, _pin):
                pass

            def switch_to_input(self, pull):
                pass

        class AddressRange:
            def __init__(self, start, length):
                if register == "missing":
                    raise ValueError("address not permitted")
                assert (start, length) == (0x40000438, 4)

            def __getitem__(self, part):
                if register == "fails_later":
                    raise RuntimeError
                return bytes([2 | libraries.vbus, 0, 0, 0])[part]

        class I2C:
            def __init__(self, scl, sda, frequency):
                assert (scl, sda) == ("pin D5", "pin D4")

            def try_lock(self):
                return True

            def unlock(self):
                pass

            def writeto_then_readfrom(self, address, out, data):
                libraries.transfers += 1
                value = pod.DEVICE_ID if out[0] == pod.REG_ID else 30 * 128
                data[0], data[1] = value >> 8, value & 0xFF

        pins = {"D4": "pin D4", "D5": "pin D5"}
        if charge_pin:
            pins["CHARGE_STATUS"] = "pin charge"
        self.modules = {
            "_bleio": Fake(adapter=Fake(stop_advertising=lambda: None,
                                        start_advertising=lambda data, **_: self.sent.append(data))),
            "board": Fake(**pins), "busio": Fake(I2C=I2C),
            "digitalio": Fake(DigitalInOut=Pin, Pull=Fake(UP=1)),
            "microcontroller": Fake(watchdog=Fake(feed=lambda: None), cpu=Fake(uid=b"\x01\x02\xa1\xb2")),
            "podboard": settings.spec, "supervisor": Fake(runtime=Runtime()),
            "watchdog": Fake(WatchDogMode=Fake(RESET=1)),
            "memorymap": None if register == "no_module" else Fake(AddressRange=AddressRange)}

    def hardware(self):
        with mock.patch.dict(sys.modules, self.modules), mock.patch("builtins.print"):
            return hardware.PodHardware()


class UsbTest(unittest.TestCase):
    def packet(self, libraries):
        """What the real pod logic sends with this hardware after half a minute."""
        clock = sim.Clock()
        device = pod.Pod(libraries.hardware(), clock.ms, settings.defaults(), pod.calibration(sim.CALIBRATION), 1)
        for _ in range(30):
            device.step()
            clock.now += 1
        return protocol.decode(libraries.sent[-1][7:])

    def check_silent(self, libraries, charging, fault):
        p = self.packet(libraries)
        self.assertEqual((charging, fault, None), (p["charging"], p["fault"], p["foot"]))
        self.assertEqual(0, libraries.transfers)

    def test_a22_no_cable_measures(self):
        for charge_pin in (True, False):
            libraries = Libraries(charge_pin=charge_pin)
            self.assertIs(False, libraries.hardware().usb_present())
            p = self.packet(libraries)
            self.assertEqual((False, None, 30.0), (p["charging"], p["fault"], p["foot"]))
            self.assertGreater(libraries.transfers, 0)

    def test_a22_each_sign_of_usb_alone_stops_the_measurement(self):
        self.check_silent(Libraries(computer=True), True, None)
        self.check_silent(Libraries(charging=True), True, None)                     # plain charger, charging
        self.check_silent(Libraries(vbus=True), True, None)                         # plain charger, battery full
        self.check_silent(Libraries(vbus=True, charge_pin=False), True, None)

    def test_a22_unreadable_vbus_register_is_never_taken_as_unplugged(self):
        for register in ("missing", "no_module", "fails_later"):
            self.check_silent(Libraries(computer=True, vbus=True, register=register), True, None)
            self.check_silent(Libraries(charging=True, vbus=True, register=register), True, None)
            for charge_pin in (True, False):                                        # charger with full battery
                libraries = Libraries(vbus=True, register=register, charge_pin=charge_pin)
                with self.assertRaises(Exception):
                    libraries.hardware().usb_present()
                self.check_silent(libraries, False, "usb_unknown")

    def test_a22_battery_becoming_full_does_not_start_the_measurement(self):
        libraries = Libraries(charging=True, vbus=True, register="missing")
        clock = sim.Clock()
        device = pod.Pod(libraries.hardware(), clock.ms, settings.defaults(), pod.calibration(sim.CALIBRATION), 1)
        device.step()
        self.assertTrue(protocol.decode(libraries.sent[-1][7:])["charging"])
        libraries.charging = False
        clock.now += 10
        device.step()
        self.assertEqual("usb_unknown", protocol.decode(libraries.sent[-1][7:])["fault"])
        self.assertEqual(0, libraries.transfers)


class BootloaderTest(unittest.TestCase):
    def test_command_without_button(self):
        """The line in the script and the README selects the bootloader first and restarts afterwards."""
        folder = os.path.dirname(sim.HERE)
        with open(os.path.join(folder, "restart_pod.sh"), encoding="utf-8") as file:
            command = re.search("^command='(.*)'$", file.read(), re.M).group(1)
        with open(os.path.join(folder, "README.md"), encoding="utf-8") as file:
            self.assertIn(command, file.read())
        calls = []
        controller = Fake(RunMode=Fake(UF2="uf2"), on_next_reset=calls.append, reset=lambda: calls.append("reset"))
        with mock.patch.dict(sys.modules, {"microcontroller": controller}):
            exec(command, {})
        self.assertEqual(["uf2", "reset"], calls)


if __name__ == "__main__":
    unittest.main()
