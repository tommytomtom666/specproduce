from simulated import Case

SOON = 30


class Alarm(Case):
    def test_a57_alarm_when_the_picture_stops(self):
        """The picture freezes: alarm within 30 s, the camera is restarted, the alarm ends with the next picture"""
        self.guard.watch.enter()
        self.run_for(60)
        self.assertEqual(self.alarms(), [])
        starts, self.hardware.films = self.hardware.starts, False
        self.run_for(SOON)
        self.assertIn("picture", self.alarms())
        self.assertGreater(self.hardware.starts, starts)
        self.hardware.films = True
        self.run_for(12)
        self.assertEqual(self.alarms(), [])

    def test_a57_alarm_when_the_camera_never_starts(self):
        """The camera is missing: alarm within 30 s"""
        self.hardware.broken = {"camera"}
        self.guard.watch.enter()
        self.run_for(SOON)
        self.assertIn("picture", self.alarms())

    def test_a57_alarm_when_the_sound_stops(self):
        """The microphone delivers nothing: alarm within 30 s"""
        self.guard.watch.enter()
        self.run_for(30)
        self.assertEqual(self.alarms(), [])
        self.run_for(SOON, sound=False)
        self.assertIn("sound", self.alarms())

    def test_a57_alarm_when_the_battery_gets_warm(self):
        """Warning at 47 °C within 30 s, not at 46.9 °C, and it does not flutter at the limit"""
        self.hardware.temperature = 46.9
        self.run_for(SOON)
        self.assertEqual(self.alarms(), [])
        self.hardware.temperature = 47.0
        self.run_for(SOON)
        self.assertIn("battery_warm", self.alarms())
        self.hardware.temperature = 46.5
        self.run_for(3)
        self.assertIn("battery_warm", self.alarms())
        self.hardware.temperature = 45.0
        self.run_for(3)
        self.assertEqual(self.alarms(), [])

    def test_a57_alarm_when_the_battery_runs_low(self):
        """After 9 h since the full charge, also with a restart in between"""
        self.guard.full()
        self.run_for(5 * 3600, step=60)
        self.start()
        self.run_for(3.7 * 3600, step=60)
        self.assertNotIn("battery_low", self.alarms())
        self.run_for(0.5 * 3600, step=60)
        self.assertIn("battery_low", self.alarms())
        self.guard.full()
        self.assertNotIn("battery_low", self.alarms())

    def test_a57_alarm_when_the_sensor_fails(self):
        """The failure is reported at once, not only at the shutdown"""
        self.hardware.broken = {"sensor"}
        self.run_for(3)
        self.assertIn("sensor", self.alarms())

    def test_a57_page_notices_that_the_device_is_gone(self):
        """The page gets the time after which it raises the alarm by itself"""
        self.assertLessEqual(self.guard.status()["timeout"] + 7, SOON)   # 3 s between two questions, 4 s for an answer

    def test_unknown_charge_is_no_full_battery(self):
        """Without a confirmed full charge the running time is unknown, not 0"""
        self.run_for(60)
        self.assertIsNone(self.guard.status()["hours"])


class Camera(Case):
    def test_infrared_only_while_somebody_watches(self):
        """Camera and infrared light go off 20 s after the last viewer"""
        self.run_for(30)
        self.assertFalse(self.hardware.camera or self.hardware.infrared)
        self.guard.watch.enter()
        self.run_for(3)
        self.assertTrue(self.hardware.camera and self.hardware.infrared)
        self.guard.watch.leave()
        self.run_for(24)
        self.assertFalse(self.hardware.camera or self.hardware.infrared)

    def test_at_most_two_viewers(self):
        """A third one is refused until one leaves"""
        self.assertEqual([self.guard.watch.enter() for _ in range(3)], [True, True, False])
        self.guard.watch.leave()
        self.assertTrue(self.guard.watch.enter())
