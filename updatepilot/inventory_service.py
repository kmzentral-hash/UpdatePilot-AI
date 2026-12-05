"""Unified software inventory without unsafe name matching."""

from dataclasses import asdict
from datetime import UTC, datetime

from .registry_inventory import scan_registry
from .winget_adapter import WingetAdapter, WingetError


def collect_inventory() -> dict:
    applications = scan_registry()

    try:
        packages = WingetAdapter().inventory()
        package_status = "available"
        package_error = None

    except (WingetError, ValueError, KeyError, TypeError):
        packages = []
        package_status = "unavailable"
        package_error = "WinGet inventory could not be collected."

    return {
        "scanned_at": datetime.now(UTC).isoformat(),
        "registry_count": len(applications),
        "winget_count": len(packages),
        "winget_status": package_status,
        "winget_error": package_error,
        "registry_applications": [asdict(app) for app in applications],
        "winget_packages": [asdict(package) for package in packages],
        "automatic_matching": False,
        "system_modified": False,
    }
