import unittest
from unittest.mock import patch

from updatepilot.ai_assessment import (
    assess_update,
    validate_assessment,
)
from updatepilot.ollama_client import (
    OllamaError,
    health,
    request,
)


class AIAssessmentTests(unittest.TestCase):
    def setUp(self):
        self.package = {
            "package_id": "Example.Application",
            "source": "winget",
            "installed_version": "1.0",
            "available_versions": ["2.0"],
        }

        self.response = {
            "priority": "normal",
            "summary": "Manuelle Pruefung empfohlen.",
            "considerations": ["Release Notes pruefen."],
        }

    @patch("updatepilot.ai_assessment.structured_chat")
    def test_ai_assessment(self, chat):
        chat.return_value = self.response

        result = assess_update(self.package, "2.0")

        self.assertEqual(result["assessment_source"], "ollama")

        self.assertFalse(result["approved"])
        self.assertFalse(result["installation_started"])
        self.assertFalse(result["security_verified"])

    @patch("updatepilot.ai_assessment.structured_chat")
    def test_protected_package(self, chat):
        self.package["package_id"] = "Python.Python.3.13"

        result = assess_update(self.package, "2.0")

        self.assertTrue(result["blocked"])
        chat.assert_not_called()

    @patch("updatepilot.ai_assessment.structured_chat")
    def test_excluded_package(self, chat):
        self.package["excluded"] = True

        result = assess_update(self.package, "2.0")

        self.assertTrue(result["blocked"])
        chat.assert_not_called()

    @patch("updatepilot.ai_assessment.structured_chat")
    def test_unknown_target(self, chat):
        result = assess_update(self.package, "99.0")

        self.assertTrue(result["blocked"])
        chat.assert_not_called()

    @patch("updatepilot.ai_assessment.structured_chat")
    def test_offline_fallback(self, chat):
        chat.side_effect = OllamaError("Offline")

        result = assess_update(self.package, "2.0")

        self.assertEqual(result["assessment_source"], "rules")

        self.assertTrue(result["ai_unavailable"])

    @patch("updatepilot.ai_assessment.structured_chat")
    def test_no_ai_mode(self, chat):
        result = assess_update(self.package, "2.0", use_ai=False)

        self.assertEqual(result["assessment_source"], "rules")

        chat.assert_not_called()

    def test_unexpected_authorization(self):
        self.response["approved"] = True

        with self.assertRaises(OllamaError):
            validate_assessment(self.response)

    def test_invalid_priority(self):
        self.response["priority"] = "execute"

        with self.assertRaises(OllamaError):
            validate_assessment(self.response)

    def test_invalid_summary(self):
        self.response["summary"] = ""

        with self.assertRaises(OllamaError):
            validate_assessment(self.response)

    def test_unknown_endpoint(self):
        with self.assertRaises(OllamaError):
            request("/api/pull")

    @patch("updatepilot.ollama_client.request")
    def test_offline_health(self, api):
        api.side_effect = OllamaError("Offline")

        result = health()

        self.assertFalse(result["available"])
        self.assertFalse(result["model_ready"])


if __name__ == "__main__":
    unittest.main()
