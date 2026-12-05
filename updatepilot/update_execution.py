"""Controlled update execution and persistent execution history."""

import shutil
import subprocess
import uuid
from datetime import UTC, datetime, timedelta

from .database import connection, initialize
from .safety_policy import enforce_policy
from .update_preflight import (
    PreflightError,
    prepare_update,
    validate_identity,
)
from .update_store import MAX_SCAN_AGE, audit
from .winget_adapter import WingetAdapter


def now():
    return datetime.now(UTC).isoformat()


def initialize_execution(db):
    initialize(db)

    with connection(db) as con:
        con.executescript("""
            CREATE TABLE IF NOT EXISTS update_executions (
                id TEXT PRIMARY KEY,
                approval_id TEXT NOT NULL UNIQUE,
                package_id TEXT NOT NULL,
                source TEXT NOT NULL,
                installed_version TEXT NOT NULL,
                target_version TEXT NOT NULL,
                started_at TEXT NOT NULL,
                finished_at TEXT,
                status TEXT NOT NULL CHECK (
                    status IN (
                        'running',
                        'verified',
                        'failed',
                        'unverified'
                    )
                ),
                exit_code INTEGER,
                observed_version TEXT,
                FOREIGN KEY (approval_id)
                    REFERENCES approvals(id)
            );

            CREATE UNIQUE INDEX IF NOT EXISTS
                single_running_execution
            ON update_executions(status)
            WHERE status='running';
        """)


def build_arguments(plan):
    enforce_policy(plan)
    validate_identity(
        plan["package_id"],
        plan["source"],
        plan["target_version"],
    )

    if plan["source"] != "winget":
        raise PreflightError("Automatic execution for this source is unsupported.")

    return [
        "upgrade",
        "--id",
        plan["package_id"],
        "--exact",
        "--source",
        plan["source"],
        "--version",
        plan["target_version"],
        "--interactive",
    ]


def simulate_update(db, approval_id):
    plan = prepare_update(db, approval_id)
    arguments = build_arguments(plan)

    return {
        **plan,
        "arguments": arguments,
        "simulation": True,
        "installation_started": False,
    }


def reserve_execution(db, plan):
    execution_id = str(uuid.uuid4())

    with connection(db) as con:
        con.execute("BEGIN IMMEDIATE")

        approval = con.execute(
            """
            SELECT * FROM approvals
            WHERE id=? AND status='approved'
            """,
            (plan["approval_id"],),
        ).fetchone()

        # Atomic scan freshness validation
        if approval is not None:
            current_scan = con.execute(
                """
                SELECT id, created_at FROM scans
                ORDER BY created_at DESC, rowid DESC
                LIMIT 1
                """
            ).fetchone()

            if current_scan is None or current_scan["id"] != approval["scan_id"]:
                raise PreflightError("Current scan required.")

            age = datetime.now(UTC) - datetime.fromisoformat(current_scan["created_at"])

            if age < timedelta(0) or age > MAX_SCAN_AGE:
                raise PreflightError("Approval expired.")

            enforce_policy(plan)

        if approval is None:
            raise PreflightError("Approval no longer active.")

        for field in (
            "package_id",
            "source",
            "installed_version",
            "target_version",
        ):
            if approval[field] != plan[field]:
                raise PreflightError("Approval changed.")

        if con.execute(
            """
            SELECT 1 FROM exclusions
            WHERE package_id=? AND source=?
            """,
            (plan["package_id"], plan["source"]),
        ).fetchone():
            raise PreflightError("Package excluded.")

        if con.execute(
            """
            SELECT 1 FROM update_executions
            WHERE status='running'
            """
        ).fetchone():
            raise PreflightError("Another execution is active or unresolved.")

        con.execute(
            """
            INSERT INTO update_executions (
                id, approval_id, package_id, source,
                installed_version, target_version,
                started_at, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, 'running')
            """,
            (
                execution_id,
                plan["approval_id"],
                plan["package_id"],
                plan["source"],
                plan["installed_version"],
                plan["target_version"],
                now(),
            ),
        )

        con.execute(
            """
            UPDATE approvals
            SET status='revoked'
            WHERE id=?
            """,
            (plan["approval_id"],),
        )

        audit(
            con,
            "EXECUTION_RESERVED",
            {
                "execution_id": execution_id,
                "package_id": plan["package_id"],
            },
        )

    return execution_id


def run_installer(arguments):
    executable = shutil.which("winget")

    if not executable:
        raise PreflightError("WinGet unavailable.")

    process = subprocess.run(
        [executable, *arguments],
        shell=False,
        check=False,
    )

    return process.returncode


def observe_version(plan):
    packages = WingetAdapter().inventory()

    matches = [
        package.version
        for package in packages
        if package.package_id == plan["package_id"] and package.source == plan["source"]
    ]

    return matches[0] if len(matches) == 1 else None


def finish_execution(
    db,
    execution_id,
    status,
    exit_code,
    observed,
):
    with connection(db) as con:
        con.execute(
            """
            UPDATE update_executions
            SET status=?, finished_at=?,
                exit_code=?, observed_version=?
            WHERE id=? AND status='running'
            """,
            (
                status,
                now(),
                exit_code,
                observed,
                execution_id,
            ),
        )

        audit(
            con,
            "EXECUTION_FINISHED",
            {
                "execution_id": execution_id,
                "status": status,
                "exit_code": exit_code,
            },
        )


def execute_update(
    db,
    approval_id,
    confirmed=False,
    *,
    simulation=True,
):
    if simulation is not False:
        return simulate_update(db, approval_id)

    if confirmed is not True:
        raise PreflightError("Explicit installation confirmation required.")

    initialize_execution(db)

    plan = prepare_update(db, approval_id)
    arguments = build_arguments(plan)

    execution_id = reserve_execution(db, plan)

    exit_code = None
    observed = None
    status = "unverified"

    try:
        exit_code = run_installer(arguments)

        if exit_code != 0:
            status = "failed"
        else:
            observed = observe_version(plan)

            if observed == plan["target_version"]:
                status = "verified"

    except Exception:
        status = "unverified"

    finally:
        finish_execution(
            db,
            execution_id,
            status,
            exit_code,
            observed,
        )

    return {
        "execution_id": execution_id,
        "package_id": plan["package_id"],
        "target_version": plan["target_version"],
        "observed_version": observed,
        "status": status,
        "exit_code": exit_code,
        "simulation": False,
    }


def execution_history(db, limit=100):
    if type(limit) is not int or not 1 <= limit <= 1000:
        raise ValueError("Invalid history limit.")

    initialize_execution(db)

    with connection(db) as con:
        return [
            dict(row)
            for row in con.execute(
                """
                SELECT * FROM update_executions
                ORDER BY started_at DESC LIMIT ?
                """,
                (limit,),
            )
        ]
