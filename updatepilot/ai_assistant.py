"""Persistent advisory assessments and update review planning."""

import json
from datetime import UTC, datetime, timedelta

from .ai_assessment import assess_update
from .database import connection, initialize
from .ollama_client import MODEL
from .update_store import latest_scan

CACHE_TTL = timedelta(hours=12)
ASSESSMENT_REVISION = "1"


def initialize_assessments(db):
    initialize(db)

    with connection(db) as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS ai_assessments (
                package_id TEXT NOT NULL,
                source TEXT NOT NULL,
                installed_version TEXT NOT NULL,
                target_version TEXT NOT NULL,
                model TEXT NOT NULL,
                revision TEXT NOT NULL,
                result TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (
                    package_id, source,
                    installed_version, target_version,
                    model, revision
                )
            )
        """)


def cache_key(package, target_version, model=MODEL):
    return (
        package["package_id"],
        package["source"],
        package["installed_version"] or "",
        target_version,
        model,
        ASSESSMENT_REVISION,
    )


def cached_assessment(db, package, target_version, model=MODEL):
    initialize_assessments(db)

    with connection(db) as con:
        row = con.execute(
            """
            SELECT result, created_at
            FROM ai_assessments
            WHERE package_id=? AND source=?
            AND installed_version=? AND target_version=?
            AND model=? AND revision=?
            """,
            cache_key(package, target_version, model),
        ).fetchone()

    if row is None:
        return None

    try:
        age = datetime.now(UTC) - datetime.fromisoformat(row["created_at"])

        if age < timedelta(0) or age > CACHE_TTL:
            return None

        result = json.loads(row["result"])

        if not isinstance(result, dict):
            return None

        if result.get("assessment_source") != "ollama":
            return None

        return result

    except (ValueError, TypeError):
        return None


def review_update(
    db,
    package,
    target_version,
    *,
    use_ai=True,
    refresh=False,
    model=MODEL,
):
    baseline = assess_update(
        package,
        target_version,
        use_ai=False,
    )

    if baseline["blocked"] or not use_ai:
        return {
            **baseline,
            "cached": False,
        }

    if not refresh:
        cached = cached_assessment(db, package, target_version, model)

        if cached is not None:
            from .ai_assessment import validate_assessment
            from .ollama_client import OllamaError

            try:
                advisory = validate_assessment(
                    {
                        key: cached.get(key)
                        for key in (
                            "priority",
                            "summary",
                            "considerations",
                        )
                    }
                )

                return {
                    **baseline,
                    **advisory,
                    "assessment_source": "ollama",
                    "model": model,
                    "cached": True,
                }

            except OllamaError:
                pass

    result = assess_update(
        package,
        target_version,
        use_ai=True,
        model=model,
    )

    if result["assessment_source"] == "ollama":
        initialize_assessments(db)

        with connection(db) as con:
            con.execute(
                """
                INSERT INTO ai_assessments
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (
                    package_id, source,
                    installed_version, target_version,
                    model, revision
                )
                DO UPDATE SET
                    result=excluded.result,
                    created_at=excluded.created_at
                """,
                (
                    *cache_key(package, target_version, model),
                    json.dumps(result, ensure_ascii=False),
                    datetime.now(UTC).isoformat(),
                ),
            )

    return {
        **result,
        "cached": False,
    }


def build_review_queue(db):
    scan = latest_scan(db)

    if scan is None:
        return {
            "scan_available": False,
            "items": [],
        }

    items = []

    for package in scan["updates"]:
        installed = package["installed_version"]

        candidates = [
            version for version in package["available_versions"] if version != installed
        ]

        candidates = list(dict.fromkeys(candidates))

        if package["excluded"]:
            status = "excluded"
        elif not candidates:
            status = "manual_review"
        else:
            status = "version_review_required"

        items.append(
            {
                "package_id": package["package_id"],
                "name": package["name"],
                "source": package["source"],
                "installed_version": installed,
                "candidate_versions": candidates,
                "target_verified": False,
                "status": status,
                "approval_required": True,
            }
        )

    items.sort(
        key=lambda item: (
            item["status"] == "excluded",
            item["name"].casefold(),
        )
    )

    return {
        "scan_available": True,
        "scan_id": scan["id"],
        "scanned_at": scan["created_at"],
        "items": items,
        "automatic_execution": False,
        "security_priority_verified": False,
    }
