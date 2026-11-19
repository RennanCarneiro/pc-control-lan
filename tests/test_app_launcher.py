"""Teste do catálogo autorizado sem abrir nenhum programa de verdade."""

import unittest
from pathlib import Path
from unittest.mock import patch

import app_launcher


class ApplicationLauncherTests(unittest.TestCase):
    def setUp(self):
        app_launcher._LAST_LAUNCH.clear()
        app_launcher._LAST_CLOSE.clear()

    def tearDown(self):
        app_launcher._LAST_LAUNCH.clear()
        app_launcher._LAST_CLOSE.clear()

    def test_catalog_contains_only_preapproved_ids(self):
        self.assertGreaterEqual(len(app_launcher.APPROVED_APPS), 48)
        self.assertTrue({
            "brave", "dbeaver", "krita", "matlab", "positron", "qbittorrent",
            "chatgpt", "whatsapp", "calculator", "paint", "game_witcher3"
        }.issubset(app_launcher.APPROVED_APPS))
        self.assertTrue({
            "cmd", "powershell", "regedit", "uninstall", "openvpn", "pc_control"
        }.isdisjoint(app_launcher.APPROVED_APPS))
        self.assertEqual(
            len(app_launcher.APPROVED_APPS), len(set(app_launcher.APPROVED_APPS)),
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
        # Isola Win32 e Microsoft Store: o teste não deve depender dos apps
        # realmente instalados na máquina onde a suíte está sendo executada.
        with patch("app_launcher.resolve_app", return_value=None):
            with patch("app_launcher._approved_windows", return_value={}):
                with patch("app_launcher._installed_aumids", return_value=set()):
                    apps = app_launcher.list_approved_apps()
        self.assertTrue(apps)
        self.assertTrue(all(set(app) == {"id", "name", "available", "running", "can_close", "category", "kind"} for app in apps))
        self.assertTrue(all(not app["available"] and not app["running"] for app in apps))

    def test_running_status_only_when_matching_window_found(self):
        with patch("app_launcher.resolve_app", return_value=Path("C:/any/app.exe")):
            with patch("app_launcher._approved_windows", return_value={"edge": [(1234, 33)]}):
                with patch("app_launcher._installed_aumids", return_value=set()):
                    apps = app_launcher.list_approved_apps()
        by_id = {app["id"]: app for app in apps}
        self.assertTrue(by_id["edge"]["running"])
        self.assertFalse(by_id["spotify"]["running"])

    def test_store_app_detected_only_by_matching_aumid(self):
        aumid = app_launcher.APPROVED_APPS["chatgpt"].aumid
        with patch.object(app_launcher.sys, "platform", "win32"):
            with patch("app_launcher.resolve_app", return_value=None):
                self.assertTrue(app_launcher.app_available("chatgpt", {aumid}))
                self.assertFalse(app_launcher.app_available("chatgpt", {"other!App"}))

    def test_launch_store_app_uses_only_whitelisted_aumid(self):
        aumid = app_launcher.APPROVED_APPS["calculator"].aumid
        with patch("app_launcher.resolve_app", return_value=None):
            with patch("app_launcher._installed_aumids", return_value={aumid}):
                with patch("app_launcher._shell_launch_aumid") as shell:
                    with patch("app_launcher.subprocess.Popen") as spawn:
                        self.assertEqual(
                            app_launcher.launch_approved_app("calculator"), "Calculadora"
                        )
                        shell.assert_called_once_with(aumid)
                        spawn.assert_not_called()

    def test_steam_game_launches_from_fixed_id_not_remote_url(self):
        steam_exe = Path("C:/Program Files (x86)/Steam/steam.exe")

        def resolve(app_id):
            return steam_exe if app_id == "steam" else None

        with patch("app_launcher.resolve_app", side_effect=resolve):
            with patch("app_launcher._installed_aumids",
                       return_value={"steam://rungameid/292030"}):
                with patch("app_launcher.subprocess.Popen") as spawn:
                    name = app_launcher.launch_approved_app("game_witcher3")
        self.assertEqual(name, "The Witcher 3")
        args, kwargs = spawn.call_args
        self.assertEqual(args[0], [str(steam_exe), "-applaunch", "292030"])
        self.assertFalse(kwargs["shell"])

    def test_unregistered_steam_game_is_not_launched(self):
        steam_exe = Path("C:/Program Files (x86)/Steam/steam.exe")
        def resolve(app_id):
            return steam_exe if app_id == "steam" else None
        with patch("app_launcher.resolve_app", side_effect=resolve):
            with patch("app_launcher._installed_aumids", return_value=set()):
                with patch("app_launcher.subprocess.Popen") as spawn:
                    with self.assertRaises(app_launcher.ApplicationUnavailable):
                        app_launcher.launch_approved_app("game_witcher3")
                    spawn.assert_not_called()

    def test_store_app_cannot_be_force_closed(self):
        with self.assertRaises(app_launcher.ApplicationUnavailable):
            app_launcher.close_approved_app("chatgpt")

    def test_unknown_close_is_rejected(self):
        with self.assertRaises(KeyError):
            app_launcher.close_approved_app("powershell")

    def test_close_without_visible_windows_does_not_kill_processes(self):
        with patch.object(app_launcher.sys, "platform", "win32"):
            with patch("app_launcher._approved_windows", return_value={}):
                with patch("app_launcher.psutil.Process") as process:
                    with self.assertRaises(app_launcher.ApplicationUnavailable):
                        app_launcher.close_approved_app("edge")
                    process.assert_not_called()

    def test_close_uses_only_graceful_wm_close(self):
        import ctypes
        from ctypes import wintypes
        from unittest.mock import MagicMock

        executable = Path("C:/Program Files/Microsoft/Edge/Application/msedge.exe")
        user32 = MagicMock()

        def set_window_pid(hwnd, ptr):
            ctypes.cast(ptr, ctypes.POINTER(wintypes.DWORD)).contents.value = 2000
            return 1

        user32.GetWindowThreadProcessId.side_effect = set_window_pid
        user32.PostMessageW.return_value = 1
        process = MagicMock()
        process.name.return_value = "msedge.exe"
        process.exe.return_value = str(executable)

        with patch.object(app_launcher.sys, "platform", "win32"):
            with patch("app_launcher._approved_windows", return_value={"edge": [(2000, 77)]}):
                with patch("app_launcher.resolve_app", return_value=executable):
                    with patch("app_launcher.psutil.Process", return_value=process):
                        with patch.object(app_launcher.ctypes, "WinDLL", create=True, return_value=user32):
                            name, count = app_launcher.close_approved_app("edge")

        self.assertEqual((name, count), ("Microsoft Edge", 1))
        user32.PostMessageW.assert_called_once_with(77, 0x0010, 0, 0)
        process.terminate.assert_not_called()
        process.kill.assert_not_called()


if __name__ == "__main__":
    unittest.main()
