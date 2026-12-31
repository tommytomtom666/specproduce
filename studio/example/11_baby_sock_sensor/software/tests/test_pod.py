import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim
import calibrate
import contact
import pod
import protocol
import settings


class PodTest(unittest.TestCase):
    def setUp(self):
        self.world = sim.World()
        self.addCleanup(self.world.close)
        self.device = self.world.device

    def test_a01_advertisement_contains_the_complete_reading(self):
        self.world.run(12)          # samples at 0 and 10 s, advertisements every 2 s
        data, interval, power = self.device.sent[-1]
        self.assertEqual(31, len(data))
        self.assertEqual((2.0, 0), (interval, power))
        p = self.device.last()
        self.assertEqual((30.0, 18.0, 31.2), (p["inner"], p["outer"], p["foot"]))
        self.assertEqual((6, 2), (p["seq"], p["sample_seq"]))
        self.assertEqual((100, 0), (p["uptime_ds"], p["age_ds"]))
        self.assertEqual((None, False, "warming_up", 0.2),
                         (p["fault"], p["charging"], p["contact"], p["error_c"]))
        self.world.run(5)
        p = self.device.last()
        self.assertEqual((160, 60, 2), (p["uptime_ds"], p["age_ds"], p["sample_seq"]))

    def test_a01_contact_state_changes_with_time_and_jump(self):
        self.world.foot(31)
        self.world.run(15 * 60)
        self.assertEqual("warming_up", self.device.last()["contact"])
        self.world.run(2)
        self.assertEqual("settled", self.device.last()["contact"])
        self.world.foot(26)
        self.world.run(12)
        self.assertEqual("contact_uncertain", self.device.last()["contact"])

    def test_a27_pod_reports_a_slow_removal(self):
        for constant in (100, 250, 700):
            world = sim.World()
            self.addCleanup(world.close)
            world.settle(32)
            seen = set()
            world.take_off(constant, 20, 900, lambda: seen.add(world.device.last()["contact"]))
            self.assertIn("contact_uncertain", seen, constant)

    def test_a22_no_measurement_and_no_reading_while_usb_is_present(self):
        self.world.settle(31)
        self.device.usb = True
        reads, sent = self.device.reads, len(self.device.sent)
        self.world.run(120)
        self.assertEqual(reads, self.device.reads)
        packets = [protocol.decode(d[0][7:]) for d in self.device.sent[sent:]]
        self.assertGreaterEqual(len(packets), 59)
        for p in packets:
            self.assertTrue(p["charging"])
            self.assertEqual((None, None, None), (p["inner"], p["outer"], p["foot"]))
        self.assertEqual("Charging / not measuring", self.world.view["title"])
        self.assertEqual("–", self.world.view["value"])
        self.device.usb = False
        self.world.run(3)
        self.assertGreater(self.device.reads, reads)
        self.assertEqual("warming_up", self.device.last()["contact"])
        self.assertEqual("off_foot", self.world.state["name"])     # fitting must be confirmed again

    def test_a22_unknown_usb_state_does_not_measure(self):
        self.device.usb = None
        self.world.run(30)
        self.assertEqual(0, self.device.reads)
        self.assertEqual("usb_unknown", self.device.last()["fault"])

    def check_fault(self, fault):
        self.world.run(12)
        p = self.device.last()
        self.assertEqual((fault, None), (p["fault"], p["foot"]))
        self.assertEqual("sensor_fault", self.world.state["name"])

    def test_a29_timeout_of_each_sensor(self):
        for address in (pod.INNER, pod.OUTER):
            self.device.broken = {address}
            self.check_fault("communication")
        self.device.broken = set()
        self.world.run(12)
        self.assertIsNone(self.device.last()["fault"])

    def test_a29_invalid_data(self):
        self.device.words = {pod.INNER: 0x8000}       # content before the first conversion
        self.check_fault("range")
        self.device.words = {}
        self.device.device_id = 0xFFFF
        self.check_fault("communication")

    def test_a29_range_limits(self):
        for value, fault in ((5.0, None), (4.99, "range"), (45.0, None), (45.01, "range")):
            self.device.celsius = {pod.INNER: value, pod.OUTER: value}
            self.world.run(12)
            self.assertEqual(fault, self.device.last()["fault"], value)
        self.device.celsius = {pod.INNER: 30.0, pod.OUTER: 46.0}
        self.check_fault("range")

    def test_single_disturbed_transfer_is_repeated(self):
        original, failed = self.device.read_word, []

        def once(address, register):
            if not failed:
                failed.append(1)
                raise OSError
            return original(address, register)
        self.device.read_word = once
        self.world.run(3)
        self.assertIsNone(self.device.last()["fault"])

    def test_unvalidated_calibration_is_a_fault_with_raw_values(self):
        good = sim.CALIBRATION
        self.assertEqual((0.1, 0.0, 0.2), pod.calibration(good))
        self.assertIsNotNone(pod.calibration(dict(good, max_error_c=0.3)))
        for bad in (None, {}, [], dict(good, validated=False), dict(good, validated="true"), dict(good, gain="x"),
                    dict(good, max_error_c=0.31), dict(good, gain=float("nan")), dict(good, offset_c=9)):
            self.assertIsNone(pod.calibration(bad), bad)
        world = sim.World(calibration=None)
        self.addCleanup(world.close)
        world.run(3)
        p = world.device.last()
        self.assertEqual(("uncalibrated", 30.0, 18.0, None), (p["fault"], p["inner"], p["outer"], p["foot"]))

    def test_watchdog_is_not_fed_without_radio(self):
        self.world.run(5)
        fed = self.device.fed
        self.assertGreater(fed, 0)
        self.device.radio_broken = True
        self.world.run(60)
        self.assertEqual(fed, self.device.fed)

    def test_pod_settings_are_used(self):
        self.world.values.update(sample_interval_s=60.0, ble_advertising_interval_s=10.0, ble_tx_power_dbm=-5.0)
        self.world.power_on()
        self.world.run(61)
        self.assertEqual((10.0, -8), self.device.sent[-1][1:])
        self.assertEqual((7, 2), (self.device.last()["seq"], self.device.last()["sample_seq"]))

    def test_power_steps(self):
        self.assertEqual([-20, -8, 0, 0, 4], [pod.tx_step(x) for x in (-20, -4.1, 0, 1.9, 4)])


