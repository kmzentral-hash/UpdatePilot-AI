import unittest

from updatepilot.update_discovery import (
    UpdateDiscoveryError,
    parse_updates,
)


class UpdateDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.package = {
            "package_id": "Example.Application",
            "name": "Example Application",
            "source": "winget",
            "installed_version": "1.0",
            "available_versions": ["2.0"],
            "update_available": True,
        }

    def test_update_detection(self):
        result = parse_updates({"updates": [self.package]})

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["available_versions"], ["2.0"])
        self.assertTrue(result[0]["approval_required"])
        self.assertFalse(result[0]["approved"])

    def test_empty_updates(self):
        self.assertEqual(parse_updates({"updates": []}), [])

    def test_duplicates(self):
        result = parse_updates({"updates": [self.package, self.package]})

        self.assertEqual(len(result), 1)

    def test_invalid_payload(self):
        with self.assertRaises(UpdateDiscoveryError):
            parse_updates({})

    def test_invalid_package(self):
        with self.assertRaises(UpdateDiscoveryError):
            parse_updates({"updates": [{}]})

    def test_no_update(self):
        self.package["update_available"] = False

        self.assertEqual(
            parse_updates({"updates": [self.package]}),
            [],
        )


if __name__ == "__main__":
    unittest.main()
