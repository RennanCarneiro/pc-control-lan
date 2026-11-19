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
