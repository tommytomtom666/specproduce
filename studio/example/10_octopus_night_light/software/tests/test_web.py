import json

import web
from simulated import PASSWORD, Case


class Web(Case):
    def ask(self, method, path, data=None, cookie="", peer="10.0.0.5", **headers):
        body = data if isinstance(data, bytes) else json.dumps(data).encode() if data is not None else b""
        return self.app.answer(method, path, {"X-Octopus": "1", "Cookie": cookie, **headers}, body, peer)

    def login(self, password=PASSWORD, **more):
        status, headers, _ = self.ask("POST", "/login", {"password": password}, **more)
        return status, headers.get("Set-Cookie", "").split(";")[0]

    def test_a65_nothing_without_a_session(self):
        """Status, picture, sound, light, charge, logout and unknown addresses refuse without a login and with an invented cookie"""
        for cookie in ("", "octopus=invented", "octopus=", "\x00;=;"):
            for method, path in (("GET", "/status"), ("GET", "/picture"), ("GET", "/sound"), ("POST", "/light"), ("POST", "/full"), ("POST", "/logout"), ("GET", "/../password"), ("GET", "/state.json")):
                self.assertEqual(self.ask(method, path, {"percent": 1}, cookie)[0], 401, path)
        self.assertEqual(self.guard.watch.viewers, 0)
        self.assertNotIn(self.app.password.encode(), self.ask("GET", "/")[2])

    def test_a65_right_password_opens_everything(self):
        """After the login the status comes and the light can be set, after the logout no more"""
        status, cookie = self.login()
        self.assertEqual(status, 200)
        self.assertEqual(self.ask("GET", "/status", cookie=cookie)[0], 200)
        self.assertEqual(self.ask("POST", "/light", {"percent": 55}, cookie)[0], 200)
        self.assertEqual(self.guard.light.percent, 55)
        self.ask("POST", "/logout", cookie=cookie)
        self.assertEqual(self.ask("GET", "/status", cookie=cookie)[0], 401)

    def test_a65_cookie_is_protected(self):
        """The cookie is only sent encrypted, only to this page, and no script can read it"""
        head = self.ask("POST", "/login", {"password": PASSWORD})[1]["Set-Cookie"]
        for x in ("HttpOnly", "Secure", "SameSite=Strict"):
            self.assertIn(x, head)

    def test_a65_five_wrong_passwords_block_for_five_minutes(self):
        """The sixth attempt is refused even with the right password, after 5 minutes it works again, others are not blocked"""
        for _ in range(5):
            self.assertEqual(self.login("wrong")[0], 401)
        self.assertEqual(self.login()[0], 429)
        self.assertEqual(self.login(peer="10.0.0.6")[0], 200)
        self.now += 299
        self.assertEqual(self.login()[0], 429)
        self.now += 2
        self.assertEqual(self.login()[0], 200)

    def test_a65_strange_input_is_refused(self):
        """Too large, no JSON, wrong type, wrong value, without the header of the page"""
        cookie = self.login()[1]
        self.assertEqual(self.ask("POST", "/light", b"x" * 1001, cookie)[0], 413)
        for data in (b"", b"{", b"[]", b"1", b'{"percent": "9"}', b'{"percent": 1e999}', b'{"percent": 101}', b"\xff"):
            self.assertEqual(self.ask("POST", "/light", data, cookie)[0], 400, data)
        for data in (b"", b"[]", b'{"password": 5}', b'{"password": null}'):
            self.assertEqual(self.ask("POST", "/login", data, peer=str(data))[0], 401, data)
        self.assertEqual(self.app.answer("POST", "/light", {"Cookie": cookie}, b'{"percent": 1}', "10.0.0.5")[0], 403)
        self.assertEqual(self.guard.light.percent, 30)

    def test_a65_without_a_set_password_nobody_gets_in(self):
        """An empty or damaged password file opens nothing"""
        for stored in ("", "abc", "00:", ":"):
            self.app.password = stored
            for password in ("", "abc", PASSWORD):
                self.assertEqual(self.login(password, peer=stored + password)[0], 401)

    def test_a65_session_ends(self):
        """After seven days a new login is necessary"""
        cookie = self.login()[1]
        self.now += web.SESSION_S + 1
        self.assertEqual(self.ask("GET", "/status", cookie=cookie)[0], 401)

    def test_picture_gives_its_place_back(self):
        """Also if the phone is gone before the first picture"""
        cookie = self.login()[1]
        first = self.ask("GET", "/picture", cookie=cookie)[2]
        self.ask("GET", "/picture", cookie=cookie)
        self.assertEqual(self.ask("GET", "/picture", cookie=cookie)[0], 503)
        first.close()
        self.assertEqual(self.guard.watch.viewers, 1)
        self.run_for(3)
        self.assertIn(b"image/jpeg", next(iter(self.ask("GET", "/picture", cookie=cookie)[2])))
