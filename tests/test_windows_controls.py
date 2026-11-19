"""Testes puros do controle de áudio (não alteram o volume do PC)."""

from contextlib import contextmanager
import unittest
from unittest.mock import patch

import windows_controls


class FakeEndpoint:
    def __init__(self, scalar=0.5, mute=False):
        self.scalar = scalar
        self.mute = mute

    def GetMasterVolumeLevelScalar(self):
        return self.scalar

    def SetMasterVolumeLevelScalar(self, value, _):
        self.scalar = value

    def GetMute(self):
        return self.mute

    def SetMute(self, value, _):
        self.mute = bool(value)


@contextmanager
def fake_endpoint(endpoint):
    yield endpoint


class AudioControlsTest(unittest.TestCase):
    def test_get_volume_state(self):
        endpoint = FakeEndpoint(scalar=0.4)
        with patch("windows_controls.audio_endpoint", lambda: fake_endpoint(endpoint)):
            self.assertEqual(windows_controls.get_volume_state(), {"level": 40, "muted": False})

    def test_volume_up_by_five(self):
        endpoint = FakeEndpoint(scalar=0.5)
        with patch("windows_controls.audio_endpoint", lambda: fake_endpoint(endpoint)):
            state = windows_controls.change_volume("up")
        self.assertEqual(state["level"], 55)

    def test_volume_down_is_clamped_to_zero(self):
        endpoint = FakeEndpoint(scalar=0.02)
        with patch("windows_controls.audio_endpoint", lambda: fake_endpoint(endpoint)):
            state = windows_controls.change_volume("down")
        self.assertEqual(state["level"], 0)

    def test_volume_up_unmutes(self):
        endpoint = FakeEndpoint(scalar=0.5, mute=True)
        with patch("windows_controls.audio_endpoint", lambda: fake_endpoint(endpoint)):
            state = windows_controls.change_volume("up")
        self.assertFalse(state["muted"])

    def test_toggle_mute_both_directions(self):
        endpoint = FakeEndpoint()
        with patch("windows_controls.audio_endpoint", lambda: fake_endpoint(endpoint)):
            self.assertTrue(windows_controls.change_volume("toggle-mute")["muted"])
            self.assertFalse(windows_controls.change_volume("toggle-mute")["muted"])

    def test_rejects_unlisted_volume_action(self):
        with self.assertRaises(ValueError):
            windows_controls.change_volume("execute")


if __name__ == "__main__":
    unittest.main()
