import unittest

from updatepilot.winget_adapter import (
    WingetError,
    parse_inventory,
)


class InventoryTests(unittest.TestCase):
    def test_inventory(self):
        packages = parse_inventory(
            {
                "Sources": [
                    {
                        "SourceDetails": {"Name": "winget"},
                        "Packages": [
                            {
                                "PackageIdentifier": "Example.Application",
                                "Version": "1.2.3",
                            }
                        ],
                    }
                ],
            }
        )

        self.assertEqual(len(packages), 1)
        self.assertEqual(packages[0].version, "1.2.3")
        self.assertEqual(
            packages[0].package_id,
            "Example.Application",
        )

    def test_empty_inventory(self):
        self.assertEqual(
            parse_inventory({"Sources": []}),
            [],
        )

    def test_invalid_inventory(self):
        with self.assertRaises(WingetError):
            parse_inventory({})

    def test_duplicate_packages(self):
        package = {
            "PackageIdentifier": "Example.Application",
            "Version": "1.0",
        }

        result = parse_inventory(
            {
                "Sources": [
                    {
                        "SourceDetails": {"Name": "winget"},
                        "Packages": [package, package],
                    }
                ],
            }
        )

        self.assertEqual(len(result), 1)


if __name__ == "__main__":
    unittest.main()
