import sqlite3

from sqlalchemy import create_engine, inspect, text

from services.alert_service.app.migrations import migrate_alert_schema


def test_legacy_alert_columns_are_added_after_database_backup(tmp_path):
    database_path = tmp_path / "legacy_alerts.db"
    engine = create_engine(f"sqlite:///{database_path.as_posix()}")
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("""
                CREATE TABLE alerts (
                    id INTEGER PRIMARY KEY,
                    alert_id VARCHAR(36) NOT NULL,
                    source_measurement_id VARCHAR(36) NOT NULL,
                    device_id VARCHAR(80) NOT NULL,
                    alert_type VARCHAR(50) NOT NULL,
                    severity VARCHAR(20) NOT NULL,
                    message VARCHAR(500) NOT NULL,
                    status VARCHAR(20) NOT NULL,
                    created_at DATETIME NOT NULL,
                    resolved_at DATETIME
                )
            """)
            connection.execute(
                text("""
                    INSERT INTO alerts (
                        id, alert_id, source_measurement_id, device_id, alert_type,
                        severity, message, status, created_at, resolved_at
                    ) VALUES (
                        1, 'alert-1', 'measurement-1', 'device-1', 'HIGH_TEMPERATURE',
                        'CRITICAL', 'Too hot', 'NEW', '2026-12-03 12:00:00', NULL
                    )
                """)
            )

        migrate_alert_schema(engine)

        columns = {column["name"] for column in inspect(engine).get_columns("alerts")}
        assert {"analysis_id", "acknowledged_at"} <= columns
        with engine.connect() as connection:
            row = connection.execute(
                text("""
                    SELECT alert_id, source_measurement_id, analysis_id, acknowledged_at
                    FROM alerts WHERE id = 1
                """)
            ).one()
        assert tuple(row) == ("alert-1", "measurement-1", None, None)

        backups = list(tmp_path.glob("legacy_alerts.db.pre-migration-*.bak"))
        assert len(backups) == 1
        backup = sqlite3.connect(backups[0])
        try:
            backed_up_row = backup.execute(
                "SELECT alert_id, source_measurement_id FROM alerts WHERE id = 1"
            ).fetchone()
        finally:
            backup.close()
        assert backed_up_row == ("alert-1", "measurement-1")

        migrate_alert_schema(engine)
        assert len(list(tmp_path.glob("legacy_alerts.db.pre-migration-*.bak"))) == 1
    finally:
        engine.dispose()
