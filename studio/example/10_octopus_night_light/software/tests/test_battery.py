from simulated import Case


class Battery(Case):
    def test_a62_two_readings_of_50_stop_the_device(self):
        """50 °C twice in a row: light, infrared and camera go off, then the device shuts down"""
        self.assertTrue(self.guard.watch.enter())
        self.run_for(6)
        self.assertTrue(self.hardware.camera and self.hardware.infrared and self.hardware.light)
        self.hardware.temperature = 50.0
        self.run_for(6)
        self.assertEqual((self.hardware.light, self.hardware.infrared, self.hardware.camera), (0, False, False))
        self.assertIn("stopping_hot", self.alarms())
        self.run_for(9)
        self.assertGreaterEqual(self.hardware.shutdowns, 1)

    def test_a62_one_reading_or_49_9_do_not_stop_it(self):
        """A single reading of 50 °C and a lasting 49.9 °C do not switch the device off"""
        self.hardware.temperature = 50.0
        self.run_for(3)
        self.hardware.temperature = 49.9
        self.run_for(3600)
        self.assertEqual((self.guard.stopping, self.hardware.shutdowns), ("", 0))

    def test_a62_failed_reading_between_two_hot_ones_does_not_help(self):
        """Hot, unreadable, hot also counts as twice hot"""
        self.hardware.temperature = 51.0
        self.run_for(3)
        self.hardware.broken = {"sensor"}
        self.run_for(3)
        self.hardware.broken = set()
        self.run_for(3)
        self.assertEqual(self.guard.stopping, "hot")

    def test_a62_silent_sensor_stops_after_10_minutes(self):
        """No reading for 10 minutes: shutdown, not one step earlier"""
        self.run_for(3)
        self.hardware.broken = {"sensor"}
        self.run_for(597)
        self.assertEqual(self.guard.stopping, "")
        self.run_for(3)
        self.assertEqual(self.guard.stopping, "sensor")

    def test_a62_nonsense_never_counts_as_cool(self):
        """85.0 (power-on value of the sensor), -127, 999 and nan count as failed"""
        for t in (85.0, -127.0, 999.0, float("nan"), None):
            self.hardware.temperature = t
            self.run_for(3)
            self.assertIn("sensor", self.alarms(), t)

    def test_a62_defective_camera_does_not_hold_up_the_shutdown(self):
        """Camera, light and memory card fail, the protection works all the same"""
        self.guard.watch.enter()
        self.run_for(3)
        self.hardware.broken = {"camera", "light"}
        self.hardware.temperature = 55.0
        self.run_for(15)
        self.assertFalse(self.hardware.infrared)
        self.assertGreaterEqual(self.hardware.shutdowns, 1)

    def test_a62_shutdown_is_repeated(self):
        """If the computer does not go off, it is asked again"""
        self.hardware.temperature = 60.0
        self.run_for(90)
        self.assertGreaterEqual(self.hardware.shutdowns, 3)

    def test_a62_nothing_can_be_switched_on_again(self):
        """After the stop, light and picture stay off"""
        self.hardware.temperature = 60.0
        self.run_for(6)
        with self.assertRaises(ValueError):
            self.guard.light.set(100)
        self.assertFalse(self.guard.watch.enter())
        self.assertEqual(self.hardware.light, 0)

    def test_a62_defective_light_at_the_start_does_not_prevent_the_protection(self):
        """The light fails while starting: alarm, and the battery is watched"""
        self.hardware.broken = {"light"}
        self.start()
        self.hardware.temperature = 60.0
        self.run_for(6)
        self.assertEqual(self.guard.stopping, "hot")
        self.assertIn("light", self.alarms())
