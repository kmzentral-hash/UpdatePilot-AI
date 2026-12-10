"""Persistent application preferences."""

from .database import connection, initialize

DEFAULT_SETTINGS = {
    "model": "gemma4:latest",
    "ai_enabled": True,
}


def initialize_settings(db):
    initialize(db)

    with connection(db) as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)


def get_settings(db, *, adaptive: bool = False, startup_model: str | None = None):
    initialize_settings(db)

    with connection(db) as con:
        values = dict(con.execute("SELECT key, value FROM app_settings").fetchall())

    model = values.get("model", startup_model or DEFAULT_SETTINGS["model"])
    ai_enabled = values.get("ai_enabled", "true") == "true"
    if adaptive and startup_model is None and "model" not in values:
        ai_enabled = False
    return {"model": model, "ai_enabled": ai_enabled}


def save_settings(
    db,
    model,
    ai_enabled,
    installed_models,
):
    if not isinstance(model, str) or not model or len(model) > 256:
        raise ValueError("Invalid model name.")

    if model not in installed_models:
        raise ValueError("Model is not locally installed.")

    if type(ai_enabled) is not bool:
        raise ValueError("Invalid AI preference.")

    initialize_settings(db)

    with connection(db) as con:
        con.execute("BEGIN IMMEDIATE")

        con.executemany(
            """
            INSERT INTO app_settings(key, value)
            VALUES (?, ?)
            ON CONFLICT(key)
            DO UPDATE SET value=excluded.value
            """,
            (
                ("model", model),
                ("ai_enabled", str(ai_enabled).lower()),
            ),
        )

    return get_settings(db)
