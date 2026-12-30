"""Picture and sound: only run while somebody watches, and notice when nothing new comes."""
import threading
from collections import deque

from settings import value

VIEWERS = 2      # more would overload the WiFi of the small computer
LINGER_S = 20    # a phone that reconnects should not restart the camera every time


class Watch:
    def __init__(self, hardware, clock):
        self.hardware, self.clock = hardware, clock
        self.viewers, self.last_viewer = 0, None
        self.running, self.locked, self.number, self.changed, self.restarts = False, False, None, 0.0, 0
        self.late = False
        self.lock = threading.Lock()

    def enter(self):
        """False if there are already too many viewers."""
        with self.lock:
            if self.viewers >= VIEWERS or self.locked:
                return False
            self.viewers += 1
            self.last_viewer = self.clock()
            return True

    def leave(self):
        with self.lock:
            self.viewers = max(0, self.viewers - 1)
            self.last_viewer = self.clock()

    def step(self):
        now = self.clock()
        wanted = not self.locked and (self.viewers > 0 or self.last_viewer is not None and now - self.last_viewer < LINGER_S)
        if wanted and not self.running:
            self._start(now)
        elif not wanted and self.running:
            self._stop()
            self.late = False
        if not self.running:
            return
        number = self._number()
        if number is not None and number != self.number:
            self.number, self.changed, self.late = number, now, False
        elif now - self.changed >= value("stream_timeout_s"):
            self.late = True
            self.restarts += 1
            self._stop()
            self._start(now)

    def _number(self):
        try:
            return self.hardware.picture()[0]
        except Exception:
            return None

    def _start(self, now):
        self.running, self.number, self.changed = True, self._number(), now
        for start in (lambda: self.hardware.set_infrared(True), self.hardware.start_camera):
            try:
                start()
            except Exception:   # step() notices that no picture comes, raises the alarm and tries again
                pass

    def _stop(self):
        self.running = False
        for stop in (self.hardware.stop_camera, lambda: self.hardware.set_infrared(False)):
            try:
                stop()
            except Exception:
                pass

    def off_for_good(self):
        self.locked = True
        self._stop()


class Sound:
    """Pieces of about 0.1 s, numbered. Whoever listens asks for everything after the last piece it got."""

    def __init__(self, clock):
        self.clock, self.pieces, self.number, self.last = clock, deque(maxlen=30), 0, None
        self.more = threading.Condition()

    def put(self, piece):
        with self.more:
            self.number += 1
            self.last = self.clock()
            self.pieces.append((self.number, piece))
            self.more.notify_all()

    def after(self, number, wait=1.0):
        with self.more:
            if self.number <= number:
                self.more.wait(wait)
            return [(n, p) for n, p in self.pieces if n > number]

    def silent(self, since):
        """True if the microphone delivers nothing, although somebody has been listening since then."""
        return self.clock() - max(self.last if self.last is not None else since, since) >= value("stream_timeout_s")
