"""Agendamentos one-shot: testes com timer falso, sem desligar o ECHO."""
import datetime as dt
import unittest
from unittest.mock import MagicMock, patch

from timed_actions import ScheduleError, TimedActions


class TimedActionsTests(unittest.TestCase):
    def setUp(self):
        self.actions = []
        self.clock = TimedActions(lambda action, apps: self.actions.append((action, apps)))
        self.when = (dt.datetime.now() + dt.timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M")

    def tearDown(self):
        self.clock.stop()

    def test_rejects_arbitrary_action(self):
        with self.assertRaises(ScheduleError):
            self.clock.create(self.when, "powershell", [])

    def test_rejects_unexpected_apps_for_power(self):
        with self.assertRaises(ScheduleError):
            self.clock.create(self.when, "shutdown", ["vscode"])

    def test_rejects_many_or_repeated_routine_apps(self):
        with self.assertRaises(ScheduleError):
            self.clock.create(self.when, "routine", ["a","a"])
        with self.assertRaises(ScheduleError):
            self.clock.create(self.when, "routine", ["a","b","c","d","e"])

    def test_rejects_times_too_soon_and_too_distant(self):
        soon = (dt.datetime.now() + dt.timedelta(seconds=10)).isoformat(timespec="seconds")
        later = (dt.datetime.now() + dt.timedelta(days=2)).isoformat(timespec="seconds")
        for when in [soon,later,"nonsense"]:
            with self.assertRaises(ScheduleError):
                self.clock.create(when, "suspend", [])

    def test_schedule_cancel_and_no_callback_after_cancel(self):
        fake = MagicMock()
        with patch("timed_actions.threading.Timer", return_value=fake):
            state = self.clock.create(self.when, "suspend", [])
            self.assertTrue(state["active"])
            self.assertEqual(state["action"], "suspend")
            self.assertFalse(self.clock.cancel() is False)
            fake.cancel.assert_called_once()
        self.assertFalse(self.clock.status()["active"])
        self.assertEqual(self.actions, [])

    def test_only_one_schedule_and_one_callback(self):
        fake = MagicMock()
        with patch("timed_actions.threading.Timer", return_value=fake):
            self.clock.create(self.when, "routine", ["vscode","brave"])
            with self.assertRaises(ScheduleError):
                self.clock.create(self.when, "shutdown", [])
            token = self.clock._item["token"]
            self.clock._execute(token)
            self.clock._execute(token)
        self.assertEqual(self.actions, [("routine", ["vscode","brave"])])
        self.assertFalse(self.clock.status()["active"])


if __name__ == "__main__":
    unittest.main()
