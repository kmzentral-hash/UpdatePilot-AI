"""Read-only inspection of unresolved update executions."""

from .database import connection
from .update_execution import initialize_execution


def unresolved_executions(db):
    initialize_execution(db)

    with connection(db) as con:
        rows = con.execute(
            """
            SELECT *
            FROM update_executions
            WHERE status IN ('running', 'unverified')
            ORDER BY started_at DESC
            """
        ).fetchall()

    return [
        {
            **dict(row),
            "manual_review_required": True,
            "automatic_retry_allowed": False,
        }
        for row in rows
    ]


def execution_health(db):
    unresolved = unresolved_executions(db)

    running = [item for item in unresolved if item["status"] == "running"]

    return {
        "execution_blocked": bool(running),
        "running_or_interrupted": len(running),
        "unverified_count": sum(item["status"] == "unverified" for item in unresolved),
        "automatic_recovery_enabled": False,
        "unresolved": unresolved,
    }
