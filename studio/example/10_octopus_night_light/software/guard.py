"""Protects the battery. Runs in the main thread and waits for nobody: not for the network, not for the camera.

Behind it two thermal cut-outs open at 55 °C, they also work when this program does not.
"""
from settings import value

FAREWELL_S = 8          # so that the page still hears why the device goes off
SAVE_EVERY_S = 600      # writing seldom spares the memory card
POWER_ON_VALUE = 85.0   # the DS18B20 answers this when it was not ready


class Guard:
    def __init__(self, hardware, clock, store, light, watch, sound):
        self.hardware, self.clock, self.store = hardware, clock, store
        self.light, self.watch, self.sound = light, watch, sound
        now = clock()
        self.temperature, self.last_good, self.hot, self.warm = None, now, 0, False
        self.stopping, self.stop_time, self.asked = "", 0.0, None
        self.last_step, self.saved, self.listening_since = now, now, None
        hours = store.get("hours")
        self.hours = float(hours) if isinstance(hours, (int, float)) and hours >= 0 else None   # None: nobody knows how full the pack is

    def step(self):
        now = self.clock()
        self._battery(now)
        self._running_time(now)
        if self.stopping:
            if now - self.stop_time >= FAREWELL_S and (self.asked is None or now - self.asked >= 30):   # ask again if nothing happens
                self.asked = now
                self.hardware.shutdown()
            return
        self.watch.step()
        self.listening_since = (self.listening_since if self.listening_since is not None else now) if self.watch.running else None

    def _battery(self, now):
        try:
            t = self.hardware.read_temperature()
        except Exception:
            t = None
        if t is None or not -30 <= t <= 120 or t == POWER_ON_VALUE:   # an unreadable sensor is never a cool battery
            self.temperature = None
            if now - self.last_good >= value("sensor_timeout_min") * 60:
                self._stop(now, "sensor")
            return
        self.temperature, self.last_good = t, now
        self.hot = self.hot + 1 if t >= value("stop_temperature_c") else 0
        self.warm = t >= value("warn_temperature_c") - (1 if self.warm else 0)   # does not flutter at the limit
        if self.hot >= 2:
            self._stop(now, "hot")

    def _running_time(self, now):
        if self.hours is not None:
            self.hours += max(0, now - self.last_step) / 3600
            if now - self.saved >= SAVE_EVERY_S:
                self.saved = now
                self.store.put(hours=round(self.hours, 3))
        self.last_step = now

    def full(self):
        """The person says that the pack was fully charged."""
        self.hours, self.saved = 0.0, self.clock()
        self.store.put(hours=0.0)

    def _stop(self, now, why):
        if self.stopping:
            return
        self.stopping, self.stop_time = why, now
        for off in (self.light.off_for_good, self.watch.off_for_good):
            try:
                off()
            except Exception:   # one that fails must not keep the others from being switched off
                pass

    def alarms(self):
        """Names, the page has the texts."""
        out = [f"stopping_{self.stopping}"] if self.stopping else []
        if self.warm:
            out.append("battery_warm")
        if self.temperature is None:
            out.append("sensor")
        if self.hours is not None and self.hours >= value("low_battery_h"):
            out.append("battery_low")
        if self.light.broken:
            out.append("light")
        if self.watch.late:
            out.append("picture")
        if self.listening_since is not None and self.sound.silent(self.listening_since):
            out.append("sound")
        return out

    def status(self):
        return {"alarms": self.alarms(), "temperature": self.temperature, "hours": None if self.hours is None else round(self.hours, 1), "light": self.light.percent,
                "timeout": value("stream_timeout_s"), "stopping": self.stopping}
