"""Night light."""
from settings import value, within


class Light:
    def __init__(self, hardware, store):
        self.hardware, self.store, self.locked, self.broken = hardware, store, False, False
        try:
            self.percent = within("light_percent", store.get("light", value("light_percent")))
        except ValueError:
            self.percent = value("light_percent")
        self._show(self.percent)

    def _show(self, percent):
        # The eye sees half brightness at about a quarter of the light
        try:
            self.hardware.set_light((percent / 100) ** 2)
            self.broken = False
        except Exception:   # a dark lamp is an alarm, but no reason to stop watching the battery
            self.broken = True

    def set(self, percent):
        percent = within("light_percent", percent)
        if self.locked:
            raise ValueError("The device is shutting down")
        self._show(percent)
        if percent != self.percent:
            self.percent = percent
            self.store.put(light=percent)

    def off_for_good(self):
        self.locked = True
        self._show(0)
