import unittest
from unittest.mock import patch

from updatepilot.update_preflight import (
    PreflightError,
    prepare_update,
    validate_identity,
    validate_live_result,
)


class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.approval = {
            "package_id": "Example.Application",
            "source": "winget",
            "installed_version": "1.0",
            "target_version": "2.0",
        }

        self.result = {
            **self.approval,
            "comparison": "Lesser",
            "update_available": True,
            "target_available": True,
        }

    def test_valid_upgrade(self):
        validate_live_result(self.approval, self.result)

    def test_downgrade_blocked(self):
        self.result["comparison"] = "Greater"

        with self.assertRaises(PreflightError):
            validate_live_result(self.approval, self.result)

    def test_unknown_comparison_blocked(self):
        self.result["comparison"] = "Unknown"

        with self.assertRaises(PreflightError):
            validate_live_result(self.approval, self.result)

    def test_changed_version_blocked(self):
        self.result["installed_version"] = "1.5"

        with self.assertRaises(PreflightError):
            validate_live_result(self.approval, self.result)

    def test_missing_target_blocked(self):
        self.result["target_available"] = False

        with self.assertRaises(PreflightError):
            validate_live_result(self.approval, self.result)

    def test_invalid_identity_blocked(self):
        with self.assertRaises(PreflightError):
            validate_identity("--invalid", "winget", "2.0")

    def test_unknown_source_blocked(self):
        with self.assertRaises(PreflightError):
            validate_identity(
                "Example.Application",
                "unknown",
                "2.0",
            )

    def test_unsupported_version_blocked(self):
        with self.assertRaises(PreflightError):
            validate_identity(
                "Example.Application",
                "winget",
                "--invalid",
            )

    @patch("updatepilot.update_preflight.live_check")
    @patch("updatepilot.update_preflight.load_approval")
    def test_prepare_without_installation(self, load, live):
        load.return_value = self.approval
        live.return_value = self.result

        result = prepare_update(None, "synthetic-id")

        self.assertTrue(result["preflight_passed"])
        self.assertFalse(result["installation_started"])


if __name__ == "__main__":
    unittest.main()
