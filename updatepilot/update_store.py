"""Scan history, exclusions and explicit update approvals."""

import json
import uuid
from datetime import UTC, datetime, timedelta

from .database import connection, initialize

MAX_SCAN_AGE = timedelta(minutes=15)


def now():
    return datetime.now(UTC).isoformat()


def audit(con, event, details):
    con.execute(
        """
        INSERT INTO audit_events(event, details, created_at)
        VALUES (?, ?, ?)
        """,
        (event, json.dumps(details), now()),
    )


def save_scan(db, result):
    initialize(db)

    updates = result["updates"]

    if not isinstance(updates, list) or len(updates) > 10000:
        raise ValueError("Invalid scan size.")

    scan_id = str(uuid.uuid4())

    with connection(db) as con:
        con.execute("BEGIN IMMEDIATE")

        con.execute("UPDATE approvals SET status='revoked' WHERE status='approved'")

        con.execute(
            "INSERT INTO scans VALUES (?, ?, ?, ?)",
            (
                scan_id,
                now(),
                result["provider"],
                len(updates),
            ),
        )

        for item in updates:
            con.execute(
                """
                INSERT INTO scan_updates
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    scan_id,
                    item["package_id"],
                    item["source"],
                    item["name"],
                    item["installed_version"] or "",
                    json.dumps(item["available_versions"]),
                ),
            )

        audit(
            con,
            "SCAN_SAVED",
            {
                "scan_id": scan_id,
                "count": len(updates),
            },
        )

    return scan_id


def latest_scan(db):
    initialize(db)

    with connection(db) as con:
        scan = con.execute(
            """
            SELECT * FROM scans
            ORDER BY created_at DESC, rowid DESC
            LIMIT 1
            """
        ).fetchone()

        if scan is None:
            return None

        rows = con.execute(
            """
            SELECT u.*,
                EXISTS (
                    SELECT 1 FROM exclusions e
                    WHERE e.package_id = u.package_id
                    AND e.source = u.source
                ) AS excluded
            FROM scan_updates u
            WHERE u.scan_id = ?
            ORDER BY u.name COLLATE NOCASE
            """,
            (scan["id"],),
        ).fetchall()

        result = dict(scan)
        result["updates"] = []

        for row in rows:
            item = dict(row)
            item["available_versions"] = json.loads(item["available_versions"])
            item["excluded"] = bool(item["excluded"])

            result["updates"].append(item)

        return result


def add_exclusion(db, package_id, source, reason):
    if not reason.strip() or len(reason) > 1000:
        raise ValueError("Invalid exclusion reason.")

    initialize(db)

    with connection(db) as con:
        con.execute("BEGIN IMMEDIATE")

        con.execute(
            """
            INSERT INTO exclusions VALUES (?, ?, ?, ?)
            ON CONFLICT(package_id, source)
            DO UPDATE SET
                reason=excluded.reason,
                created_at=excluded.created_at
            """,
            (package_id, source, reason.strip(), now()),
        )

        con.execute(
            """
            UPDATE approvals SET status='revoked'
            WHERE package_id=? AND source=?
            AND status='approved'
            """,
            (package_id, source),
        )

        audit(
            con,
            "PACKAGE_EXCLUDED",
            {
                "package_id": package_id,
                "source": source,
            },
        )


def remove_exclusion(db, package_id, source):
    initialize(db)

    with connection(db) as con:
        con.execute(
            """
            DELETE FROM exclusions
            WHERE package_id=? AND source=?
            """,
            (package_id, source),
        )

        audit(
            con,
            "EXCLUSION_REMOVED",
            {
                "package_id": package_id,
                "source": source,
            },
        )


def list_exclusions(db):
    initialize(db)

    with connection(db) as con:
        return [
            dict(row)
            for row in con.execute("SELECT * FROM exclusions ORDER BY package_id")
        ]


def approve_update(
    db,
    scan_id,
    package_id,
    source,
    target_version,
    confirmed=False,
):
    if confirmed is not True:
        raise ValueError("Explicit confirmation required.")

    initialize(db)

    with connection(db) as con:
        con.execute("BEGIN IMMEDIATE")

        scan = con.execute(
            """
            SELECT * FROM scans
            ORDER BY created_at DESC, rowid DESC
            LIMIT 1
            """
        ).fetchone()

        if scan is None or scan["id"] != scan_id:
            raise ValueError("Current scan required.")

        age = datetime.now(UTC) - datetime.fromisoformat(scan["created_at"])

        if age > MAX_SCAN_AGE or age < timedelta(0):
            raise ValueError("Scan expired.")

        item = con.execute(
            """
            SELECT * FROM scan_updates
            WHERE scan_id=? AND package_id=? AND source=?
            """,
            (scan_id, package_id, source),
        ).fetchone()

        if item is None:
            raise ValueError("Unknown package.")

        if con.execute(
            """
            SELECT 1 FROM exclusions
            WHERE package_id=? AND source=?
            """,
            (package_id, source),
        ).fetchone():
            raise ValueError("Package excluded.")

        versions = json.loads(item["available_versions"])

        if not target_version or target_version not in versions:
            raise ValueError("Unknown target version.")

        installed = item["installed_version"]

        if not installed or installed.casefold() == "unknown":
            raise ValueError("Unknown installed version.")

        if target_version.casefold() == installed.casefold():
            raise ValueError("Version already installed.")

        con.execute(
            """
            UPDATE approvals SET status='revoked'
            WHERE package_id=? AND source=?
            AND status='approved'
            """,
            (package_id, source),
        )

        approval_id = str(uuid.uuid4())

        con.execute(
            """
            INSERT INTO approvals
            VALUES (?, ?, ?, ?, ?, ?, ?, 'approved')
            """,
            (
                approval_id,
                scan_id,
                package_id,
                source,
                installed,
                target_version,
                now(),
            ),
        )

        audit(
            con,
            "UPDATE_APPROVED",
            {
                "approval_id": approval_id,
                "package_id": package_id,
                "target_version": target_version,
            },
        )

    return {
        "approval_id": approval_id,
        "package_id": package_id,
        "target_version": target_version,
        "status": "approved",
        "installed": False,
    }


def list_approvals(db):
    initialize(db)

    with connection(db) as con:
        return [
            dict(row)
            for row in con.execute(
                """
                SELECT * FROM approvals
                ORDER BY created_at DESC
                """
            )
        ]


def revoke_approval(db, approval_id):
    initialize(db)

    with connection(db) as con:
        result = con.execute(
            """
            UPDATE approvals SET status='revoked'
            WHERE id=? AND status='approved'
            """,
            (approval_id,),
        )

        if result.rowcount != 1:
            raise ValueError("Active approval not found.")

        audit(
            con,
            "APPROVAL_REVOKED",
            {
                "approval_id": approval_id,
            },
        )


def history(db, limit=100):
    if type(limit) is not int or not 1 <= limit <= 1000:
        raise ValueError("Invalid history limit.")

    initialize(db)

    with connection(db) as con:
        return [
            dict(row)
            for row in con.execute(
                """
                SELECT * FROM audit_events
                ORDER BY id DESC LIMIT ?
                """,
                (limit,),
            )
        ]
