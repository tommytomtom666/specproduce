"""A device that only exists in the computer, with a clock that the test moves on."""
import tempfile
import unittest

from main import assemble
from web import hash_password

PASSWORD = "eight arms are enough"
STORED = hash_password(PASSWORD)


class Hardware:
    def __init__(self):
        self.temperature, self.light, self.infrared, self.camera, self.number, self.shutdowns = 30.0, None, False, False, 0, 0
        self.films, self.starts, self.broken = True, 0, set()

    def _may(self, what):
        if what in self.broken:
            raise OSError(what)

    def read_temperature(self):
        self._may("sensor")
        return self.temperature

    def set_light(self, share):
        self._may("light")
        self.light = share

    def set_infrared(self, on):
        self.infrared = on

    def start_camera(self):
        self.starts += 1
        self._may("camera")
        self.camera = True

    def stop_camera(self):
        self.camera = False
        self._may("camera")

    def picture(self):
        if self.camera and self.films:
            self.number += 1
        return self.number, b"jpeg" if self.number else b""

    def shutdown(self):
        self.shutdowns += 1


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder, self.now, self.hardware = folder.name, 1000.0, Hardware()
        self.start()

    def start(self):
        self.guard, self.app = assemble(self.hardware, lambda: self.now, self.folder, STORED)

    def run_for(self, seconds, step=3, sound=True):
        end = self.now + seconds
        while self.now < end:
            self.now += min(step, end - self.now)
            if sound and self.guard.watch.running:
                self.guard.sound.put(b"\0\0")
            self.guard.step()

    def alarms(self):
        return self.guard.status()["alarms"]
