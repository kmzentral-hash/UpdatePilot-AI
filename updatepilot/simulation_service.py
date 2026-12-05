"""Explicit approval and non-installing update simulation."""

from .safety_policy import enforce_policy
from .update_execution import simulate_update
from .update_store import (
    approve_update,
    latest_scan,
    revoke_approval,
)


def prepare_simulation(
    db,
    package_id: str,
    source: str,
    target_version: str,
    confirmed: bool,
):
    if confirmed is not True:
        raise ValueError("Explicit confirmation required.")

    scan = latest_scan(db)

    if scan is None:
        raise ValueError("An update scan is required.")

    matches = [
        item
        for item in scan["updates"]
        if item["package_id"] == package_id and item["source"] == source
    ]

    if len(matches) != 1:
        raise ValueError("Package not found.")

    package = matches[0]

    if package["excluded"]:
        raise ValueError("Package is excluded.")

    enforce_policy(
        {
            "package_id": package_id,
            "source": source,
            "target_version": target_version,
        }
    )

    approval = approve_update(
        db,
        scan["id"],
        package_id,
        source,
        target_version,
        confirmed=True,
    )

    approval_id = approval["approval_id"]

    try:
        result = simulate_update(db, approval_id)

        return {
            "package_id": package_id,
            "source": source,
            "target_version": target_version,
            "preflight_passed": result["preflight_passed"],
            "simulation": True,
            "installation_started": False,
            "installation_enabled": False,
        }
    finally:
        # Simulation approvals cannot be reused.
        revoke_approval(db, approval_id)
