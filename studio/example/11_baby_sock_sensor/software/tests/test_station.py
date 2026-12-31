import json
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim
import monitor
import page
import push
import protocol
import settings

TOPIC = "https://push.example/0123456789abcdef0123456789abcdef"
FORBIDDEN = ("too cold", "all fine", "all clear", "all-clear", "everything is", "healthy", "fever", "hypotherm")


class Feed:
    """Gives exact temperatures straight to the decision logic, without rounding of the sensors."""

    def __init__(self, **changes):
        self.values = dict(settings.defaults(), **changes)
        self.monitor = monitor.Monitor(self.values)
        self.now = 500.0
        self.seq = 0
        self.packet = {}

    def send(self, foot, **changes):
        self.seq += 1
        self.packet = dict({"pod": 7, "boot": 1, "seq": self.seq, "sample_seq": self.seq,
                            "uptime_ds": int(self.now * 10), "age_ds": 0, "contact": "settled", "charging": False,
                            "fault": None, "inner": 30.0, "outer": 18.0, "foot": foot,
                            "error_c": None if foot is None else 0.2}, **changes)
        return self.monitor.receive(protocol.encode(self.packet), self.now)

    def go(self, foot, seconds, **changes):
        """Samples every 10 s. The last one is exactly `seconds` after the current time."""
        for _ in range(int(seconds / 10)):
            self.now += 10
            self.send(foot, **changes)

    def settle(self, foot):
        self.monitor.start_session(self.now)
        self.send(foot)
        self.go(foot, self.values["warmup_min"] * 60)
        assert self.name == "on_foot", self.name

    @property
    def state(self):
        return self.monitor.state(self.now)

    @property
    def name(self):
        return self.state["name"]

    @property
    def notice(self):
        return self.state["notice"]


class WorldTest(unittest.TestCase):
    def make(self, **options):
        world = sim.World(**options)
        self.addCleanup(world.close)
        return world

    def assertHonest(self, text):
        for words in FORBIDDEN:
            self.assertNotIn(words, text.lower())


class CoolAndWarm(WorldTest):
    def check_cool(self, world, foot):
        world.settle(foot)
        world.run(14 * 60)
        self.assertEqual(("on_foot", None), (world.state["name"], world.state["notice"]))
        self.assertEqual("Measuring on the foot", world.view["title"])
        world.run(49)
        self.assertIsNone(world.state["notice"])
        world.run(11)
        self.assertEqual(("on_foot", "cool"), (world.state["name"], world.state["notice"]))
        view = world.view
        self.assertIn("feel the chest or the back of the neck", view["message"])
        self.assertIn("steady", view["trend_text"])
        self.assertIn("L", view["trend_path"])
        self.assertHonest(json.dumps(view))

    def test_a25_cool_notice_after_15_minutes_at_27_5(self):
        self.check_cool(self.make(), 27.5)

    def test_a25_settled_cold_foot_at_18_is_not_off_foot(self):
        self.check_cool(self.make(), 18.0)

    def test_a25_threshold_corners(self):
        for threshold in (24.0, 28.0, 32.0):
            for foot, expected in ((threshold - 0.01, "cool"), (threshold, None)):
                feed = Feed(cool_threshold_c=threshold)
                feed.settle(foot)
                feed.go(foot, 890)
                self.assertIsNone(feed.notice)
                feed.go(foot, 10)
                self.assertEqual(expected, feed.notice, (threshold, foot))

    def test_a25_delay_corners_and_interruption(self):
        for minutes in (5.0, 60.0):
            feed = Feed(message_delay_min=minutes)
            feed.settle(27)
            feed.go(27, minutes * 60 - 10)
            self.assertIsNone(feed.notice)
            feed.go(28, 10)                 # one reading at the threshold: not continuous
            feed.go(27, minutes * 60)
            self.assertIsNone(feed.notice)
            feed.go(27, 10)
            self.assertEqual("cool", feed.notice)
            feed.go(28.5, 10)
            self.assertIsNone(feed.notice)

    def test_a26_warm_note_after_15_minutes(self):
        world = self.make()
        world.settle(36.7)
        world.run(14 * 60 + 49)
        self.assertIsNone(world.state["notice"])
        world.run(11)
        self.assertEqual("warm", world.state["notice"])
        message = world.view["message"]
        self.assertIn("check on the baby", message)
        self.assertIn("feel the chest", message)
        self.assertHonest(message)

    def test_a26_threshold_corners(self):
        for threshold in (35.0, 36.5, 38.0):
            for foot, expected in ((threshold + 0.01, "warm"), (threshold, None)):
                feed = Feed(warm_threshold_c=threshold)
                feed.settle(foot)
                feed.go(foot, 890)
                self.assertIsNone(feed.notice)
                feed.go(foot, 10)
                self.assertEqual(expected, feed.notice, (threshold, foot))


