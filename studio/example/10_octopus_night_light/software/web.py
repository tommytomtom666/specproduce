"""The page for phone and computer. App decides what an address answers and can be tested without a network, serve() connects it to one."""
import hashlib
import hmac
import json
import secrets
import ssl
import threading
import time
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from settings import value

BODY_AT_MOST = 1000
SESSION_S = 7 * 24 * 3600
CONNECTIONS = 20
HEAD = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
        "Content-Security-Policy": "default-src 'none'; img-src 'self'; connect-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; form-action 'self'"}
PAGE = Path(__file__).resolve().parent / "page.html"


def hash_password(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    return salt.hex() + ":" + hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1).hex()


def check_password(password, stored):
    try:
        return hmac.compare_digest(hash_password(password, bytes.fromhex(stored.split(":")[0])), stored.strip())
    except (ValueError, AttributeError):
        return False


class App:
    """password: the hash, never the password itself."""

    def __init__(self, guard, password, clock):
        self.guard, self.password, self.clock = guard, password, clock
        self.sessions, self.attempts, self.lock = {}, {}, threading.Lock()

    def answer(self, method, path, headers, body, peer):
        """(status, headers, body). body: bytes, or an iterator for picture and sound."""
        path = path.split("?")[0]
        if len(body) > BODY_AT_MOST:
            return self._json(413, {"error": "too large"})
        if method == "POST" and headers.get("X-Octopus") != "1":   # other web pages cannot send this header
            return self._json(403, {"error": "refused"})
        if (method, path) == ("POST", "/login"):
            return self._login(body, peer)
        inside = self._session(headers)
        if (method, path) == ("GET", "/"):   # the page itself holds nothing secret, without a session it shows the login
            return 200, {**HEAD, "Content-Type": "text/html; charset=utf-8"}, PAGE.read_bytes()
        if not inside:
            return self._json(401, {"error": "login"})
        way = {("GET", "/status"): lambda: self._json(200, self.guard.status()), ("GET", "/picture"): self._picture, ("GET", "/sound"): self._sound,
               ("POST", "/light"): lambda: self._light(body), ("POST", "/full"): self._full, ("POST", "/logout"): lambda: self._logout(inside)}.get((method, path))
        return way() if way else self._json(404, {"error": "unknown"})

    @staticmethod
    def _json(status, data, **more):
        return status, {**HEAD, "Content-Type": "application/json", **more}, json.dumps(data).encode()

    # ---- who may enter
    def _session(self, headers):
        try:
            key = SimpleCookie(headers.get("Cookie") or "")["octopus"].value
        except (CookieError, KeyError):
            return None
        with self.lock:
            now = self.clock()
            self.sessions = {k: t for k, t in self.sessions.items() if now - t < SESSION_S}
            return key if key in self.sessions else None

    def _login(self, body, peer):
        now, block = self.clock(), value("login_block_min") * 60
        with self.lock:
            self.attempts = {p: (n, t) for p, (n, t) in self.attempts.items() if now - t < block}
            n = self.attempts.get(peer, (0, 0))[0]
            if n >= value("login_attempts"):
                return self._json(429, {"error": "blocked"})
            self.attempts[peer] = (n + 1, now)   # counted before the check, so that many requests at once do not slip through
        try:
            password = json.loads(body)["password"]
            good = isinstance(password, str) and check_password(password, self.password)
        except (ValueError, KeyError, TypeError):
            good = False
        if not good:
            return self._json(401, {"error": "wrong"})
        key = secrets.token_urlsafe(32)
        with self.lock:
            self.attempts.pop(peer, None)
            self.sessions[key] = now
        return self._json(200, {"ok": True}, **{"Set-Cookie": f"octopus={key}; Max-Age={SESSION_S}; Path=/; HttpOnly; Secure; SameSite=Strict"})

    def _logout(self, key):
        with self.lock:
            self.sessions.pop(key, None)
        return self._json(200, {"ok": True})

    # ---- what can be changed
    def _light(self, body):
        try:
            self.guard.light.set(json.loads(body)["percent"])
        except (ValueError, KeyError, TypeError) as e:
            return self._json(400, {"error": str(e)})
        return self._json(200, self.guard.status())

    def _full(self):
        self.guard.full()
        return self._json(200, self.guard.status())

    # ---- picture and sound
    def _picture(self):
        if not self.guard.watch.enter():
            return self._json(503, {"error": "busy"})
        return 200, {**HEAD, "Content-Type": "multipart/x-mixed-replace; boundary=picture"}, Stream(self._pictures(), self.guard.watch.leave)

    def _pictures(self):
        last = None
        while not self.guard.stopping:
            number, jpeg = self.guard.hardware.picture()
            if jpeg and number != last:
                last = number
                yield b"--picture\r\nContent-Type: image/jpeg\r\nContent-Length: " + str(len(jpeg)).encode() + b"\r\n\r\n" + jpeg + b"\r\n"
            else:
                time.sleep(0.03)
                yield b""   # lets the server notice that nobody is there any more

    def _sound(self):
        """16 bit, one channel, 16 kHz, without a header. Only while a picture runs, so the two viewers are also the limit here."""
        if not self.guard.watch.running:
            return self._json(409, {"error": "picture first"})
        return 200, {**HEAD, "Content-Type": "application/octet-stream"}, Stream(self._pieces())

    def _pieces(self):
        number = self.guard.sound.number
        while self.guard.watch.running:
            new = self.guard.sound.after(number)
            for number, piece in new:
                yield piece
            if not new:
                yield b""


class Stream:
    """An iterator that surely gives its place back, also if the first piece was never sent."""

    def __init__(self, pieces, at_end=lambda: None):
        self.pieces, self.at_end = pieces, at_end

    def __iter__(self):
        return self.pieces

    def close(self):
        self.pieces.close()
        self.at_end()


def handler(app):
    class Handler(BaseHTTPRequestHandler):
        server_version, sys_version, timeout = "octopus", "", 20

        def _do(self, method):
            try:
                size = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                size = -1
            body = b"x" * (BODY_AT_MOST + 1) if not 0 <= size <= BODY_AT_MOST else self.rfile.read(size)
            status, headers, out = app.answer(method, self.path, self.headers, body, self.client_address[0])
            try:
                self.send_response(status)
                for k, v in headers.items():
                    self.send_header(k, v)
                if isinstance(out, bytes):
                    self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                for piece in [out] if isinstance(out, bytes) else out:
                    if piece:
                        self.wfile.write(piece)
            except OSError:   # the phone has gone
                pass
            finally:
                if isinstance(out, Stream):
                    out.close()

        def do_GET(self):
            self._do("GET")

        def do_POST(self):
            self._do("POST")

        def log_message(self, *args):   # nothing about visitors in the log
            pass
    return Handler


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, app, context=None):
        super().__init__(address, handler(app))
        self.context, self.free = context, threading.BoundedSemaphore(CONNECTIONS)

    def process_request(self, request, client_address):
        if not self.free.acquire(blocking=False):
            return self.shutdown_request(request)
        super().process_request(request, client_address)

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.free.release()

    def finish_request(self, request, client_address):
        request.settimeout(20)
        if not self.context:
            return super().finish_request(request, client_address)
        with self.context.wrap_socket(request, server_side=True) as safe:   # in the thread of this visitor, a slow one holds up nobody
            super().finish_request(safe, client_address)

    def handle_error(self, request, client_address):   # aborted connections are normal
        pass


def serve(app, port, certificate, key):
    context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    context.load_cert_chain(certificate, key)
    server = Server(("0.0.0.0", port), app, context)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
