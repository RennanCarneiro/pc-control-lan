"""Testes das teclas de mídia; nunca toca no teclado real."""
import unittest
from unittest.mock import MagicMock, patch

import media_controls


class MediaControlTests(unittest.TestCase):
    def setUp(self):
        media_controls._LAST_ACTION = 0.0

    def tearDown(self):
        media_controls._LAST_ACTION = 0.0

    def test_allowlist_rejects_arbitrary_keys(self):
        with self.assertRaises(ValueError):
            media_controls.media_command("alt-f4")

    def test_non_windows_has_no_media_controls(self):
        with patch.object(media_controls.sys, "platform", "linux"):
            with self.assertRaises(media_controls.MediaUnavailable):
                media_controls.media_command("next")

    def test_play_pause_emits_keydown_and_keyup(self):
        mock_user32 = MagicMock()
        with patch.object(media_controls.sys, "platform", "win32"):
            with patch.object(media_controls.ctypes, "WinDLL", create=True,
                              return_value=mock_user32):
                with patch("media_controls.time.monotonic", return_value=30.0):
                    media_controls.media_command("play-pause")
        self.assertEqual(mock_user32.keybd_event.call_count, 2)
        self.assertEqual(mock_user32.keybd_event.call_args_list[0].args,
                         (0xB3, 0, 0, 0))
        self.assertEqual(mock_user32.keybd_event.call_args_list[1].args,
                         (0xB3, 0, 0x0002, 0))

    def test_repeated_media_request_is_rejected(self):
        mock_user32 = MagicMock()
        with patch.object(media_controls.sys, "platform", "win32"):
            with patch.object(media_controls.ctypes, "WinDLL", create=True,
                              return_value=mock_user32):
                with patch("media_controls.time.monotonic", return_value=100.0):
                    media_controls.media_command("next")
                    with self.assertRaises(media_controls.MediaUnavailable):
                        media_controls.media_command("next")
        self.assertEqual(mock_user32.keybd_event.call_count, 2)


if __name__ == "__main__":
    unittest.main()
