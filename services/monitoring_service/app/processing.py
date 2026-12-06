import json
from datetime import datetime, timezone
from typing import Any
from .database import connect


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def _parse_ts(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _first(data: dict, *keys):
    for key in keys:
        value = data.get(key)
        if value is not None and value != "":
            return value
    return None


def normalize_event(payload: dict[str, Any], topic: str = "") -> dict:
    """Normalize common event-envelope and plain-payload formats."""
    data = payload.get("payload") if isinstance(payload.get("payload"), dict) else payload
    device_id = _first(data, "device_id", "deviceId", "device", "id")
    if isinstance(device_id, dict):
        device_id = _first(device_id, "device_id", "id", "name")
    if not device_id:
        # Fallback for topic patterns such as agri/devices/<device_id>/status
        parts = topic.split("/")
        if len(parts) >= 4 and parts[-1] in {"status", "state"}:
            device_id = parts[-2]
    if not device_id:
        raise ValueError("Événement ignoré : device_id absent du payload et du topic")

    event_type = _first(payload, "event_type", "type", "eventType") or _first(data, "event_type", "type") or "measurement.created"
    status = _first(data, "status", "device_status", "state", "availability")
    timestamp = _first(payload, "occurred_at", "timestamp", "created_at") or _first(data, "occurred_at", "timestamp", "created_at") or utc_now()
    event_id = _first(payload, "event_id", "id") or _first(data, "event_id")
    return {
        "device_id": str(device_id),
        "event_type": str(event_type),
        "reported_status": str(status).lower() if status is not None else None,
        "observed_at": str(timestamp),
        "event_id": str(event_id) if event_id else None,
        "payload": payload,
    }


def process_event(db_path: str, payload: dict, topic: str = "") -> dict:
    event = normalize_event(payload, topic)
    encoded = json.dumps(event["payload"], ensure_ascii=False, separators=(",", ":"))
    with connect(db_path) as conn:
        if event["event_id"]:
            exists = conn.execute(
                "SELECT id FROM monitoring_history WHERE event_id = ?",
                (event["event_id"],)
            ).fetchone()
            if exists:
                return {"accepted": True, "duplicate": True, "device_id": event["device_id"]}

        conn.execute("""
            INSERT INTO monitoring_history
            (event_id, device_id, event_type, reported_status, observed_at, payload)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (event["event_id"], event["device_id"], event["event_type"],
              event["reported_status"], event["observed_at"], encoded))

        existing = conn.execute(
            "SELECT last_seen_at FROM device_status WHERE device_id = ?",
            (event["device_id"],)
        ).fetchone()
        new_ts = _parse_ts(event["observed_at"])
        old_ts = _parse_ts(existing["last_seen_at"]) if existing else None

        if existing is None or new_ts is None or old_ts is None or new_ts >= old_ts:
            conn.execute("""
                INSERT INTO device_status(device_id, reported_status, last_seen_at, last_event_type, last_payload)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(device_id) DO UPDATE SET
                  reported_status=excluded.reported_status,
                  last_seen_at=excluded.last_seen_at,
                  last_event_type=excluded.last_event_type,
                  last_payload=excluded.last_payload
            """, (event["device_id"], event["reported_status"], event["observed_at"],
                  event["event_type"], encoded))

        conn.commit()
    return {"accepted": True, "duplicate": False, "device_id": event["device_id"]}