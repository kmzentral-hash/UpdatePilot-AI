import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from updatepilot.database import connection
from updatepilot.update_store import (
    add_exclusion,
    approve_update,
    history,
    latest_scan,
    list_approvals,
    list_exclusions,
    remove_exclusion,
    revoke_approval,
    save_scan,
)


class UpdateStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.db = Path(self.temp.name) / "test.db"

        self.payload = {
            "provider": "synthetic",
            "updates": [
                {
                    "package_id": "Example.Application",
                    "source": "winget",
                    "name": "Example Application",
                    "installed_version": "1.0",
                    "available_versions": ["2.0", "1.0"],
                }
            ],
        }

        self.scan = save_scan(self.db, self.payload)

    def approve(self, version="2.0", confirmed=True):
        return approve_update(
            self.db,
            self.scan,
            "Example.Application",
            "winget",
            version,
            confirmed=confirmed,
        )

    def test_persistent_scan(self):
        result = latest_scan(self.db)

        self.assertEqual(result["id"], self.scan)
        self.assertEqual(result["update_count"], 1)

    def test_explicit_approval(self):
        result = self.approve()

        self.assertFalse(result["installed"])
        self.assertEqual(result["status"], "approved")

    def test_confirmation_required(self):
        with self.assertRaises(ValueError):
            self.approve(confirmed=False)

    def test_strict_confirmation(self):
        with self.assertRaises(ValueError):
            self.approve(confirmed="true")

    def test_unknown_version(self):
        with self.assertRaises(ValueError):
            self.approve(version="99.0")

    def test_installed_version(self):
        with self.assertRaises(ValueError):
            self.approve(version="1.0")

    def test_exclusion(self):
        add_exclusion(
            self.db,
            "Example.Application",
            "winget",
            "Synthetic exclusion",
        )

        self.assertEqual(len(list_exclusions(self.db)), 1)

        with self.assertRaises(ValueError):
            self.approve()

    def test_remove_exclusion(self):
        add_exclusion(
            self.db,
            "Example.Application",
            "winget",
            "Synthetic exclusion",
        )

        remove_exclusion(
            self.db,
            "Example.Application",
            "winget",
        )

        self.assertEqual(list_exclusions(self.db), [])
        self.approve()

    def test_revoke(self):
        result = self.approve()

        revoke_approval(
            self.db,
            result["approval_id"],
        )

        self.assertEqual(
            list_approvals(self.db)[0]["status"],
            "revoked",
        )

    def test_exclusion_revokes_approval(self):
        self.approve()

        add_exclusion(
            self.db,
            "Example.Application",
            "winget",
            "Synthetic exclusion",
        )

        self.assertEqual(
            list_approvals(self.db)[0]["status"],
            "revoked",
        )

    def test_new_scan_revokes_approval(self):
        self.approve()

        save_scan(self.db, self.payload)

        self.assertEqual(
            list_approvals(self.db)[0]["status"],
            "revoked",
        )

        with self.assertRaises(ValueError):
            self.approve()

    def test_expired_scan(self):
        expired = (datetime.now(UTC) - timedelta(minutes=20)).isoformat()

        with connection(self.db) as con:
            con.execute(
                "UPDATE scans SET created_at=?",
                (expired,),
            )

        with self.assertRaises(ValueError):
            self.approve()

    def test_audit_history(self):
        self.approve()

        events = history(self.db)

        self.assertEqual(
            events[0]["event"],
            "UPDATE_APPROVED",
        )


if __name__ == "__main__":
    unittest.main()
