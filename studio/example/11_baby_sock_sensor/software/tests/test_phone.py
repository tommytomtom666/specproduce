"""The phone page: the shipped script runs against the station, without a browser and without sockets."""
import io
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim
import page
import web
from test_station import FORBIDDEN, TOPIC

HOME = "192.168.1.20"


class PhoneTest(unittest.TestCase):
    def setUp(self):
        self.world = sim.World()
        self.addCleanup(self.world.close)
        self.phone = sim.Phone(self.world)

    def assertDead(self):
        self.assertEqual(("No connection", "–"), (self.phone.text("title"), self.phone.text("value")))
        self.assertEqual("", self.phone.trend())
        for words in FORBIDDEN + ("cool", "warm", "measuring"):
            self.assertNotIn(words, self.phone.everything())

    def test_a02_reading_trend_and_notice_reach_the_phone_over_the_station(self):
        self.world.settle(27.5)
        self.phone.run(899)
        self.assertEqual("Measuring on the foot", self.phone.text("title"))
        self.phone.run(11)
        self.assertEqual("Cool foot: please check", self.phone.text("title"))
        self.assertEqual("27.5 °C", self.phone.text("value"))
        self.assertIn("feel the chest", self.phone.text("message"))
        self.assertIn("L", self.phone.trend())
        self.assertIn("steady", self.phone.text("trend_text"))
        self.assertNotIn("bluetooth", (self.phone.html + page.SCRIPT).lower())
        self.assertEqual({"/login", "/", "/app.js", "/state"}, set(self.phone.requests))

    def test_a30_limits_age_and_trend_in_every_state(self):
        for needed in ("adult is nearby", "Not a medical device", "not a baby monitor", "does not prevent SIDS",
                       "chest or the back of the neck"):
            self.assertIn(needed, page.LIMITS)
        self.assertIn(page.LIMITS, self.phone.html)
        self.assertNotIn('"limits"', page.SCRIPT)          # the script never touches the text
        self.world.settle(31)
        self.phone.run(700)
        self.assertRegex(self.phone.text("age"), r"^Last reading \d s ago$")
        self.assertIn("L", self.phone.trend())
        self.world.foot(29)
        self.phone.run(700)         # 4 °C within 10 min would count as a removal
        self.world.foot(27)
        self.phone.run(1000)
        self.assertEqual("Cool foot: please check", self.phone.text("title"))
        self.assertRegex(self.phone.text("age"), r"^Last reading \d s ago$")
        self.assertIn("L", self.phone.trend())
        self.world.in_range = False
        self.phone.run(200)
        self.assertEqual("No connection", self.phone.text("title"))
        self.assertRegex(self.phone.text("age"), r"^Last reading 3 min \d+ s ago$")

    def test_a30_trend_direction(self):
        history = [(t * 60, 31 - t * 0.1) for t in range(20)]
        self.assertEqual("Trend: falling, -1.0 °C in 10 min", page.trend(history, 1140)[3])
        self.assertIn("still collecting", page.trend(history + [None, (1200, 30)], 1200)[3])
        self.assertEqual(2, page.trend(history + [None, (1200, 30)], 1200)[0].count("M"))

    def test_a31_loaded_page_notices_a_dead_station(self):
        self.world.settle(31)
        self.phone.run(10)
        self.assertEqual("31.0 °C", self.phone.text("value"))
        self.world.station = None
        self.phone.run(20)
        self.assertEqual("31.0 °C", self.phone.text("value"))
        self.phone.run(11)
        self.assertDead()
        self.phone.run(3600)
        self.assertDead()
        self.world.start_station()
        self.phone.run(12)
        self.assertEqual("Fitting not confirmed", self.phone.text("title"))

    def test_a31_phone_without_wifi_and_after_sleep(self):
        self.world.settle(31)
        self.phone.run(10)
        self.phone.reachable = False
        self.phone.run(600, asleep=True)
        self.assertEqual("31.0 °C", self.phone.text("value"))     # nothing runs while the phone sleeps
        self.phone.events["visibilitychange"]()                   # but the first event after waking corrects it
        self.assertDead()

    def test_a31_page_expires_with_the_reading_not_only_with_the_station(self):
        self.world.settle(31)
        self.phone.run(10)
        self.world.in_range = False
        self.phone.run(170)
        self.assertEqual("31.0 °C", self.phone.text("value"))
        self.phone.reachable = False
        self.phone.run(12)
        self.assertDead()

    def test_a31_repeated_old_answer_is_no_sign_of_life(self):
        self.world.settle(31)
        view = self.world.view
        self.world.station.view = lambda: view
        self.phone.run(40)
        self.assertDead()

    def test_page_without_script_shows_no_reading(self):
        self.world.settle(31)
        html = self.phone.request("GET", "/")[2].decode()
        self.assertIn("<h1 id=title>No connection</h1><div id=value>–</div>", html)
        self.assertNotIn("31.0", html)

    def test_expired_login_leads_to_the_login_page(self):
        self.phone.cookie = "pod=1.x"
        self.phone.run(6)
        self.assertEqual("/", self.phone.location["href"])
        self.assertDead()