class Contact(WorldTest):
    def assertSilent(self, world, name, title):
        self.assertEqual((name, None, None), tuple(world.state[k] for k in ("name", "notice", "band")))
        self.assertEqual(title, world.view["title"])
        self.assertHonest(json.dumps(world.view))

    def test_a27_unconfirmed_pod_never_gives_a_notice(self):
        world = self.make()
        world.foot(20)
        world.run(3600)
        self.assertSilent(world, "not_confirmed", "Fitting not confirmed")

    def test_a27_low_reading_during_warm_up(self):
        world = self.make(message_delay_min=5, warmup_min=30)
        world.foot(20)
        world.station.start_session()
        world.run(30 * 60)
        self.assertSilent(world, "warming_up", "Warming up")
        world.run(1)
        self.assertEqual("on_foot", world.state["name"])

    def test_a27_heating_up_after_fitting_prolongs_the_warm_up(self):
        feed = Feed()
        feed.monitor.start_session(feed.now)
        feed.go(20, 60)
        feed.go(30, 10)
        self.assertEqual("warming_up", feed.name)
        feed.go(30, 900)
        self.assertEqual("warming_up", feed.name)
        feed.go(30, 60)
        self.assertEqual("on_foot", feed.name)

    def test_a27_session_ended_by_the_adult(self):
        world = self.make(message_delay_min=5)
        world.settle(20)
        world.station.end_session()
        world.run(20 * 60)
        self.assertSilent(world, "off_foot", "Off foot")

    def test_a27_removal_step_stays_uncertain_until_confirmed(self):
        world = self.make(message_delay_min=5)
        world.settle(31)
        world.foot(22)
        world.run(12)
        self.assertSilent(world, "contact_uncertain", "Contact uncertain")
        world.run(40 * 60)
        self.assertSilent(world, "contact_uncertain", "Contact uncertain")
        world.settle(22)
        world.run(300)
        self.assertEqual("cool", world.state["notice"])

    def test_a27_slow_removal_without_button(self):
        """Complete chain: every time constant from 100 to 700 s ends in contact uncertain, never in a notice."""
        for constant in (100, 250, 400, 700):
            world = self.make()
            world.settle(32)
            notices = set()
            world.take_off(constant, 20, 600, lambda: notices.add(world.state["notice"]))
            self.assertSilent(world, "contact_uncertain", "Contact uncertain")
            world.take_off(constant, 20, 3000, lambda: notices.add(world.state["notice"]))
            self.assertSilent(world, "contact_uncertain", "Contact uncertain")
            self.assertEqual({None}, notices, constant)

    def cool_down(self, feed, foot, room, constant, seconds):
        """Removal in the least favourable case: the outer sensor is at room temperature from the start."""
        for t in range(10, seconds + 1, 10):
            gap = (foot - room) / 1.1 * math.exp(-t / constant)
            feed.go(room + 1.1 * gap, 10, inner=room + gap, outer=room)
            self.assertIsNone(feed.notice, (foot, room, constant, t, feed.values))

    def test_a27_slow_removal_for_all_rooms_and_settings(self):
        for changes in ({}, {"contact_step_c": 6.0}, {"contact_step_c": 1.0}, {"message_delay_min": 9.0}):
            for foot in (28.0, 30.0, 33.0, 36.0):
                for room in (16.0, 20.0, 22.8, 25.0):
                    for constant in (100, 250, 400, 700):
                        feed = Feed(**changes)
                        feed.monitor.start_session(feed.now)
                        inner = room + (foot - room) / 1.1
                        feed.go(foot, 910, inner=inner, outer=room)
                        self.assertEqual("on_foot", feed.name)
                        self.cool_down(feed, foot, room, constant, 3600)
                        self.assertEqual("contact_uncertain", feed.name, (foot, room, constant, changes))

    def test_a27_slow_removal_during_warm_up(self):
        feed = Feed()
        feed.monitor.start_session(feed.now)
        feed.go(32, 300, inner=30.9, outer=20.0)
        self.cool_down(feed, 32, 20, 400, 3600)
        self.assertEqual("contact_uncertain", feed.name)

    def test_a27_removal_during_a_radio_gap(self):
        feed = Feed()
        feed.settle(30)
        feed.now += 3600
        feed.send(27.5, inner=27.5, outer=27.3)
        self.assertEqual("contact_uncertain", feed.name)

    def test_a27_slowly_cooling_foot_still_gets_the_notice(self):
        feed = Feed()
        feed.settle(30)
        for i in range(1, 361):                  # 4 °C in one hour, still clearly warmer than the outside
            foot = 30 - i / 90
            feed.go(foot, 10, inner=foot - 0.7, outer=19.0)
            self.assertEqual("on_foot", feed.name)
        self.assertEqual("cool", feed.notice)

    def test_a27_blanket_over_the_pod_is_no_removal(self):
        feed = Feed()
        feed.settle(31)
        for i in range(100):
            feed.go(31, 10, inner=31.0, outer=min(30.8, 20 + i * 0.2))
        self.assertEqual("on_foot", feed.name)

    def test_a27_step_limits(self):
        for step in (1.0, 3.0, 6.0):
            for change, expected in ((step, "on_foot"), (step + 0.01, "contact_uncertain")):
                feed = Feed(contact_step_c=step)
                feed.settle(31)
                feed.go(31 - change, 10)
                self.assertEqual(expected, feed.name, (step, change))

    def test_a27_unstable_contact(self):
        feed = Feed()
        feed.settle(30)
        for foot in (29, 30, 29, 30):
            feed.go(foot, 10)
        self.assertEqual("contact_uncertain", feed.name)

    def test_a27_uncertainty_reported_by_the_pod(self):
        feed = Feed()
        feed.settle(20)
        feed.go(20, 10, contact="contact_uncertain")
        feed.go(20, 3600)
        self.assertEqual(("contact_uncertain", None), (feed.name, feed.notice))

    def test_a27_stable_cold_foot_remains_eligible(self):
        feed = Feed()
        feed.settle(16)
        feed.go(16, 900)
        self.assertEqual(("on_foot", "cool"), (feed.name, feed.notice))

    def test_fitting_is_refused_while_charging(self):
        world = self.make()
        world.device.usb = True
        world.run(3)
        with self.assertRaises(monitor.Refused):
            world.station.start_session()


