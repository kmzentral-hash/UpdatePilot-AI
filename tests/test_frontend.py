import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from updatepilot.api import create_app


class FrontendTests(unittest.TestCase):
    def test_frontend_resources(self):
        with TemporaryDirectory() as folder:
            app = create_app(
                db=Path(folder) / "test.db",
                token="synthetic-test-token",
            )

            with TestClient(
                app,
                base_url="http://127.0.0.1",
            ) as client:
                for resource in (
                    "/",
                    "/ui/styles.css",
                    "/ui/app.js",
                    "/ui/api.js",
                ):
                    response = client.get(resource)
                    self.assertEqual(response.status_code, 200)

                response = client.get("/")

                self.assertIn("UpdatePilot AI", response.text)

                self.assertIn(
                    "script-src 'self'",
                    response.headers["Content-Security-Policy"],
                )

    def test_private_api_still_protected(self):
        with TemporaryDirectory() as folder:
            app = create_app(
                db=Path(folder) / "test.db",
                token="synthetic-test-token",
            )

            with TestClient(
                app,
                base_url="http://127.0.0.1",
            ) as client:
                self.assertEqual(
                    client.get("/api/system").status_code,
                    401,
                )


if __name__ == "__main__":
    unittest.main()
