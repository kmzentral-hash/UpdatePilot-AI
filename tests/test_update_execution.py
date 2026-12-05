import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from updatepilot.update_execution import (
    build_arguments,
    execute_update,
    execution_history,
    initialize_execution,
    reserve_execution,
)
from updatepilot.update_preflight import PreflightError
from updatepilot.update_store import (
    approve_update,
    list_approvals,
    save_scan,
)


class ExecutionTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.db = Path(self.temp.name) / "test.db"

        scan = save_scan(
            self.db,
            {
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
            },
        )

        approval = approve_update(
            self.db,
            scan,
            "Example.Application",
            "winget",
            "2.0",
            confirmed=True,
        )

        self.approval_id = approval["approval_id"]

        self.plan = {
            "approval_id": self.approval_id,
            "package_id": "Example.Application",
            "source": "winget",
            "installed_version": "1.0",
            "target_version": "2.0",
            "preflight_passed": True,
        }

        initialize_execution(self.db)

    def test_exact_arguments(self):
        args = build_arguments(self.plan)

        self.assertIn("--exact", args)
        self.assertIn("--version", args)
        self.assertNotIn("--force", args)
        self.assertNotIn("--all", args)
        self.assertNotIn("--ignore-security-hash", args)
        self.assertNotIn("--accept-package-agreements", args)

    def test_store_source_blocked(self):
        self.plan["source"] = "msstore"

        with self.assertRaises(PreflightError):
            build_arguments(self.plan)

    @patch("updatepilot.update_execution.run_installer")
    @patch("updatepilot.update_execution.prepare_update")
    def test_simulation(self, prepare, installer):
        prepare.return_value = self.plan

        result = execute_update(
            self.db,
            self.approval_id,
        )

        self.assertTrue(result["simulation"])
        self.assertFalse(result["installation_started"])

        installer.assert_not_called()

    @patch("updatepilot.update_execution.run_installer")
    def test_confirmation_required(self, installer):
        with self.assertRaises(PreflightError):
            execute_update(
                self.db,
                self.approval_id,
                simulation=False,
            )

        installer.assert_not_called()

    @patch("updatepilot.update_execution.observe_version")
    @patch("updatepilot.update_execution.run_installer")
    @patch("updatepilot.update_execution.prepare_update")
    def test_verified_execution(self, prepare, installer, observe):
        prepare.return_value = self.plan
        installer.return_value = 0
        observe.return_value = "2.0"

        result = execute_update(
            self.db,
            self.approval_id,
            confirmed=True,
            simulation=False,
        )

        self.assertEqual(result["status"], "verified")
        self.assertEqual(len(execution_history(self.db)), 1)

    @patch("updatepilot.update_execution.run_installer")
    @patch("updatepilot.update_execution.prepare_update")
    def test_failed_execution(self, prepare, installer):
        prepare.return_value = self.plan
        installer.return_value = 1

        result = execute_update(
            self.db,
            self.approval_id,
            confirmed=True,
            simulation=False,
        )

        self.assertEqual(result["status"], "failed")

    @patch("updatepilot.update_execution.observe_version")
    @patch("updatepilot.update_execution.run_installer")
    @patch("updatepilot.update_execution.prepare_update")
    def test_unverified_execution(self, prepare, installer, observe):
        prepare.return_value = self.plan
        installer.return_value = 0
        observe.return_value = "1.0"

        result = execute_update(
            self.db,
            self.approval_id,
            confirmed=True,
            simulation=False,
        )

        self.assertEqual(result["status"], "unverified")

    def test_approval_consumed(self):
        reserve_execution(self.db, self.plan)

        self.assertEqual(
            list_approvals(self.db)[0]["status"],
            "revoked",
        )

        with self.assertRaises(PreflightError):
            reserve_execution(self.db, self.plan)


if __name__ == "__main__":
    unittest.main()
