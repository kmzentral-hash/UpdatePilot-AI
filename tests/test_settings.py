import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from updatepilot.ai_assistant import review_update
from updatepilot.model_service import installed_models
from updatepilot.settings import (
    get_settings,
    save_settings,
)


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "test.db"

    def test_defaults(self):
        result = get_settings(self.db)

        self.assertEqual(result["model"], "gemma4:latest")
        self.assertTrue(result["ai_enabled"])

    def test_persistence(self):
        save_settings(
            self.db,
            "qwen3:4b",
            False,
            ["qwen3:4b"],
        )

        self.assertEqual(
            get_settings(self.db),
            {
                "model": "qwen3:4b",
                "ai_enabled": False,
            },
        )

    def test_unknown_model(self):
        with self.assertRaises(ValueError):
            save_settings(self.db, "unknown", True, [])

    def test_strict_boolean(self):
        with self.assertRaises(ValueError):
            save_settings(
                self.db,
                "qwen3:4b",
                "false",
                ["qwen3:4b"],
            )

    @patch("updatepilot.model_service.request")
    def test_model_discovery(self, request):
        request.return_value = {
            "models": [
                {"name": "qwen3:4b"},
                {"name": "gemma4:latest"},
                {"name": "example:cloud"},
                {"name": "example-cloud"},
                {
                    "name": "remote:latest",
                    "remote_host": "example.invalid",
                },
                {"name": "qwen3:4b"},
            ]
        }

        self.assertEqual(
            installed_models(),
            ["gemma4:latest", "qwen3:4b"],
        )

    @patch("updatepilot.ai_assessment.structured_chat")
    def test_model_specific_cache(self, chat):
        chat.return_value = {
            "priority": "review",
            "summary": "Manual review required.",
            "considerations": [],
        }

        package = {
            "package_id": "Example.Application",
            "source": "winget",
            "installed_version": "1.0",
            "available_versions": ["2.0"],
        }

        first = review_update(
            self.db,
            package,
            "2.0",
            model="gemma4:latest",
        )

        second = review_update(
            self.db,
            package,
            "2.0",
            model="qwen3:4b",
        )

        self.assertFalse(first["cached"])
        self.assertFalse(second["cached"])
        self.assertEqual(second["model"], "qwen3:4b")
        self.assertEqual(chat.call_count, 2)


if __name__ == "__main__":
    unittest.main()
