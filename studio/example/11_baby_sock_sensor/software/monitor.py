"""Decisions of the station: freshness, contact, warm-up, cool and warm timers.

Order of precedence: no connection, charging, sensor fault, contact, warming up, on foot.
Times are seconds of a monotonic clock.
"""
from collections import deque

import contact
import protocol

NOT_CONFIRMED = "not_confirmed"
ACTIVE = "active"
OFF_FOOT = "off_foot"
UNCERTAIN = "contact_uncertain"

HISTORY_STEP_S = 60


class Refused(Exception):
    """The request does not fit the state. The text is for the user."""


class Monitor:
    def __init__(self, values, pod_id=None):
        self.values = values
        self.pod_id = pod_id          # None: the first pod heard is kept until the station restarts
        self.session = NOT_CONFIRMED
        self.packet = self.heard = None
        self.reading = self.reading_at = self.sample_seq = None
        self.history = deque(maxlen=720)      # (time, temperature), None marks a break
        self.watch = contact.StepWatch(values["contact_step_c"], 60)
        self._restart_contact()

    def _restart_contact(self):
        self.warm_since = None
        self.settled = False
        self._reset_timer()

    def _reset_timer(self):
        self.band = self.band_since = None

    def _break(self):
        if self.history and self.history[-1] is not None:
            self.history.append(None)

    def apply(self, values):
        """New settings start the decision timers again."""
        self.values = values
        self.watch.limit_c = values["contact_step_c"]
        self._reset_timer()

    def start_session(self, now):
        self.tick(now)
        if self.connected(now) and self.packet["charging"]:
            raise Refused("The pod is charging. Unplug it and put it in the sock first.")
        self.session = ACTIVE
        self.watch.clear()
        self._break()
        self._restart_contact()

    def end_session(self):
        self.session = OFF_FOOT
        self._break()
        self._restart_contact()

    def _since(self, now):
        """Start of the current freshness: the reading counts, for charge and fault the heartbeat."""
        if self.packet is None:
            return None
        if self.packet["charging"] or self.packet["fault"]:
            return self.heard
        return min(self.heard, self.reading_at)

    def connected(self, now):
        since = self._since(now)
        return since is not None and now - since < self.values["stale_after_s"]

    def tick(self, now):
        if not self.connected(now):
            self._break()
            self._restart_contact()

    def receive(self, data, now):
        """Takes one radio packet. False if it was malformed, foreign or a copy."""
        self.tick(now)
        try:
            p = protocol.decode(data)
        except ValueError:
            return False
        if self.pod_id is None:
            self.pod_id = p["pod"]
        if p["pod"] != self.pod_id:
            return False
        old = self.packet
        if old is not None:
            if p["boot"] != old["boot"] or p["uptime_ds"] < old["uptime_ds"] - 50:
                self.sample_seq = None          # the pod restarted: warm up again
                self._restart_contact()
            elif p["seq"] == old["seq"] or p["uptime_ds"] < old["uptime_ds"]:
                return False                    # a copy proves nothing about the pod being alive now
        self.packet, self.heard = p, now
        if p["charging"]:
            self.sample_seq = None
            self.session = OFF_FOOT             # it can only charge outside the sock
            self.watch.clear()
            self._break()
            self._restart_contact()
        elif p["fault"]:
            self._break()
            self._reset_timer()
        elif p["sample_seq"] != self.sample_seq:
            self.sample_seq = p["sample_seq"]
            self._sample(p, round(now - p["age_ds"] / 10, 1))
        return True

    def _lose_contact(self):
        self.session = UNCERTAIN                # stays until an adult confirms the fitting again
        self._break()
        self._restart_contact()

    def _sample(self, p, time):
        self.reading, self.reading_at = p["foot"], time
        move = self.watch.add(time, p["foot"], p["inner"] - p["outer"])
        if self.session != ACTIVE:
            return
        # Right after fitting the pod warms up quickly. That prolongs the warm-up and nothing else.
        # A fall means "perhaps taken off" even during the warm-up, otherwise the room would later count as a foot.
        settling = move == contact.RISE and not self.settled
        if (move and not settling) or (self.settled and p["contact"] != "settled"):
            self._lose_contact()
            return
        self._record(time, p["foot"])
        if settling or self.warm_since is None:
            self.warm_since = time
        if not self.settled:
            if (round(time - self.warm_since, 1) < self.values["warmup_min"] * 60
                    or p["contact"] != "settled"):
                return
            self.settled = True
        band = ("cool" if p["foot"] < self.values["cool_threshold_c"] else
                "warm" if p["foot"] > self.values["warm_threshold_c"] else None)
        if band != self.band:
            self.band, self.band_since = band, time

    def _record(self, time, temperature):
        last = self.history[-1] if self.history else None
        if last is None or time - last[0] >= HISTORY_STEP_S:
            self.history.append((time, temperature))

    def state(self, now):
        """Everything the display and the push message need."""
        self.tick(now)
        p = self.packet
        in_band = round(self.reading_at - self.band_since, 1) if self.band else 0
        notice = None
        if not self.connected(now):
            name = "no_connection"
        elif p["charging"]:
            name = "charging"
        elif p["fault"]:
            name = "sensor_fault"
        elif self.session != ACTIVE:
            name = self.session
        elif not self.settled:
            name = "warming_up"
        else:
            name = "on_foot"
            if self.band and in_band >= self.values["message_delay_min"] * 60:
                notice = self.band
        fresh = None
        if name != "no_connection":
            fresh = self.values["stale_after_s"] - (now - self._since(now))
        return {"name": name, "notice": notice, "band": self.band, "in_band_s": in_band,
                "session": self.session, "temperature": self.reading,
                "age_s": None if self.reading_at is None else max(0, now - self.reading_at),
                "fresh_s": fresh, "fault": p["fault"] if p else None,
                "error_c": p["error_c"] if p else None,
                "inner": p["inner"] if p else None, "outer": p["outer"] if p else None,
                "pod_id": self.pod_id}