class Freshness(WorldTest):
    def test_a28_no_connection_after_180_seconds(self):
        for foot in (31, 27):
            feed = Feed(message_delay_min=5)
            feed.settle(foot)
            feed.go(foot, 300)
            notice = feed.notice
            feed.now += 179
            view = page.view(feed.state, feed.monitor.history, feed.now, "", [])
            self.assertEqual(("on_foot", notice), (feed.name, feed.notice))
            self.assertEqual(179, view["age_s"])
            self.assertIn("this reading is old", view["detail"])
            feed.now += 2
            view = page.view(feed.state, feed.monitor.history, feed.now, "", [])
            self.assertEqual(("no_connection", None), (feed.name, feed.notice))
            self.assertEqual(("No connection", "–"), (view["title"], view["value"]))
            self.assertHonest(json.dumps(view))
            feed.send(foot)                      # recovers, but with a new warm-up
            self.assertEqual("warming_up", feed.name)

    def test_a28_setting_corners(self):
        for limit in (60.0, 600.0):
            feed = Feed(stale_after_s=limit)
            feed.settle(31)
            feed.now += limit - 1
            self.assertEqual("on_foot", feed.name)
            feed.now += 1
            self.assertEqual("no_connection", feed.name)

    def test_a28_copies_and_broken_packets_do_not_count_as_life(self):
        feed = Feed()
        feed.settle(31)
        good = protocol.encode(feed.packet)
        for _ in range(19):
            feed.now += 10
            self.assertFalse(feed.monitor.receive(good, feed.now))
            self.assertFalse(feed.monitor.receive(good[:-1] + b"\0\0", feed.now))
            self.assertFalse(feed.monitor.receive(b"", feed.now))
        self.assertEqual("no_connection", feed.name)

    def test_a28_heartbeat_without_new_sample_does_not_refresh_the_reading(self):
        feed = Feed()
        feed.settle(31)
        for age in range(10, 200, 10):
            feed.now += 10
            feed.send(31, sample_seq=1000, age_ds=age * 10)
        self.assertEqual("no_connection", feed.name)

    def test_a28_station_without_any_packet(self):
        world = self.make()
        world.in_range = False
        world.run(5)
        self.assertEqual("No connection", world.view["title"])

    def test_precedence_of_charge_over_fault_and_stale_over_all(self):
        feed = Feed()
        feed.settle(31)
        feed.go(None, 10, charging=True, fault="communication")
        self.assertEqual("charging", feed.name)
        feed.now += 181
        self.assertEqual("no_connection", feed.name)

    def test_jump_across_a_radio_gap_needs_confirmation(self):
        feed = Feed()
        feed.settle(31)
        feed.now += 600
        feed.send(22)
        self.assertEqual("contact_uncertain", feed.name)

    def test_foreign_pod_is_ignored(self):
        feed = Feed()
        feed.settle(31)
        feed.now += 10
        self.assertFalse(feed.send(20, pod=8))
        self.assertEqual(31, feed.state["temperature"])

    def test_restarted_pod_warms_up_again(self):
        for change in ({"boot": 2, "uptime_ds": 10}, {"uptime_ds": 10}):
            feed = Feed()
            feed.settle(31)
            feed.now += 10
            self.assertTrue(feed.send(31, **change))
            self.assertEqual("warming_up", feed.name)

    def test_sequence_number_overflow(self):
        feed = Feed()
        feed.settle(31)
        feed.seq = 65534
        for _ in range(4):
            feed.now += 10
            self.assertTrue(feed.send(31))
        self.assertEqual("on_foot", feed.name)


