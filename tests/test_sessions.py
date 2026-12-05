import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from updatepilot.api import create_app
from updatepilot.sessions import (
    IDLE_TIMEOUT,
    SessionStore,
)


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        app = create_app(
            Path(self.temp.name) / "test.db",
            token="synthetic-test-token",
        )

        client = TestClient(
            app,
            base_url="http://127.0.0.1",
        )

        self.client = client.__enter__()
        self.addCleanup(client.__exit__, None, None, None)

        self.headers = {
            "Origin": "http://127.0.0.1",
            "X-UpdatePilot-Request": "1",
        }

    def login(self):
        return self.client.post(
            "/api/session/login",
            headers=self.headers,
            json={"token": "synthetic-test-token"},
        )

    def test_cookie_flags(self):
        response = self.login()

        self.assertEqual(response.status_code, 200)

        cookie = response.headers["set-cookie"].lower()
        self.assertIn("httponly", cookie)
        self.assertIn("samesite=strict", cookie)

    def test_session_after_reload(self):
        self.login()

        self.client.get("/")

        result = self.client.get("/api/session").json()
        self.assertTrue(result["authenticated"])

        self.assertEqual(
            self.client.get("/api/updates").status_code,
            200,
        )

    def test_logout(self):
        self.login()
        old_cookie = self.client.cookies.get("updatepilot_session")

        response = self.client.post(
            "/api/session/logout",
            headers=self.headers,
        )

        self.assertEqual(response.status_code, 200)

        self.client.cookies.set("updatepilot_session", old_cookie)

        self.assertEqual(
            self.client.get("/api/updates").status_code,
            401,
        )

    def test_foreign_origin(self):
        response = self.client.post(
            "/api/session/login",
            headers={
                "Origin": "https://example.com",
                "X-UpdatePilot-Request": "1",
            },
            json={"token": "synthetic-test-token"},
        )

        self.assertEqual(response.status_code, 403)

    def test_missing_csrf_header(self):
        self.login()

        response = self.client.post(
            "/api/updates/scan",
            headers={"Origin": "http://127.0.0.1"},
        )

        self.assertEqual(response.status_code, 403)

    def test_wrong_login(self):
        response = self.client.post(
            "/api/session/login",
            headers=self.headers,
            json={"token": "wrong"},
        )

        self.assertEqual(response.status_code, 401)

    def test_idle_expiration(self):
        store = SessionStore()

        with patch(
            "updatepilot.sessions.monotonic",
            return_value=100,
        ):
            token = store.create()

        with patch(
            "updatepilot.sessions.monotonic",
            return_value=100 + IDLE_TIMEOUT,
        ):
            self.assertFalse(store.valid(token))

    def test_status_poll_does_not_extend_session(self):
        store = SessionStore()

        with patch(
            "updatepilot.sessions.monotonic",
            return_value=100,
        ):
            token = store.create()

        with patch(
            "updatepilot.sessions.monotonic",
            return_value=1000,
        ):
            self.assertTrue(store.valid(token, touch=False))

        with patch(
            "updatepilot.sessions.monotonic",
            return_value=100 + IDLE_TIMEOUT,
        ):
            self.assertFalse(store.valid(token))


if __name__ == "__main__":
    unittest.main()
