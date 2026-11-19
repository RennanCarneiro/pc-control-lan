"""Teste do catálogo autorizado sem abrir nenhum programa de verdade."""

import unittest
from pathlib import Path
from unittest.mock import patch

import app_launcher


class ApplicationLauncherTests(unittest.TestCase):
    def setUp(self):
        app_launcher._LAST_LAUNCH.clear()

    def tearDown(self):
        app_launcher._LAST_LAUNCH.clear()

    def test_catalog_contains_only_preapproved_ids(self):
        self.assertEqual(
            set(app_launcher.APPROVED_APPS),
            {"vscode", "spotify", "chrome", "edge", "notepad"},
        )

    def test_unknown_id_is_rejected_without_launching(self):
        with patch("app_launcher.subprocess.Popen") as spawn:
            with self.assertRaises(KeyError):
                app_launcher.launch_approved_app("cmd")
            spawn.assert_not_called()

    def test_missing_application_does_not_spawn_process(self):
        with patch("app_launcher.resolve_app", return_value=None):
            with patch("app_launcher.subprocess.Popen") as spawn:
                with self.assertRaises(app_launcher.ApplicationUnavailable):
                    app_launcher.launch_approved_app("vscode")
                spawn.assert_not_called()

    def test_known_application_starts_without_shell_or_arguments(self):
        executable = Path("C:/Program Files/Microsoft/Edge/Application/msedge.exe")
        with patch("app_launcher.resolve_app", return_value=executable):
            with patch("app_launcher.subprocess.Popen") as spawn:
                result = app_launcher.launch_approved_app("edge")
        self.assertEqual(result, "Microsoft Edge")
        args, kwargs = spawn.call_args
        self.assertEqual(args, ([str(executable)],))
        self.assertIs(kwargs["shell"], False)
        self.assertEqual(kwargs["cwd"], str(executable.parent))

    def test_duplicate_tap_is_rate_limited(self):
        executable = Path("C:/Program Files/Microsoft/Edge/Application/msedge.exe")
        with patch("app_launcher.resolve_app", return_value=executable):
            with patch("app_launcher.subprocess.Popen") as spawn:
                with patch("app_launcher.time.monotonic", return_value=100.0):
                    app_launcher.launch_approved_app("edge")
                    with self.assertRaises(app_launcher.LaunchRateLimited):
                        app_launcher.launch_approved_app("edge")
        spawn.assert_called_once()

    def test_list_does_not_reveal_executable_paths(self):
        with patch("app_launcher.resolve_app", return_value=None):
            apps = app_launcher.list_approved_apps()
        self.assertTrue(apps)
        self.assertTrue(all(set(app) == {"id", "name", "available"} for app in apps))
        self.assertTrue(all(not app["available"] for app in apps))


if __name__ == "__main__":
    unittest.main()