class SensorFault(WorldTest):
    def test_a29_fault_ends_notices_and_decisions(self):
        for foot in (20, 37, 31):
            world = self.make(message_delay_min=5)
            world.settle(foot)
            world.run(301)
            self.assertEqual({20: "cool", 37: "warm", 31: None}[foot], world.state["notice"])
            world.device.broken = {0x48}
            world.run(12)
            view = world.view
            self.assertEqual(("sensor_fault", None, None),
                             tuple(world.state[k] for k in ("name", "notice", "band")))
            self.assertEqual(("Sensor fault", "–"), (view["title"], view["value"]))
            self.assertIn("does not answer", view["message"])
            self.assertHonest(json.dumps(view))
            world.run(600)
            self.assertEqual("sensor_fault", world.state["name"])     # heartbeat: no "no connection"
            world.device.broken = set()
            world.run(12)
            self.assertEqual(("on_foot", None), (world.state["name"], world.state["notice"]))

    def test_a29_every_fault_has_a_text(self):
        for fault in protocol.FAULTS[1:]:
            feed = Feed()
            feed.go(None, 10, fault=fault)
            self.assertIn(page.FAULTS[fault], page.text_of(feed.state))


class PushTest(WorldTest):
    def test_a31_off_by_default(self):
        self.assertEqual(0, settings.defaults()["push_enabled"])
        for options in ({}, {"topic": TOPIC}, {"push_enabled": 1}):
            world = self.make(**options)
            world.settle(20)
            world.run(1000)
            self.assertEqual("cool", world.state["notice"])
            self.assertEqual([], world.pushed, options)
            self.assertIn("Push is off", world.view["notes"])

    def test_a31_message_has_only_state_and_temperature(self):
        world = self.make(topic=TOPIC, push_enabled=1)
        world.settle(27)
        world.pushed.clear()
        world.run(1000)
        self.assertEqual(1, len(world.pushed))
        address, text = world.pushed[0]
        self.assertEqual(TOPIC, address)
        self.assertEqual("Cool foot: please check. Foot estimate 27.0 °C. " + page.STATES["cool"][1], text)
        self.assertHonest(text)

    def test_a31_identifying_topics_are_rejected(self):
        self.assertEqual("", push.check_address("  "))
        self.assertEqual(TOPIC, push.check_address(TOPIC))
        for bad in ("emma", "https://push.example/emma-sock", TOPIC + "emma", TOPIC[:-1], TOPIC + "?title=emma",
                    TOPIC.replace("https", "http"), TOPIC.replace("https://", "https://emma:x@"), "file:///etc/passwd"):
            with self.assertRaises(ValueError, msg=bad):
                push.check_address(bad)
        world = self.make(topic="https://push.example/emma-sock", push_enabled=1)
        world.settle(20)
        world.run(1000)
        self.assertEqual([], world.pushed)
        self.assertNotIn("emma", world.view["notes"])
        self.assertIn("no name", world.view["notes"])

    def test_a31_network_loss_changes_no_state_and_message_follows(self):
        world = self.make(topic=TOPIC, push_enabled=1)
        world.settle(20)
        world.pushed.clear()
        world.network = False
        world.run(1000)
        self.assertEqual("cool", world.state["notice"])
        self.assertIn("Push unavailable", world.view["notes"])
        world.in_range = False
        world.run(181)
        self.assertEqual("no_connection", world.state["name"])     # attempts do not extend freshness
        world.network = True
        world.run(301)
        self.assertEqual(["No connection"], [text.split(".")[0] for _, text in world.pushed])
        self.assertNotIn("unavailable", world.view["notes"])

    def test_push_retries_get_rarer(self):
        sender, times = push.Push(TOPIC), []
        sender.set("cool", "x")
        for now in range(2000):
            job = sender.next(now)
            if job:
                times.append(now)
                sender.done(job[0], False, now)
        self.assertEqual([0, 10, 30, 70, 150, 310, 610, 910, 1210, 1510, 1810], times)


