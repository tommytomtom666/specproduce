"""The page in the home network: log-in, limits, routes. App works without sockets, so it can be tested."""
import hashlib
import hmac
import ipaddress
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl

import page
from monitor import Refused

MAX_BODY = 2048
MAX_THREADS = 16
MIN_PASSWORD = 10
TRIES_PER_ADDRESS = 5
TRIES_TOTAL = 30
TRIES_WINDOW_S = 600
COOKIE_S = 30 * 86400

HOME = [ipaddress.ip_network(n) for n in ("127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16",
                                         "169.254.0.0/16", "::1/128", "fc00::/7", "fe80::/10")]

HEADERS = [("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"),
           ("Referrer-Policy", "same-origin"),
           ("Content-Security-Policy", "default-src 'none'; script-src 'self'; connect-src 'self'; "
            "style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")]


def at_home(address):
    try:
        ip = ipaddress.ip_address(address.split("%")[0])
    except ValueError:
        return False
    ip = getattr(ip, "ipv4_mapped", None) or ip
    return any(ip.version == net.version and ip in net for net in HOME)


class App:
    def __init__(self, station, password, secret, clock, wall):
        if len(password or "") < MIN_PASSWORD:
            raise ValueError("STATION_PASSWORD must have at least {} characters".format(MIN_PASSWORD))
        self.station = station
        self.password = password.encode()
        self.key = hmac.new(secret.encode(), self.password, hashlib.sha256).digest()
        self.clock = clock      # monotonic, for the attempts
        self.wall = wall        # time of day, for the cookie
        self.tries = []         # (time, address) of failed log-ins
        self.lock = threading.Lock()

    def _mac(self, expiry):
        return hmac.new(self.key, expiry.encode(), hashlib.sha256).hexdigest()

    def _logged_in(self, headers):
        for part in headers.get("cookie", "").split(";"):
            name, _, value = part.strip().partition("=")
            expiry, _, mac = value.partition(".")
            if name == "pod" and expiry.isdecimal() and len(expiry) < 13 and \
                    hmac.compare_digest(mac.encode("utf-8", "replace"), self._mac(expiry).encode()):
                return int(expiry) > self.wall()
        return False

    def handle(self, method, path, headers, body, address):
        """headers with lower-case names. Returns (status, headers, body)."""
        if not at_home(address):
            return self._reply(403, "Only in the home network")
        if len(body) > MAX_BODY:
            return self._reply(413, "Too large")
        path = path.split("?")[0]
        if method == "GET" and path == "/app.js":
            return 200, HEADERS + [("Content-Type", "text/javascript; charset=utf-8")], page.SCRIPT.encode()
        if method == "POST":
            origin = headers.get("origin")
            if origin and origin.partition("://")[2] != headers.get("host"):
                return self._reply(403, "Request from another page")
            try:
                fields = dict(parse_qsl(body.decode(), keep_blank_values=True, max_num_fields=20))
            except ValueError:
                return self._reply(400, "Not understood")
            if path == "/login":
                return self._login(fields.get("password", ""), address)
        if not self._logged_in(headers):
            if method == "GET" and path == "/":
                return self._reply(200, page.login_page())
            return self._reply(401, "Log in first")
        if method == "GET" and path == "/":
            return self._reply(200, page.main_page(self.station.values))
        if method == "GET" and path == "/state":
            return 200, HEADERS + [("Content-Type", "application/json")], json.dumps(self.station.view()).encode()
        if method == "POST" and path in ("/session", "/settings"):
            return self._change(path, fields)
        return self._reply(404, "Not found")

    def _change(self, path, fields):
        try:
            if path == "/settings":
                self.station.change(fields)
            elif fields.get("action") == "start":
                self.station.start_session()
            elif fields.get("action") == "end":
                self.station.end_session()
            else:
                return self._reply(400, page.message_page("Unknown action"))
        except ValueError as error:
            return self._reply(400, page.message_page(str(error)))
        except Refused as error:
            return self._reply(409, page.message_page(str(error)))
        except OSError:
            return self._reply(500, page.message_page("The settings could not be stored. The old ones stay in force."))
        return 303, HEADERS + [("Location", "/")], b""

    def _login(self, password, address):
        with self.lock:
            now = self.clock()
            self.tries = [t for t in self.tries if now - t[0] < TRIES_WINDOW_S]
            if len(self.tries) >= TRIES_TOTAL or sum(t[1] == address for t in self.tries) >= TRIES_PER_ADDRESS:
                return self._reply(429, page.login_page("Too many attempts. Wait 10 minutes."))
            if not hmac.compare_digest(password.encode("utf-8", "replace"), self.password):
                self.tries.append((now, address))
                return self._reply(403, page.login_page("Wrong password."))
        expiry = str(int(self.wall()) + COOKIE_S)
        cookie = "pod={}.{}; Path=/; Max-Age={}; HttpOnly; SameSite=Strict".format(expiry, self._mac(expiry), COOKIE_S)
        return 303, HEADERS + [("Location", "/"), ("Set-Cookie", cookie)], b""

    @staticmethod
    def _reply(status, text):
        kind = "text/html" if text.startswith("<") else "text/plain"
        return status, HEADERS + [("Content-Type", kind + "; charset=utf-8")], text.encode()


def handler(app):
    class Handler(BaseHTTPRequestHandler):
        timeout = 10                # a slow client cannot hold a thread
        server_version, sys_version = "station", ""

        def _serve(self):
            length = self.headers.get("Content-Length", "0")
            if "Transfer-Encoding" in self.headers or not length.isdecimal() or int(length[:9]) > MAX_BODY:
                answer = app._reply(413, "Too large")
            else:
                headers = {name.lower(): value for name, value in self.headers.items()}
                answer = app.handle(self.command, self.path, headers, self.rfile.read(int(length)),
                                    self.client_address[0])
            status, headers, body = answer
            self.send_response(status)
            for name, value in headers:
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)
            self.close_connection = True

        do_GET = do_POST = _serve

        def log_message(self, *arguments):
            pass

    return Handler


class Server(ThreadingHTTPServer):
    """Limits the number of simultaneous requests."""
    daemon_threads = True

    def __init__(self, address, app):
        self.places = threading.BoundedSemaphore(MAX_THREADS)
        super().__init__(address, handler(app))

    def process_request(self, request, client_address):
        if not self.places.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self.places.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.places.release()

    def handle_error(self, request, client_address):
        pass                        # broken connections are normal with a phone
