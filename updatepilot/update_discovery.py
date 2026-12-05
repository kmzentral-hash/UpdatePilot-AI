"""Read-only structured update discovery."""

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from .platform_paths import powershell_path


class UpdateDiscoveryError(RuntimeError):
    """Update discovery failed."""


def parse_updates(payload: dict) -> list[dict]:
    if not isinstance(payload, dict):
        raise UpdateDiscoveryError("Invalid response.")

    updates = payload.get("updates")

    if not isinstance(updates, list):
        raise UpdateDiscoveryError("Invalid update list.")

    result = []
    seen = set()

    for item in updates:
        if not isinstance(item, dict):
            raise UpdateDiscoveryError("Invalid update record.")

        package_id = item.get("package_id")
        source = item.get("source")

        if not isinstance(package_id, str) or not package_id.strip():
            raise UpdateDiscoveryError("Missing package identifier.")

        if not isinstance(source, str):
            raise UpdateDiscoveryError("Invalid source.")

        if item.get("update_available") is not True:
            continue

        versions = item.get("available_versions", [])

        if not isinstance(versions, list) or not all(
            isinstance(version, str) for version in versions
        ):
            raise UpdateDiscoveryError("Invalid version list.")

        identity = (source.casefold(), package_id.casefold())

        if identity in seen:
            continue

        seen.add(identity)

        result.append(
            {
                "package_id": package_id,
                "name": item.get("name") or package_id,
                "installed_version": item.get("installed_version"),
                "source": source,
                "available_versions": versions,
                "update_available": True,
                "approval_required": True,
                "approved": False,
            }
        )

    return sorted(
        result,
        key=lambda item: item["package_id"].casefold(),
    )


def scan_updates() -> dict:
    script = Path(__file__).resolve().parent.parent / "scripts" / "scan_updates.ps1"

    if not script.is_file():
        raise UpdateDiscoveryError("Scanner script missing.")

    try:
        process = subprocess.run(
            [
                powershell_path(),
                "-NoProfile",
                "-NonInteractive",
                "-File",
                str(script),
            ],
            capture_output=True,
            timeout=240,
            check=False,
            shell=False,
        )

    except (OSError, subprocess.TimeoutExpired) as error:
        raise UpdateDiscoveryError("Update scan failed.") from error

    if process.returncode != 0:
        raise UpdateDiscoveryError(f"Scanner exit code: {process.returncode}")

    if len(process.stdout) > 10_000_000:
        raise UpdateDiscoveryError("Response size limit exceeded.")

    try:
        payload = json.loads(process.stdout.decode("utf-8-sig"))
    except (UnicodeError, ValueError) as error:
        raise UpdateDiscoveryError("Invalid scanner JSON.") from error

    updates = parse_updates(payload)

    return {
        "scanned_at": datetime.now(UTC).isoformat(),
        "provider": "Microsoft.WinGet.Client",
        "update_count": len(updates),
        "updates": updates,
        "system_modified": False,
    }
