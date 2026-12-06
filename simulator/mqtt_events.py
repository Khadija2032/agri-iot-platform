from datetime import datetime, timezone
from uuid import uuid4


def measurement_topic(device_id: str) -> str:
    return f"agri/v1/devices/{device_id}/measurements"


def status_topic(device_id: str) -> str:
    return f"agri/devices/{device_id}/status"


def make_status_event(device_id: str, status: str) -> dict:
    normalized_status = status.upper()
    if normalized_status not in {"ONLINE", "OFFLINE"}:
        raise ValueError("Device status must be ONLINE or OFFLINE.")

    changed_at = datetime.now(timezone.utc).isoformat()
    return {
        "event_id": str(uuid4()),
        "event_type": "device.status.changed",
        "schema_version": "1.0",
        "occurred_at": changed_at,
        "producer": "device-simulator",
        "correlation_id": None,
        "payload": {
            "device_id": device_id,
            "status": normalized_status,
            "last_seen_at": changed_at,
            "changed_at": changed_at,
            "reason": "Simulator connection state changed.",
        },
    }
