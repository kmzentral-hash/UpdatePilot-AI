import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from updatepilot.ai_assistant import (
    build_review_queue,
    review_update,
)
from updatepilot.diagnostics import diagnose_execution
from updatepilot.update_store import save_scan


class AssistantTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.db = Path(self.temp.name) / "test.db"

        self.package = {
            "package_id": "Example.Application",
            "source": "winget",
            "name": "Example Application",
            "installed_version": "1.0",
            "available_versions": ["2.0", "1.0", "0.9"],
        }

        self.response = {
            "priority": "review",
            "summary": "Manuelle Pruefung empfohlen.",
            "considerations": ["Release Notes pruefen."],
        }

    @patch("updatepilot.ai_assessment.structured_chat")
    def test_persistent_cache(self, chat):
        chat.return_value = self.response

        first = review_update(self.db, self.package, "2.0")

        second = review_update(self.db, self.package, "2.0")

        self.assertFalse(first["cached"])
        self.assertTrue(second["cached"])
        self.assertFalse(second["approved"])
        self.assertEqual(chat.call_count, 1)

    @patch("updatepilot.ai_assessment.structured_chat")
    def test_refresh(self, chat):
        chat.return_value = self.response

        review_update(self.db, self.package, "2.0")

        review_update(
            self.db,
            self.package,
            "2.0",
            refresh=True,
        )

        self.assertEqual(chat.call_count, 2)

    @patch("updatepilot.ai_assessment.structured_chat")
    def test_exclusion_overrides_cache(self, chat):
        chat.return_value = self.response

        review_update(self.db, self.package, "2.0")

        self.package["excluded"] = True

        result = review_update(self.db, self.package, "2.0")

        self.assertTrue(result["blocked"])
        self.assertFalse(result["cached"])
        self.assertEqual(chat.call_count, 1)

    def test_no_scan(self):
        result = build_review_queue(self.db)

        self.assertFalse(result["scan_available"])

    def test_review_queue(self):
        save_scan(
            self.db,
            {
                "provider": "synthetic",
                "updates": [self.package],
            },
        )

        result = build_review_queue(self.db)

        self.assertTrue(result["scan_available"])
        self.assertFalse(result["automatic_execution"])

        item = result["items"][0]

        self.assertFalse(item["target_verified"])
        self.assertNotIn("1.0", item["candidate_versions"])

    def test_failed_installation(self):
        result = diagnose_execution(
            {
                "status": "failed",
                "exit_code": 1,
            }
        )

        self.assertFalse(result["automatic_retry_allowed"])

    def test_unknown_status(self):
        result = diagnose_execution(
            {
                "status": "unknown",
            }
        )

        self.assertFalse(result["automatic_repair_allowed"])


if __name__ == "__main__":
    unittest.main()
