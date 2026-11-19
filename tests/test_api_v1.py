"""Testes de rotas sem executar comandos reais no ECHO.

Exige a dependência de desenvolvimento httpx (requirements-dev.txt).
"""
import time
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import main


class ApiSecurityTests(unittest.TestCase):
    def setUp(self):
        self.token = "integration-test-only-token"
        main.SESSIONS[self.token] = time.monotonic() + 120
        self.client = TestClient(main.app, base_url="https://192.168.101.6:8765")
        self.client.cookies.set(main.COOKIE_NAME, self.token)

    def tearDown(self):
        self.client.close()
        main.SESSIONS.pop(self.token, None)

    def test_advanced_metrics_require_login(self):
        outsider = TestClient(main.app, base_url="https://192.168.101.6:8765")
        try:
            response = outsider.get("/api/advanced-status")
            self.assertEqual(response.status_code, 401)
        finally:
            outsider.close()

    def test_advanced_metrics_return_only_mocked_summary(self):
        expected = {"network": {"download_kbps": 2.0, "upload_kbps": 1.0},
                    "gpu": None, "cpu_temperature_c": None,
                    "processes": {"top_cpu": [], "top_memory": []}}
        with patch("main.advanced_snapshot", return_value=expected):
            response = self.client.get("/api/advanced-status")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), expected)

    def test_media_rejects_missing_csrf_header(self):
        response = self.client.post("/api/media/next")
        self.assertEqual(response.status_code, 403)

    def test_media_rejects_unlisted_command(self):
        with patch("main.media_command") as command:
            response = self.client.post("/api/media/alt-f4",
                                        headers={"X-PC-Panel": "1"})
        self.assertEqual(response.status_code, 404)
        command.assert_not_called()

    def test_media_uses_allowed_key_only(self):
        with patch("main.media_command") as command:
            response = self.client.post("/api/media/play-pause",
                                        headers={"X-PC-Panel": "1"})
        self.assertEqual(response.status_code, 200)
        command.assert_called_once_with("play-pause")

    def test_media_requires_https(self):
        http = TestClient(main.app, base_url="http://192.168.101.6:8765")
        try:
            http.cookies.set(main.COOKIE_NAME, self.token)
            response = http.post("/api/media/next",
                                 headers={"X-PC-Panel": "1"})
            self.assertEqual(response.status_code, 403)
        finally:
            http.close()

    def test_cross_origin_post_is_rejected(self):
        with patch("main.media_command") as command:
            response = self.client.post(
                "/api/media/next",
                headers={"X-PC-Panel": "1", "Origin": "https://evil.example"},
            )
        self.assertEqual(response.status_code, 403)
        command.assert_not_called()

    def test_pages_have_no_inline_scripts_or_retry_handlers(self):
        index = (main.BASE_DIR / "frontend" / "index.html").read_text(encoding="utf-8")
        offline = (main.BASE_DIR / "frontend" / "offline.html").read_text(encoding="utf-8")
        self.assertNotIn("<script>", index)
        self.assertNotIn("<style>", offline)
        self.assertNotIn("onclick=", offline)
        self.assertIn('src="/static/theme-init.js?v=1"', index)
        self.assertIn('src="/static/offline.js?v=1"', offline)

    def test_storage_and_history_require_authentication(self):
        outsider = TestClient(main.app, base_url="https://192.168.101.6:8765")
        try:
            self.assertEqual(outsider.get("/api/storage").status_code, 401)
            self.assertEqual(outsider.get("/api/history").status_code, 401)
        finally:
            outsider.close()

    def test_storage_and_history_return_only_summaries(self):
        drives = [{"drive":"C:","total_gb":100,"free_gb":30,
                   "used_gb":70,"used_percent":70,"warning":False}]
        points = [{"timestamp":123456,"cpu":20.0,"ram":40.0,
                   "gpu":None,"cpu_temp":53.0}]
        with patch("main.storage_snapshot",return_value=drives):
            self.assertEqual(self.client.get("/api/storage").json()["drives"],drives)
        with patch.object(main.HISTORY,"history",return_value=points) as history:
            data=self.client.get("/api/history?hours=6").json()
        self.assertEqual(data["points"],points)
        history.assert_called_once_with(6)
        self.assertEqual(self.client.get("/api/history?hours=50").status_code,422)

    def test_clipboard_requires_csrf_https_and_valid_text(self):
        with patch("main.write_clipboard_text") as write:
            self.assertEqual(self.client.post(
                "/api/tools/clipboard",json={"text":"teste"}
            ).status_code,403)
            response=self.client.post(
                "/api/tools/clipboard",json={"text":"texto de teste"},
                headers={"X-PC-Panel":"1"}
            )
            self.assertEqual(response.status_code,200)
            write.assert_called_once_with("texto de teste")
        http=TestClient(main.app,base_url="http://192.168.101.6:8765")
        try:
            http.cookies.set(main.COOKIE_NAME,self.token)
            self.assertEqual(http.post(
                "/api/tools/clipboard",json={"text":"abc"},
                headers={"X-PC-Panel":"1"}
            ).status_code,403)
        finally:
            http.close()

    def test_monitor_off_requires_auth_and_csrf(self):
        with patch("main.monitor_off") as off:
            self.assertEqual(self.client.post("/api/tools/monitor-off").status_code,403)
            response=self.client.post(
                "/api/tools/monitor-off",headers={"X-PC-Panel":"1"}
            )
            self.assertEqual(response.status_code,200)
            off.assert_called_once()

    def test_screenshot_disabled_by_default_and_never_cached(self):
        with patch("main.capture_desktop_jpeg",
                   side_effect=main.DeviceUnavailable("Captura desativada")):
            response=self.client.post(
                "/api/tools/screenshot",headers={"X-PC-Panel":"1"}
            )
        self.assertEqual(response.status_code,503)
        with patch("main.capture_desktop_jpeg",return_value=b"JPEG bytes"):
            response=self.client.post(
                "/api/tools/screenshot",headers={"X-PC-Panel":"1"}
            )
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.headers["content-type"],"image/jpeg")
        self.assertEqual(response.headers["cache-control"],"no-store")
        self.assertEqual(response.content,b"JPEG bytes")
        self.assertIn("blob:",response.headers["content-security-policy"])

    def test_schedule_rejects_unapproved_apps(self):
        with patch.object(main.SCHEDULER,"create") as create:
            response=self.client.post(
                "/api/schedule",
                json={"when":"2026-11-19T18:00","action":"routine",
                      "apps":["powershell"]},
                headers={"X-PC-Panel":"1"}
            )
        self.assertEqual(response.status_code,422)
        create.assert_not_called()

    def test_schedule_cancel_uses_only_server_allowlist(self):
        with patch.object(main.SCHEDULER,"create",
                          return_value={"active":True,"action":"suspend"}) as create:
            response=self.client.post(
                "/api/schedule",
                json={"when":"2026-11-19T18:00","action":"suspend","apps":[]},
                headers={"X-PC-Panel":"1"}
            )
        self.assertEqual(response.status_code,200)
        create.assert_called_once_with("2026-11-19T18:00","suspend",[])
        with patch.object(main.SCHEDULER,"cancel",return_value=True) as cancel:
            response=self.client.delete(
                "/api/schedule",headers={"X-PC-Panel":"1"}
            )
        self.assertEqual(response.status_code,200)
        cancel.assert_called_once()

    def test_security_headers_and_no_api_caching(self):
        response = self.client.get("/api/status")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertIn("script-src 'self'",
                      response.headers["Content-Security-Policy"])
        self.assertNotIn("unsafe-inline",
                         response.headers["Content-Security-Policy"])


if __name__ == "__main__":
    unittest.main()