class WebTest(unittest.TestCase):
    def setUp(self):
        self.world = sim.World()
        self.addCleanup(self.world.close)
        self.phone = sim.Phone(self.world)

    def ask(self, method, path, body=b"", address=HOME, **headers):
        return self.world.app.handle(method, path, headers, body, address)

    def test_password_is_required_and_has_no_default(self):
        for password in (None, "", "123456789"):
            with self.assertRaises(ValueError):
                web.App(self.world.station, password, "s", self.world.clock, self.world.clock)

    def test_nothing_without_login(self):
        for method, path in (("GET", "/state"), ("POST", "/session"), ("POST", "/settings")):
            for cookie in ("", "pod=", "pod=9999999999.", "pod=9999999999.é", "pod=9999999999." + "0" * 64):
                self.assertEqual(401, self.ask(method, path, cookie=cookie)[0])
        self.assertIn(b"Password", self.ask("GET", "/")[2])

    def test_forged_cookies_are_rejected(self):
        name, _, value = self.phone.cookie.partition("=")
        expiry, _, mac = value.partition(".")
        later = str(int(expiry) + 1)
        for forged in (later + "." + mac, expiry + ".", expiry + "." + "0" * 64, expiry + ".\u00e9", mac):
            self.assertEqual(401, self.ask("GET", "/state", cookie=name + "=" + forged)[0], forged)
        self.assertEqual(200, self.ask("GET", "/state", cookie=self.phone.cookie)[0])

    def test_cookie_expires(self):
        self.assertEqual(200, self.phone.request("GET", "/state")[0])
        self.world.clock.now += web.COOKIE_S + 1
        self.assertEqual(401, self.phone.request("GET", "/state")[0])

    def test_attempts_are_limited(self):
        right = b"password=" + sim.PASSWORD.encode()
        for _ in range(web.TRIES_PER_ADDRESS):
            self.assertEqual(403, self.ask("POST", "/login", b"password=wrong")[0])
        self.assertEqual(429, self.ask("POST", "/login", right)[0])
        self.assertEqual(303, self.ask("POST", "/login", right, address="192.168.1.21")[0])
        self.world.clock.now += web.TRIES_WINDOW_S
        self.assertEqual(303, self.ask("POST", "/login", right)[0])
        for i in range(web.TRIES_TOTAL):
            self.ask("POST", "/login", b"password=wrong", address="10.0.0.{}".format(i))
        self.assertEqual(429, self.ask("POST", "/login", right)[0])

    def test_only_home_network_and_own_page(self):
        for address in ("8.8.8.8", "2001:4860::1", "", "::ffff:8.8.8.8"):
            self.assertEqual(403, self.ask("GET", "/", address=address)[0], address)
        for address in ("10.1.1.1", "::1", "fe80::1%wlan0", "::ffff:192.168.1.2"):
            self.assertEqual(200, self.ask("GET", "/", address=address)[0], address)
        for origin, status in (("http://evil.example", 403), ("null", 403), ("http://station:8080", 303)):
            self.assertEqual(status, self.ask("POST", "/session", b"action=end", cookie=self.phone.cookie,
                                              origin=origin, host="station:8080")[0])

    def test_session_and_settings_from_the_page(self):
        self.world.run(3)
        self.assertEqual(303, self.phone.request("POST", "/session", b"action=start")[0])
        self.assertEqual("warming_up", self.world.state["name"])
        self.assertEqual(303, self.phone.request("POST", "/session", b"action=end")[0])
        self.assertEqual("off_foot", self.world.state["name"])
        self.assertEqual(303, self.phone.request("POST", "/settings", b"cool_threshold_c=27.5&push_enabled=1")[0])
        self.assertEqual(27.5, self.world.station.values["cool_threshold_c"])
        for body in (b"cool_threshold_c=99", b"cool_threshold_c=nan", b"x=%3Cscript%3E", b"\xff", b"a=1&" * 30):
            self.assertEqual(400, self.phone.request("POST", "/settings", body)[0], body)
        self.assertEqual(400, self.phone.request("POST", "/session", b"action=x")[0])
        self.assertEqual(413, self.phone.request("POST", "/settings", b"x" * 2049)[0])
        self.world.device.usb = True
        self.world.run(3)
        self.assertEqual(409, self.phone.request("POST", "/session", b"action=start")[0])

    def test_topic_and_password_never_appear_on_the_page(self):
        world = sim.World(topic=TOPIC, push_enabled=1)
        self.addCleanup(world.close)
        phone = sim.Phone(world)
        answers = phone.html + phone.request("GET", "/state")[2].decode()
        self.assertNotIn(TOPIC[-32:], answers)
        self.assertNotIn(sim.PASSWORD, answers)

    def raw(self, request):
        """Runs the real request handler on a connection made of memory."""
        class Connection:
            def __init__(self):
                self.out = io.BytesIO()

            def makefile(self, mode, *_):
                return io.BytesIO(request)

            def sendall(self, data):
                self.out.write(data)

            def settimeout(self, _):
                pass
        connection = Connection()
        web.handler(self.world.app)(connection, (HOME, 1), None)
        return connection.out.getvalue().decode()

    def test_request_handler(self):
        cookie = "Cookie: {}\r\n\r\n".format(self.phone.cookie)
        answer = self.raw(("GET /state HTTP/1.1\r\n" + cookie).encode())
        self.assertTrue(answer.startswith("HTTP/1.0 200"), answer)
        self.assertIn("Cache-Control: no-store", answer)
        self.assertIn("No connection", answer)
        body = "password=" + sim.PASSWORD
        answer = self.raw("POST /login HTTP/1.1\r\nContent-Length: {}\r\n\r\n{}".format(len(body), body).encode())
        self.assertIn("303", answer.split("\r\n")[0])
        self.assertIn("HttpOnly; SameSite=Strict", answer)
        for header in ("Content-Length: 2049", "Content-Length: -1", "Content-Length: " + "9" * 50,
                       "Transfer-Encoding: chunked"):
            answer = self.raw("POST /login HTTP/1.1\r\n{}\r\n\r\n".format(header).encode())
            self.assertIn("413", answer.split("\r\n")[0], header)


if __name__ == "__main__":
    unittest.main()
