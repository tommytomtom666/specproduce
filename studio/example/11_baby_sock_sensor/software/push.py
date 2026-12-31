"""Optional push message (ntfy protocol). Off unless it is switched on and a valid address is entered."""
import ipaddress
import re
from urllib.parse import urlsplit

REPEAT_S = 300       # the same kind of message at most every 5 minutes
RETRY_S = 10
RETRY_MAX_S = 300


def check_address(text):
    """The full topic address, e.g. https://server/<32 hexadecimal digits>. "" if none is entered.

    A name cannot be recognised with certainty. So only a random topic is accepted.
    """
    text = (text or "").strip()
    if not text:
        return ""
    parts = urlsplit(text)
    if parts.username or parts.password or parts.query or parts.fragment or not parts.hostname:
        raise ValueError("the topic address must have the form https://server/topic")
    if parts.scheme != "https":
        try:
            private = parts.scheme == "http" and ipaddress.ip_address(parts.hostname).is_private
        except ValueError:
            private = False
        if not private:
            raise ValueError("the topic address must start with https://")
    if not re.fullmatch(r"/[0-9a-f]{32}", parts.path):
        raise ValueError("the topic must be 32 random hexadecimal digits, no name")
    return text


class Push:
    """Holds the newest message only. An outdated one is dropped, never sent late."""

    def __init__(self, address):
        self.address = address
        self.kind = self.text = None
        self.pending = self.unavailable = False
        self.failures = 0
        self.not_before = 0
        self.sent_at = {}

    def set(self, kind, text):
        if kind != self.kind:
            self.kind = kind
            self.pending = kind is not None
        self.text = text

    def next(self, now):
        """(kind, address, text) if a message is due, otherwise None."""
        if not (self.pending and self.address) or now < self.not_before:
            return None
        if self.kind in self.sent_at and now - self.sent_at[self.kind] < REPEAT_S:
            return None
        return self.kind, self.address, self.text

    def done(self, kind, ok, now):
        self.unavailable = not ok
        if ok:
            self.failures = 0
            self.not_before = now
            self.sent_at[kind] = now
            if kind == self.kind:
                self.pending = False
        else:
            self.not_before = now + min(RETRY_MAX_S, RETRY_S * 2 ** min(self.failures, 8))
            self.failures += 1
