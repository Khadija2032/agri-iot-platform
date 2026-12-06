import sqlite3
from pathlib import Path
from contextlib import contextmanager

def connect(db_path: str):
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def initialize(db_path: str):
    with connect(db_path) as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS device_status (
            device_id TEXT PRIMARY KEY,
            reported_status TEXT,
            last_seen_at TEXT NOT NULL,
            last_event_type TEXT NOT NULL,
            last_payload TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS monitoring_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id TEXT UNIQUE,
            device_id TEXT NOT NULL,
            event_type TEXT NOT NULL,
            reported_status TEXT,
            observed_at TEXT NOT NULL,
            payload TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_monitoring_history_device_time
        ON monitoring_history(device_id, observed_at DESC);
        """)
        conn.commit()
