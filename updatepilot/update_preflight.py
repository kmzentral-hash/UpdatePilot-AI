"""Read-only validation of approved update plans."""

import json
import re
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .database import connection
from .platform_paths import powershell_path
from .update_store import MAX_SCAN_AGE


class PreflightError(RuntimeError):
    """Update safety check failed."""


def validate_identity(package_id, source, version):
    if not isinstance(package_id, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._-]{0,255}",
        package_id,
    ):
        raise PreflightError("Invalid package identity.")

    if source not in {"winget", "msstore"}:
        raise PreflightError("Unsupported package source.")

    if not isinstance(version, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._+ -]{0,127}",
        version,
    ):
        raise PreflightError("Unsupported target version.")


def load_approval(db, approval_id):
    with connection(db) as con:
        row = con.execute(
            """
            SELECT a.*, s.created_at AS scan_created
            FROM approvals a
            JOIN scans s ON a.scan_id=s.id
            WHERE a.id=? AND a.status='approved'
            """,
            (approval_id,),
        ).fetchone()

        if row is None:
            raise PreflightError("Active approval required.")

        approval = dict(row)

        age = datetime.now(UTC) - datetime.fromisoformat(approval["scan_created"])

        if age < timedelta(0) or age > MAX_SCAN_AGE:
            raise PreflightError("Approval expired.")

        if con.execute(
            """
            SELECT 1 FROM exclusions
            WHERE package_id=? AND source=?
            """,
            (
                approval["package_id"],
                approval["source"],
            ),
        ).fetchone():
            raise PreflightError("Package excluded.")

        latest = con.execute(
            """
            SELECT id FROM scans
            ORDER BY created_at DESC, rowid DESC
            LIMIT 1
            """
        ).fetchone()

        if latest is None or latest["id"] != approval["scan_id"]:
            raise PreflightError("Current scan required.")

    validate_identity(
        approval["package_id"],
        approval["source"],
        approval["target_version"],
    )

    return approval


def live_check(approval):
    script = Path(__file__).resolve().parent.parent / "scripts" / "preflight_update.ps1"

    try:
        process = subprocess.run(
            [
                powershell_path(),
                "-NoProfile",
                "-NonInteractive",
                "-File",
                str(script),
                "-PackageId",
                approval["package_id"],
                "-Source",
                approval["source"],
                "-TargetVersion",
                approval["target_version"],
            ],
            capture_output=True,
            timeout=240,
            check=False,
            shell=False,
        )

    except (OSError, subprocess.TimeoutExpired) as error:
        raise PreflightError("Live package verification failed.") from error

    if process.returncode != 0:
        raise PreflightError(f"Verification exit code: {process.returncode}")

    if len(process.stdout) > 65536:
        raise PreflightError("Invalid response size.")

    try:
        result = json.loads(process.stdout.decode("utf-8-sig"))
    except (ValueError, UnicodeError) as error:
        raise PreflightError("Invalid verification response.") from error

    if not isinstance(result, dict):
        raise PreflightError("Invalid response format.")

    return result


def validate_live_result(approval, result):
    for field in (
        "package_id",
        "source",
        "installed_version",
        "target_version",
    ):
        if result.get(field) != approval[field]:
            raise PreflightError(f"Package state changed: {field}")

    if result.get("update_available") is not True:
        raise PreflightError("Update no longer available.")

    if result.get("target_available") is not True:
        raise PreflightError("Target no longer available.")

    if result.get("comparison") != "Lesser":
        raise PreflightError("Target is not a verified newer version.")


def prepare_update(db, approval_id):
    approval = load_approval(db, approval_id)
    result = live_check(approval)

    validate_live_result(approval, result)

    if load_approval(db, approval_id) != approval:
        raise PreflightError("Approval changed.")

    return {
        "approval_id": approval_id,
        "package_id": approval["package_id"],
        "source": approval["source"],
        "installed_version": approval["installed_version"],
        "target_version": approval["target_version"],
        "preflight_passed": True,
        "installation_started": False,
        "checked_at": datetime.now(UTC).isoformat(),
    }
