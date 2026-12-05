import unittest
from unittest.mock import patch

from updatepilot.inventory_service import collect_inventory
from updatepilot.registry_inventory import InstalledApplication
from updatepilot.winget_adapter import InstalledPackage, WingetError


class InventoryServiceTests(unittest.TestCase):
    @patch("updatepilot.inventory_service.scan_registry")
    @patch("updatepilot.inventory_service.WingetAdapter")
    def test_inventory(self, adapter, registry):

        registry.return_value = [
            InstalledApplication(
                "Synthetic Application",
                "1.0",
                "Synthetic Publisher",
                "machine",
                "64-bit",
                "synthetic-id",
            )
        ]

        adapter.return_value.inventory.return_value = [
            InstalledPackage(
                "Example.Application",
                "1.0",
                "winget",
            )
        ]

        result = collect_inventory()

        self.assertEqual(result["registry_count"], 1)
        self.assertEqual(result["winget_count"], 1)
        self.assertFalse(result["system_modified"])
        self.assertFalse(result["automatic_matching"])

    @patch("updatepilot.inventory_service.scan_registry")
    @patch("updatepilot.inventory_service.WingetAdapter")
    def test_winget_unavailable(self, adapter, registry):

        registry.return_value = []

        adapter.side_effect = WingetError("Synthetic unavailable state")

        result = collect_inventory()

        self.assertEqual(
            result["winget_status"],
            "unavailable",
        )

        self.assertEqual(result["winget_count"], 0)
        self.assertFalse(result["system_modified"])


if __name__ == "__main__":
    unittest.main()
