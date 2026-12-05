import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from updatepilot.database import connection
from updatepilot.execution_health import execution_health
from updatepilot.safety_policy import evaluate_package
from updatepilot.update_execution import (
    initialize_execution,
    reserve_execution,
)
from updatepilot.update_preflight import PreflightError
from updatepilot.update_store import (
    approve_update,
    save_scan,
)


class SafetyPolicyTests(unittest.TestCase):
    def test_normal_package(self):
        result = evaluate_package("Example.Application", "winget", "2.0")

        self.assertTrue(result.allowed)
        self.assertTrue(result.manual_review_required)

    def test_runtime_protection(self):
        result = evaluate_package(
            "Microsoft.VCRedist.2015+.x64",
            "winget",
            "2.0",
        )

        self.assertFalse(result.allowed)

    def test_python_protection(self):
        result = evaluate_package("Python.Python.3.13", "winget", "3.13.18")

        self.assertFalse(result.allowed)

    def test_driver_protection(self):
        result = evaluate_package("Nvidia.Driver", "winget", "2.0")

        self.assertFalse(result.allowed)

    def test_unknown_source(self):
        result = evaluate_package("Example.Application", "custom", "2.0")

        self.assertFalse(result.allowed)

    def test_store_source(self):
        result = evaluate_package("Example.Application", "msstore", "2.0")

        self.assertFalse(result.allowed)

    def test_expired_reservation(self):
        with TemporaryDirectory() as folder:
            db = Path(folder) / "test.db"

            scan = save_scan(
                db,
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

            result = approve_update(
                db,
                scan,
                "Example.Application",
                "winget",
                "2.0",
                confirmed=True,
            )

            initialize_execution(db)

            expired = (datetime.now(UTC) - timedelta(minutes=20)).isoformat()

            with connection(db) as con:
                con.execute(
                    "UPDATE scans SET created_at=?",
                    (expired,),
                )

            plan = {
                "approval_id": result["approval_id"],
                "package_id": "Example.Application",
                "source": "winget",
                "installed_version": "1.0",
                "target_version": "2.0",
            }

            with self.assertRaises(PreflightError):
                reserve_execution(db, plan)

    def test_empty_execution_health(self):
        with TemporaryDirectory() as folder:
            db = Path(folder) / "test.db"

            result = execution_health(db)

            self.assertFalse(result["execution_blocked"])
            self.assertEqual(result["unresolved"], [])
            self.assertFalse(result["automatic_recovery_enabled"])


if __name__ == "__main__":
    unittest.main()
