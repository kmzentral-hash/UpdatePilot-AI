import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from updatepilot.simulation_service import prepare_simulation
from updatepilot.update_store import list_approvals, save_scan


class SimulationServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "test.db"

        save_scan(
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

    def test_explicit_confirmation(self):
        with self.assertRaises(ValueError):
            prepare_simulation(
                self.db,
                "Example.Application",
                "winget",
                "2.0",
                False,
            )

    @patch("updatepilot.simulation_service.simulate_update")
    def test_simulation_without_installation(self, simulate):
        simulate.return_value = {
            "preflight_passed": True,
            "installation_started": False,
        }

        result = prepare_simulation(
            self.db,
            "Example.Application",
            "winget",
            "2.0",
            True,
        )

        self.assertTrue(result["simulation"])
        self.assertFalse(result["installation_started"])
        self.assertFalse(result["installation_enabled"])

        self.assertFalse(
            any(
                approval["status"] == "approved" for approval in list_approvals(self.db)
            )
        )

    @patch("updatepilot.simulation_service.simulate_update")
    def test_failure_revokes_approval(self, simulate):
        simulate.side_effect = RuntimeError("Synthetic failure.")

        with self.assertRaises(RuntimeError):
            prepare_simulation(
                self.db,
                "Example.Application",
                "winget",
                "2.0",
                True,
            )

        self.assertFalse(
            any(
                approval["status"] == "approved" for approval in list_approvals(self.db)
            )
        )


if __name__ == "__main__":
    unittest.main()
