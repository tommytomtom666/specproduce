"""Logic of the pod: measure, compensate, classify, advertise. Runs under CircuitPython.

All times are whole milliseconds, because CircuitPython floats are too coarse after some hours.
"""
import contact
import protocol

INNER = 0x48
OUTER = 0x49
REG_TEMPERATURE = 0x00
REG_ID = 0x0F
DEVICE_ID = 0x117      # lower 12 bits of the identification register, unverified
MAX_ERROR_C = 0.3      # A-38
TX_STEPS = (-20, -16, -12, -8, -4, 0, 2, 3, 4)   # levels of the radio, unverified


def tx_step(dbm):
    """The highest level the radio knows that does not exceed the setting."""
    return max(step for step in TX_STEPS if step <= dbm)


def calibration(data):
    """(gain, offset, largest error) from calibration.json, or None as long as A-38 is not proven."""
    try:
        if data["validated"] is not True:
            return None
        gain, offset, error = float(data["gain"]), float(data["offset_c"]), float(data["max_error_c"])
    except (KeyError, TypeError, ValueError):
        return None
    if 0 <= gain <= 1 and -2 <= offset <= 2 and 0 <= error <= MAX_ERROR_C:
        return gain, offset, error
    return None


class Pod:
    def __init__(self, hardware, clock_ms, values, coefficients, boot):
        self.hw = hardware
        self.clock = clock_ms
        self.coefficients = coefficients
        self.pod = hardware.pod_id()
        self.boot = boot
        self.sample_ms = int(values["sample_interval_s"] * 1000)
        self.adv_ms = int(values["ble_advertising_interval_s"] * 1000)
        self.warmup_ms = int(values["warmup_min"] * 60000)
        self.tx = tx_step(values["ble_tx_power_dbm"])
        self.watch = contact.StepWatch(values["contact_step_c"], 60000)
        self.start = self.next_sample = self.next_adv = clock_ms()
        self.seq = self.sample_seq = 0
        self.charging = False
        self._forget()
        self.contact = "warming_up"

    def _forget(self):
        self.inner = self.outer = self.foot = self.fault = None
        self.sampled_at = self.warm_since = None
        self.contact = "contact_uncertain"
        self.watch.clear()

    def step(self):
        """One pass. Returns the milliseconds until the next one is due."""
        now = self.clock()
        try:
            usb, known = bool(self.hw.usb_present()), True
        except Exception:
            usb, known = False, False
        if usb != self.charging:
            self.charging = usb
            self.next_sample = self.next_adv = now
            self._forget()
        if not known:      # charging cannot be excluded: do not measure, say so
            self.foot, self.fault = None, "usb_unknown"
        elif not usb and now >= self.next_sample:
            self.next_sample = now + self.sample_ms
            self._sample(now)
        if now >= self.next_adv:
            self.next_adv = now + self.adv_ms
            self._advertise(now)
        due = min(self.next_adv, now + 1000)
        if not usb and known:
            due = min(due, self.next_sample)
        return max(0, due - now)

    def _read(self, address):
        """Degrees Celsius or None. One repetition, because a single disturbed transfer is no defect."""
        for _ in range(2):
            try:
                if self.hw.read_word(address, REG_ID) & 0xFFF != DEVICE_ID:
                    continue
                word = self.hw.read_word(address, REG_TEMPERATURE)
                return (word - 65536 if word & 0x8000 else word) / 128
            except Exception:
                pass
        return None

    def _sample(self, now):
        self.sample_seq += 1
        self.sampled_at = now
        self.foot = None
        self.inner, self.outer = self._read(INNER), self._read(OUTER)
        if self.inner is None or self.outer is None:
            self.fault = "communication"
            return
        if not (protocol.plausible(self.inner) and protocol.plausible(self.outer)):
            self.fault = "range"
            return
        if self.coefficients is None:      # raw values stay visible, they are needed for the calibration
            self.fault = "uncalibrated"
            return
        gain, offset, _ = self.coefficients
        foot = round(self.inner + gain * (self.inner - self.outer) + offset, 2)
        if not protocol.plausible(foot):
            self.fault = "range"
            return
        self.foot, self.fault = foot, None
        if self.watch.add(now, foot, self.inner - self.outer):
            self.contact, self.warm_since = "contact_uncertain", None
            return
        if self.warm_since is None:
            self.warm_since = now
        self.contact = "settled" if now - self.warm_since >= self.warmup_ms else "warming_up"

    def _advertise(self, now):
        self.seq += 1
        payload = protocol.encode({
            "pod": self.pod, "boot": self.boot, "seq": self.seq, "sample_seq": self.sample_seq,
            "uptime_ds": (now - self.start) // 100,
            "age_ds": None if self.sampled_at is None else (now - self.sampled_at) // 100,
            "contact": self.contact, "charging": self.charging, "fault": self.fault,
            "inner": self.inner, "outer": self.outer, "foot": self.foot,
            "error_c": self.coefficients[2] if self.foot is not None else None})
        try:
            self.hw.advertise(protocol.advertisement(payload), self.adv_ms / 1000, self.tx)
        except Exception:
            return             # not fed: if the radio stays silent, the watchdog restarts the pod
        self.hw.feed_watchdog()
