import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from updatepilot.api import create_app
from updatepilot.model_service import eligible_model, installed_models
from updatepilot.ollama_client import OllamaError, health, structured_chat


class HardeningTests(unittest.TestCase):
    def test_embedding_model_blocked(self):
        self.assertFalse(eligible_model("nomic-embed-text:latest"))
        self.assertFalse(eligible_model("embeddinggemma:latest"))

    def test_specialized_models_blocked(self):
        self.assertFalse(eligible_model("glm-ocr:latest"))
        self.assertFalse(eligible_model("functiongemma:latest"))

    def test_supported_models(self):
        self.assertTrue(eligible_model("gemma4:latest"))
        self.assertTrue(eligible_model("qwen3.5:4b"))
        self.assertTrue(eligible_model("qwen2.5-coder:7b"))

    def test_cloud_and_unknown_models_blocked(self):
        self.assertFalse(eligible_model("gemma4:cloud"))
        self.assertFalse(eligible_model("unknown:latest"))

    @patch("updatepilot.model_service.request")
    def test_model_discovery_filter(self, request):
        request.return_value = {
            "models": [
                {"name": "gemma4:latest"},
                {"name": "nomic-embed-text:latest"},
                {"name": "functiongemma:latest"},
                {"name": "glm-ocr:latest"},
            ]
        }

        self.assertEqual(installed_models(), ["gemma4:latest"])

    @patch("updatepilot.ollama_client.request")
    def test_invalid_ollama_message(self, request):
        request.return_value = {
            "done": True,
            "message": None,
        }

        with self.assertRaises(OllamaError):
            structured_chat("System", "Prompt", {})

    @patch("updatepilot.ollama_client.request", return_value={"models": None})
    def test_system_handles_malformed_model_inventory(self, request):
        with TemporaryDirectory() as folder:
            app = create_app(
                db=Path(folder) / "test.db",
                token="synthetic-test-token",
            )
            with TestClient(app, base_url="http://127.0.0.1") as client:
                response = client.get(
                    "/api/system",
                    headers={"Authorization": "Bearer synthetic-test-token"},
                )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["ollama"]["available"])
        self.assertFalse(response.json()["installation_enabled"])
        request.assert_called_once_with("/api/tags", timeout=5)

    @patch("updatepilot.ollama_client.request")
    def test_health_does_not_report_explicit_remote_model_ready(self, request):
        request.return_value = {
            "models": [{"name": "gemma4:latest", "remote_model": "remote"}],
        }

        report = health()
        self.assertTrue(report["available"])
        self.assertFalse(report["model_ready"])

    def test_unknown_frontend_resource_blocked(self):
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
                    client.get("/ui/app.js").status_code,
                    200,
                )
                self.assertEqual(
                    client.get("/ui/app.js.m42.bak").status_code,
                    404,
                )
                self.assertEqual(
                    client.get("/ui/settings_view.js").status_code,
                    200,
                )


if __name__ == "__main__":
    unittest.main()
