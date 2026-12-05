"""Local transactional storage for UpdatePilot AI."""

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DATA_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "UpdatePilotAI"

DB_PATH = DATA_DIR / "updatepilot.db"


@contextmanager
def connection(path: Path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    con = sqlite3.connect(path, timeout=10)
    con.row_factory = sqlite3.Row

    try:
        con.execute("PRAGMA foreign_keys = ON")
        con.execute("PRAGMA busy_timeout = 10000")

        yield con

        con.commit()

    except BaseException:
        con.rollback()
        raise

    finally:
        con.close()


def initialize(path: Path = DB_PATH):
    with connection(path) as con:
        con.executescript("""
            CREATE TABLE IF NOT EXISTS scans (
                id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                provider TEXT NOT NULL,
                update_count INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS scan_updates (
                scan_id TEXT NOT NULL,
                package_id TEXT NOT NULL COLLATE NOCASE,
                source TEXT NOT NULL COLLATE NOCASE,
                name TEXT NOT NULL,
                installed_version TEXT NOT NULL,
                available_versions TEXT NOT NULL,
                PRIMARY KEY (scan_id, package_id, source),
                FOREIGN KEY (scan_id)
                    REFERENCES scans(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS exclusions (
                package_id TEXT NOT NULL COLLATE NOCASE,
                source TEXT NOT NULL COLLATE NOCASE,
                reason TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (package_id, source)
            );

            CREATE TABLE IF NOT EXISTS approvals (
                id TEXT PRIMARY KEY,
                scan_id TEXT NOT NULL,
                package_id TEXT NOT NULL COLLATE NOCASE,
                source TEXT NOT NULL COLLATE NOCASE,
                installed_version TEXT NOT NULL,
                target_version TEXT NOT NULL,
                created_at TEXT NOT NULL,
                status TEXT NOT NULL CHECK (
                    status IN ('approved', 'revoked')
                ),
                FOREIGN KEY (scan_id, package_id, source)
                    REFERENCES scan_updates(
                        scan_id, package_id, source
                    )
            );

            CREATE UNIQUE INDEX IF NOT EXISTS
                unique_active_approval
            ON approvals (package_id, source)
            WHERE status = 'approved';

            CREATE TABLE IF NOT EXISTS audit_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event TEXT NOT NULL,
                details TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS scan_date_index
                ON scans(created_at);

            CREATE INDEX IF NOT EXISTS audit_date_index
                ON audit_events(created_at);
        """)
