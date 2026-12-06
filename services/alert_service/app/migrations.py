import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import Engine, inspect


_ADDITIVE_COLUMNS = {
    "analysis_id": "VARCHAR(128)",
    "acknowledged_at": "DATETIME",
}


def migrate_alert_schema(engine: Engine) -> None:
    inspector = inspect(engine)
    if not inspector.has_table("alerts"):
        return

    existing_columns = {column["name"] for column in inspector.get_columns("alerts")}
    missing_columns = {
        name: sql_type
        for name, sql_type in _ADDITIVE_COLUMNS.items()
        if name not in existing_columns
    }
    if not missing_columns:
        return
    if engine.dialect.name != "sqlite":
        raise RuntimeError("Automatic additive Alert migrations currently support SQLite only.")

    database = engine.url.database
    if database and database != ":memory:" and not database.startswith("file:"):
        database_path = Path(database).resolve()
        if not database_path.exists():
            raise FileNotFoundError(f"Alert database does not exist: {database_path}")
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        backup_path = database_path.with_name(
            f"{database_path.name}.pre-migration-{timestamp}.bak"
        )
        source = sqlite3.connect(database_path)
        backup = sqlite3.connect(backup_path)
        try:
            source.backup(backup)
        finally:
            backup.close()
            source.close()

    with engine.begin() as connection:
        for name, sql_type in missing_columns.items():
            connection.exec_driver_sql(
                f"ALTER TABLE alerts ADD COLUMN {name} {sql_type}"
            )
