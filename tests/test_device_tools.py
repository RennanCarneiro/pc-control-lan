"""Regras das ferramentas de desktop, sem alterar o PC real."""
import unittest
from unittest.mock import patch

import device_tools


class DeviceToolsTests(unittest.TestCase):
    def test_clipboard_rejects_empty_nul_and_oversized_text(self):
        for bad in ["", "   ", "a\x00b", "a"*4001]:
            with self.assertRaises(ValueError):
                with patch.object(device_tools.sys, "platform", "win32"):
                    device_tools.write_clipboard_text(bad)

    def test_clipboard_requires_windows(self):
        with patch.object(device_tools.sys, "platform", "linux"):
            with self.assertRaises(device_tools.DeviceUnavailable):
                device_tools.write_clipboard_text("hello")

    def test_monitor_requires_windows(self):
        with patch.object(device_tools.sys, "platform", "linux"):
            with self.assertRaises(device_tools.DeviceUnavailable):
                device_tools.monitor_off()

    def test_screenshot_disabled_by_default_even_on_windows(self):
        with patch.object(device_tools.sys, "platform", "win32"):
            with patch.dict(device_tools.os.environ, {"PC_CONTROL_SCREENSHOT_ENABLED":"0"}):
                with self.assertRaises(device_tools.DeviceUnavailable):
                    device_tools.capture_desktop_jpeg()

    def test_screenshot_not_available_on_non_windows(self):
        with patch.object(device_tools.sys, "platform", "linux"):
            with self.assertRaises(device_tools.DeviceUnavailable):
                device_tools.capture_desktop_jpeg()


if __name__ == "__main__":
    unittest.main()
