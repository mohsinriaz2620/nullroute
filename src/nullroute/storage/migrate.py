"""Embedded numbered SQL migration runner."""

from __future__ import annotations

from importlib import resources

from nullroute.storage.db import Database


async def apply_migrations(db: Database) -> list[str]:
    """Apply unapplied *.sql migrations in order and return their filenames."""
    conn = db.conn
    await conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version TEXT PRIMARY KEY,
            applied_at REAL NOT NULL DEFAULT (unixepoch('now'))
        );
        """
    )
    await conn.commit()

    cursor = await conn.execute("SELECT version FROM schema_migrations")
    applied_rows = await cursor.fetchall()
    applied = {str(r["version"]) for r in applied_rows}

    pkg = resources.files("nullroute.storage").joinpath("migrations")
    sql_files = sorted(
        (item for item in pkg.iterdir() if item.name.endswith(".sql")),
        key=lambda p: p.name,
    )

    newly_applied: list[str] = []
    for sql_file in sql_files:
        if sql_file.name in applied:
            continue
        script = sql_file.read_text(encoding="utf-8")
        await conn.executescript(script)
        await conn.execute(
            "INSERT INTO schema_migrations (version) VALUES (?)",
            (sql_file.name,),
        )
        await conn.commit()
        newly_applied.append(sql_file.name)

    return newly_applied