class StationTest(WorldTest):
    def test_settings_survive_restart_and_reset_the_timer(self):
        world = self.make()
        world.settle(27)
        world.run(800)
        world.station.change({"cool_threshold_c": "29,5", "message_delay_min": "5"})
        self.assertIsNone(world.state["band"])
        world.run(290)
        self.assertIsNone(world.state["notice"])
        world.run(21)
        self.assertEqual("cool", world.state["notice"])
        world.start_station()
        self.assertEqual(29.5, world.station.values["cool_threshold_c"])
        world.run(3)
        self.assertEqual("not_confirmed", world.state["name"])     # after a power cut nothing is assumed

    def test_invalid_change_changes_nothing(self):
        world = self.make()
        before = dict(world.station.values)
        for bad in ({"cool_threshold_c": "33"}, {"cool_threshold_c": "29", "warmup_min": "x"},
                    {"sample_interval_s": "5"}, {"unknown": "1"}):
            with self.assertRaises(ValueError):
                world.station.change(bad)
        self.assertEqual(before, world.station.values)

    def test_damaged_settings_file(self):
        world = self.make(topic=TOPIC, push_enabled=1)
        for content in ("", "{\"cool_thr", "[]", "\0\0\0", '{"cool_threshold_c": 99, "push_enabled": 1}'):
            with open(world.station.path, "w") as file:
                file.write(content)
            world.start_station()
            self.assertEqual(settings.defaults(), world.station.values, content)
            self.assertIn("damaged", world.view["notes"])
        world.station.change({"push_enabled": "1"})
        self.assertNotIn("damaged", world.view["notes"])

    def test_failed_storage_keeps_the_old_values(self):
        world = self.make()
        world.station.path = os.path.join(world.folder.name, "missing", "settings.json")
        with self.assertRaises(OSError):
            world.station.change({"cool_threshold_c": "30"})
        self.assertEqual(28, world.station.values["cool_threshold_c"])

    def test_receiver_is_restarted_and_a_stuck_one_is_noticed(self):
        world = self.make()
        station, clock = world.station, world.clock
        station.scan_started()
        clock.now += 119
        self.assertTrue(station.keep_scanning())
        clock.now += 1
        self.assertFalse(station.keep_scanning())
        station.scan_failed()
        self.assertIn("Bluetooth receiver", world.view["notes"])
        station.scan_started()
        self.assertTrue(station.keep_scanning())
        self.assertNotIn("Bluetooth receiver", world.view["notes"])
        clock.now += 181
        self.assertFalse(station.alive())

    def test_log_contains_no_topic_and_no_temperature(self):
        world = self.make(topic=TOPIC, push_enabled=1)
        world.network = False
        with self.assertLogs("station") as logs:
            world.settle(27.3)
            world.run(1000)
        text = "\n".join(logs.output)
        self.assertIn("State: cool", text)
        self.assertIn("Push failed", text)
        self.assertNotIn("push.example", text)
        self.assertNotIn("27.3", text)


if __name__ == "__main__":
    unittest.main()
