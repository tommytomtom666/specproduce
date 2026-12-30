from pathlib import Path

from simulated import Case


class LightTest(Case):
    def test_a29_every_brightness_reaches_the_lamp(self):
        """0 to 100 percent: dark, full, and brighter with every step"""
        out = []
        for percent in range(101):
            self.guard.light.set(percent)
            out.append(self.hardware.light)
        self.assertEqual((out[0], out[100]), (0, 1))
        self.assertTrue(all(a < b for a, b in zip(out, out[1:])))

    def test_a29_values_outside_are_refused(self):
        """-1, 101, nan, text and true change nothing"""
        self.guard.light.set(40)
        before = self.hardware.light
        for x in (-1, 101, float("nan"), "50", None, True):
            with self.assertRaises(ValueError):
                self.guard.light.set(x)
        self.assertEqual(self.hardware.light, before)

    def test_a29_brightness_survives_a_restart(self):
        """Switch off, switch on: same brightness. With a damaged file: the value of the specification"""
        self.guard.light.set(70)
        self.start()
        self.assertEqual(self.guard.light.percent, 70)
        Path(self.folder, "state.json").write_text('{"light": 70')
        self.start()
        self.assertEqual(self.guard.light.percent, 30)
