import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from updatepilot.api import create_app


class APITests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.db = Path(self.temp.name) / "test.db"

        self.headers = {"Authorization": "Bearer synthetic-test-token"}

        app = create_app(
            db=self.db,
            token="synthetic-test-token",
        )

        client = TestClient(
            app,
            base_url="http://127.0.0.1",
        )

        self.client = client.__enter__()
        self.addCleanup(client.__exit__, None, None, None)

    def test_public_health(self):
        response = self.client.get("/api/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    def test_authentication(self):
        response = self.client.get("/api/updates")

        self.assertEqual(response.status_code, 401)

    def test_invalid_token(self):
        response = self.client.get(
            "/api/updates",
            headers={"Authorization": "Bearer incorrect"},
        )

        self.assertEqual(response.status_code, 401)

    def test_authenticated_updates(self):
        response = self.client.get(
            "/api/updates",
            headers=self.headers,
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["scan_available"])

    def test_invalid_host(self):
        response = self.client.get(
            "/api/health",
            headers={"Host": "invalid.example"},
        )

        self.assertEqual(response.status_code, 400)

    def test_security_headers(self):
        response = self.client.get("/api/health")

        self.assertEqual(
            response.headers["Cache-Control"],
            "no-store",
        )

        self.assertEqual(
            response.headers["X-Frame-Options"],
            "DENY",
        )

    def test_docs_disabled(self):
        self.assertEqual(
            self.client.get("/docs").status_code,
            404,
        )

    @patch("updatepilot.api.health")
    def test_system_status(self, health):
        health.return_value = {"available": False}

        response = self.client.get(
            "/api/system",
            headers=self.headers,
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["installation_enabled"])

    @patch("updatepilot.api.scan_updates")
    def test_scan_persistence(self, scan):
        scan.return_value = {
            "provider": "synthetic",
            "updates": [
                {
                    "package_id": "Example.Application",
                    "source": "winget",
                    "name": "Example Application",
                    "installed_version": "1.0",
                    "available_versions": ["2.0"],
                }
            ],
        }

        response = self.client.post(
            "/api/updates/scan",
            headers=self.headers,
        )

        self.assertEqual(response.status_code, 200)

        result = self.client.get(
            "/api/updates",
            headers=self.headers,
        ).json()

        self.assertEqual(len(result["items"]), 1)

    def test_strict_request_validation(self):
        response = self.client.post(
            "/api/ai/assessment",
            headers=self.headers,
            json={
                "package_id": "Example.Application",
                "source": "winget",
                "target_version": "2.0",
                "use_ai": "true",
            },
        )

        self.assertEqual(response.status_code, 422)

    def test_no_installation_endpoint(self):
        response = self.client.post(
            "/api/updates/install",
            headers=self.headers,
        )

        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
