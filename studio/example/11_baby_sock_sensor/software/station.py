"""Joins monitor, settings and push. All public methods may be called from any thread."""
import json
import logging
import os
import secrets
import threading

import page
import settings
from monitor import Monitor
from push import Push, check_address

log = logging.getLogger("station")

SCAN_SILENCE_S = 120     # restart the radio search after this time without a packet
SCAN_STUCK_S = 180       # after this time without a sign of life systemd restarts the program


def write_atomic(path, text):
    """After a power cut either the old or the new file exists, never half of one."""
    temporary = path + ".new"
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w") as file:
        file.write(text)
        file.flush()
        os.fsync(file.fileno())
    os.replace(temporary, path)


def load_secret(folder):
    """Random key for the log-in cookies, written once."""
    path = os.path.join(folder, "secret")
    try:
        with open(path) as file:
            text = file.read().strip()
        if len(text) == 64:
            return text
    except (OSError, UnicodeError):
        pass
    text = secrets.token_hex(32)
    try:
        write_atomic(path, text)
    except OSError:
        log.warning("The key cannot be stored, log-ins end with the next restart")
    return text


class Station:
    def __init__(self, clock, folder, post, topic="", pod_id=None):
        self.clock = clock
        self.post = post
        self.lock = threading.RLock()
        self.path = os.path.join(folder, "settings.json")
        self.values, problems = settings.load(self.path)
        self.settings_problem = bool(problems)
        if problems:
            log.warning("Settings file damaged or invalid, using defaults for it, push is off")
        self.topic_problem = ""
        try:
            address = check_address(topic)
        except ValueError as error:
            address, self.topic_problem = "", str(error)
        self.monitor = Monitor(self.values, pod_id)
        self.push = Push(address)
        self.radio_fault = False
        self.last_packet = self.scan_seen = clock()
        self.updates = 0
        self.run = secrets.token_hex(4)
        self.logged = None

    # radio
    def packet(self, data):
        with self.lock:
            now = self.clock()
            if self.monitor.receive(data, now):
                self.last_packet = now

    def scan_started(self):
        with self.lock:
            self.last_packet = self.scan_seen = self.clock()

    def scan_failed(self):
        with self.lock:
            self.radio_fault = True
            self.scan_seen = self.clock()

    def keep_scanning(self):
        with self.lock:
            self.scan_seen = self.clock()
            self.radio_fault = False
            return self.scan_seen - self.last_packet < SCAN_SILENCE_S

    def alive(self):
        with self.lock:
            return self.clock() - self.scan_seen < SCAN_STUCK_S

    # once per second
    def tick(self):
        with self.lock:
            state = self.monitor.state(self.clock())
            self.push.set(*(page.push_message(state) if self.values["push_enabled"] == 1 else (None, None)))
            kind = page.kind_of(state)
            if kind != self.logged:
                self.logged = kind
                log.info("State: %s", kind)       # no temperatures in the log

    def push_work(self):
        """Sends one due message. The network call runs without the lock and delays nothing."""
        with self.lock:
            job = self.push.next(self.clock())
        if not job:
            return
        kind, address, text = job
        try:
            self.post(address, text)
            ok = True
        except Exception as error:
            ok = False
            log.warning("Push failed: %s", type(error).__name__)     # the topic is secret
        with self.lock:
            self.push.done(kind, ok, self.clock())

    # phone
    def view(self):
        with self.lock:
            now = self.clock()
            self.updates += 1
            state = self.monitor.state(now)
            return page.view(state, self.monitor.history, now, "{}-{}".format(self.run, self.updates), self._notes())

    def _notes(self):
        notes = []
        if self.settings_problem:
            notes.append("The stored settings were damaged. Defaults apply, push is off. Please save the settings again.")
        if self.radio_fault:
            notes.append("The Bluetooth receiver of the station does not work.")
        if self.values["push_enabled"] != 1:
            notes.append("Push is off.")
        elif self.topic_problem:
            notes.append("Push is off: " + self.topic_problem + ".")
        elif not self.push.address:
            notes.append("Push is off: no topic entered.")
        elif self.push.unavailable:
            notes.append("Push unavailable: the last message could not be sent.")
        else:
            notes.append("Push is on.")
        return notes

    def start_session(self):
        with self.lock:
            self.monitor.start_session(self.clock())

    def end_session(self):
        with self.lock:
            self.monitor.end_session()

    def change(self, raw):
        """All or nothing. ValueError: not permitted. OSError: not stored, the old values stay in force."""
        with self.lock:
            values = dict(self.values)
            for name, text in raw.items():
                if name not in settings.STATION_SETTINGS:
                    raise ValueError("unknown setting")
                values[name] = settings.check(name, text)
            write_atomic(self.path, json.dumps({n: values[n] for n in settings.STATION_SETTINGS}))
            self.values = values
            self.settings_problem = False
            self.monitor.apply(values)