class ProtocolTest(unittest.TestCase):
    PACKET = {"pod": 1, "boot": 2, "seq": 3, "sample_seq": 4, "uptime_ds": 50, "age_ds": 6, "contact": "settled",
              "charging": False, "fault": None, "inner": 30.0, "outer": 18.0, "foot": 31.2, "error_c": 0.3}

    def test_round_trip_and_every_flipped_bit(self):
        data = protocol.encode(self.PACKET)
        self.assertEqual(self.PACKET, protocol.decode(data))
        for bit in range(len(data) * 8):
            broken = bytearray(data)
            broken[bit // 8] ^= 1 << bit % 8
            with self.assertRaises(ValueError):
                protocol.decode(bytes(broken))

    def test_contradictory_packets(self):
        for change in ({"charging": True}, {"fault": "range"}, {"foot": None}, {"inner": None}, {"foot": 60.0},
                       {"age_ds": None}):
            with self.assertRaises(ValueError, msg=change):
                protocol.decode(protocol.encode(dict(self.PACKET, **change)))
        for data in (b"", b"\x53", bytes(24), bytes(100)):
            with self.assertRaises(ValueError):
                protocol.decode(data)


class ContactTest(unittest.TestCase):
    def test_limit_and_window(self):
        watch = contact.StepWatch(3.0, 60)
        self.assertIsNone(watch.add(0, 30))
        self.assertIsNone(watch.add(60, 27))                      # exactly the limit
        watch.clear()
        watch.add(0, 30)
        self.assertEqual(contact.UNSTABLE, watch.add(60, 26.99))
        watch.clear()
        for i in range(20):                                       # 3 °C in 75 s is slow enough for a rise
            self.assertIsNone(watch.add(i * 10, 20 + i * 0.4))

    def test_fall_within_ten_minutes(self):
        watch = contact.StepWatch(3.0, 60)
        for i in range(60):
            self.assertIsNone(watch.add(i * 10, 30 - i * 0.05))
        self.assertIsNone(watch.add(600, 27))                     # exactly the limit
        watch.clear()
        for i in range(60):
            self.assertIsNone(watch.add(i * 10, 30 - i * 0.05))
        self.assertEqual(contact.FALL, watch.add(600, 26.99))
        self.assertIsNone(watch.add(610, 26.99))                  # starts afresh
        watch.clear()
        for i in range(200):                                      # 2.9 °C in 10 min
            self.assertIsNone(watch.add(i * 10, 30 - i * 0.0483))

    def test_converging_sensors_need_a_fall(self):
        for first_gap, gap, foot, expected in (
                (1.5, 0.99, 28.99, contact.FALL), (1.5, 0.99, 29.0, None), (1.5, 1.0, 28.99, None),
                (8.0, 4.0, 28.99, contact.FALL), (8.0, 4.0, 29.0, None), (8.0, 4.01, 28.99, None)):
            watch = contact.StepWatch(3.0, 60)
            watch.add(0, 30, first_gap)
            for i in range(1, 30):
                self.assertIsNone(watch.add(i * 60, 30, first_gap))
            self.assertEqual(expected, watch.add(1800, foot, gap), (first_gap, gap, foot))

    def test_rise_and_flicker(self):
        watch = contact.StepWatch(3.0, 60)
        watch.add(0, 20)
        self.assertEqual(contact.RISE, watch.add(10, 24))
        watch.clear()
        results = [watch.add(i * 10, 30 + i % 2) for i in range(6)]
        self.assertEqual([None] * 4 + [contact.UNSTABLE] * 2, results)


class CalibrationToolTest(unittest.TestCase):
    def rows(self, error=0.0):
        rows = []
        for t in calibrate.TARGETS:
            for r in calibrate.ROOMS:
                for f in calibrate.FABRICS:
                    for c in calibrate.CONTACTS:
                        inner = (t + 0.1 * r) / 1.1
                        rows.append({"target_c": t, "room_c": r, "fabric_mm": f, "contact": c, "inner_c": inner,
                                     "outer_c": r, "reference_c": t + (error if c == "max" else -error)})
        return rows

    def test_finds_the_coefficients_and_the_pod_accepts_them(self):
        result = calibrate.fit(self.rows())
        self.assertAlmostEqual(0.1, result["gain"], 4)
        self.assertIsNotNone(pod.calibration(result))

    def test_rejects_inaccurate_or_incomplete_measurements(self):
        self.assertTrue(calibrate.fit(self.rows(0.29))["validated"])
        self.assertFalse(calibrate.fit(self.rows(0.31))["validated"])
        with self.assertRaises(ValueError):
            calibrate.fit(self.rows()[1:])


class SettingsTest(unittest.TestCase):
    def test_every_limit(self):
        for name, (value, low, high, _) in settings.spec.SETTINGS.items():
            for good in (value, low, high):
                self.assertEqual(good, settings.check(name, str(good)))
            for bad in (low - 0.01, high + 0.01, "", "x", None, "nan", "inf", True, [1]):
                with self.assertRaises(ValueError, msg=(name, bad)):
                    settings.check(name, bad)
        with self.assertRaises(ValueError):
            settings.check("push_enabled", 0.5)
        self.assertEqual(27.5, settings.check("cool_threshold_c", "27,5"))


if __name__ == "__main__":
    unittest.main()
