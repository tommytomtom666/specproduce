"""Simulated pod, station, home network and phone with a common clock. Nothing waits."""
import math
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]

import minijs
import page
import pod
import protocol
import settings
import station
import web

PASSWORD = "only-for-tests"
CALIBRATION = {"validated": True, "gain": 0.1, "offset_c": 0.0, "max_error_c": 0.2}


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now

    def ms(self):
        return int(round(self.now * 1000))


class PodDevice:
    """Two sensors, USB, radio and watchdog as the pod logic sees them."""

    def __init__(self):
        self.celsius = {pod.INNER: 30.0, pod.OUTER: 18.0}
        self.words = {}            # raw register content that replaces the temperature
        self.broken = set()        # addresses that time out
        self.device_id = 0x0117
        self.usb = False
        self.reads = 0
        self.sent = []
        self.radio_broken = False
        self.fed = 0

    def pod_id(self):
        return 0xA1B2

    def usb_present(self):
        if self.usb is None:
            raise OSError("unknown")
        return self.usb

    def read_word(self, address, register):
        self.reads += 1
        if address in self.broken:
            raise OSError("timeout")
        if register == pod.REG_ID:
            return self.device_id
        return self.words.get(address, int(round(self.celsius[address] * 128)) & 0xFFFF)

    def advertise(self, data, interval_s, tx_dbm):
        if self.radio_broken:
            raise OSError("radio")
        self.sent.append((data, interval_s, tx_dbm))

    def feed_watchdog(self):
        self.fed += 1

    def last(self):
        return protocol.decode(self.sent[-1][0][7:])


class World:
    """Pod in radio range of a station."""

    def __init__(self, topic="", calibration=CALIBRATION, **changes):
        self.clock = Clock()
        self.folder = tempfile.TemporaryDirectory()
        self.device = PodDevice()
        self.calibration = calibration
        self.values = settings.defaults()
        self.boots = 0
        self.power_on()
        self.pushed, self.network = [], True
        self.topic = topic
        self.in_range = True
        self.start_station()
        if changes:
            self.station.change(changes)

    def close(self):
        self.folder.cleanup()

    def power_on(self):
        self.boots += 1
        self.pod = pod.Pod(self.device, self.clock.ms, self.values, pod.calibration(self.calibration), self.boots)

    def start_station(self):
        self.station = station.Station(self.clock, self.folder.name, self.post, self.topic)
        self.app = web.App(self.station, PASSWORD, station.load_secret(self.folder.name), self.clock, self.clock)

    def post(self, address, text):
        if not self.network:
            raise OSError("no network")
        self.pushed.append((address, text))

    def foot(self, celsius, outer=20.0):
        """Sets the raw values so that the compensated estimate becomes this temperature."""
        self.device.celsius = {pod.INNER: (celsius + 0.1 * outer) / 1.1, pod.OUTER: outer}

    def take_off(self, constant, room, seconds, each=None):
        """The pod leaves the foot unannounced and cools exponentially to the room. constant: seconds."""
        first, start = dict(self.device.celsius), self.clock()

        def cool():
            share = math.exp(-(self.clock() + 1 - start) / constant)
            self.device.celsius = {a: room + (first[a] - room) * share for a in first}
            if each:
                each()
        self.run(seconds, cool)

    def run(self, seconds, each=None):
        for _ in range(int(seconds)):
            before = len(self.device.sent)
            self.pod.step()
            if self.in_range and self.station:
                for data, _, _ in self.device.sent[before:]:
                    self.station.packet(data[7:])
            if self.station:
                self.station.tick()
                self.station.push_work()
            if each:
                each()
            self.clock.now += 1

    @property
    def state(self):
        return self.station.monitor.state(self.clock())

    @property
    def view(self):
        return self.station.view()

    def settle(self, celsius):
        """Fit, confirm, warm up. Returns on the first settled sample."""
        self.foot(celsius)
        self.station.start_session()
        for _ in range(40 * 60):
            self.run(1)
            if self.state["name"] == "on_foot":
                return
        raise AssertionError("never settled: " + self.state["name"])


class Element:
    def __init__(self):
        self.textContent = ""
        self.className = ""
        self.attributes = {}

    def setAttribute(self, name, value):
        self.attributes[name] = value


class Phone:
    """An iPhone with the page: log-in, script, timers, elements. It has no Bluetooth."""

    def __init__(self, world):
        self.world = world
        self.reachable = True
        self.requests = []
        status, headers, _ = self.request("POST", "/login", b"password=" + PASSWORD.encode())
        assert status == 303
        self.cookie = dict(headers)["Set-Cookie"].split(";")[0]
        self.html = self.request("GET", "/")[2].decode()
        self.elements, self.timers, self.events = {}, [], {}
        self.body = Element()
        self.location = {"href": ""}
        phone = self

        class Request:
            def open(self, method, path):
                self.method, self.path = method, path

            def send(self):
                if phone.reachable and phone.world.station:
                    self.status, _, body = phone.request(self.method, self.path)
                    self.responseText = body.decode()
                    self.onload()

        listen = self.events.setdefault
        self.env = minijs.run(self.request("GET", "/app.js")[2].decode(), {
            "document": {"getElementById": self.element, "body": self.body, "addEventListener": listen},
            "window": {"addEventListener": listen}, "location": self.location,
            "Date": {"now": lambda: self.world.clock.now * 1000}, "XMLHttpRequest": Request,
            "setInterval": lambda function, ms: self.timers.append((function, ms // 1000)),
        })

    def request(self, method, path, body=b""):
        self.requests.append(path)
        headers = {"cookie": getattr(self, "cookie", ""), "host": "station:8080"}
        return self.world.app.handle(method, path, headers, body, "192.168.1.20")

    def element(self, name):
        assert "id=" + name in self.html, "the page has no element " + name
        return self.elements.setdefault(name, Element())

    def run(self, seconds, asleep=False):
        def second():
            if not asleep:
                for function, period in self.timers:
                    if int(self.world.clock.now) % period == 0:
                        function()
        self.world.run(seconds, second)
        if not asleep:
            for function, _ in self.timers:
                function()

    def text(self, name):
        return self.elements[name].textContent

    def everything(self):
        return " ".join(e.textContent for e in self.elements.values()).lower()

    def trend(self):
        return self.elements["trend"].attributes["d"]
