import json
from pathlib import Path
from uuid import UUID

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from simulator.mqtt_events import (
    make_status_event,
    measurement_topic,
    status_topic,
)


ROOT = Path(__file__).resolve().parents[2]


def test_simulator_topics_and_status_event_match_contract():
    event = make_status_event("SENSOR-1", "online")
    event_schema = json.loads(
        (ROOT / "contracts" / "events" / "device.status.changed.v1.schema.json")
        .read_text(encoding="utf-8")
    )
    payload_schema = json.loads(
        (ROOT / "contracts" / "schemas" / "device_status.schema.json")
        .read_text(encoding="utf-8")
    )

    assert measurement_topic("SENSOR-1") == "agri/v1/devices/SENSOR-1/measurements"
    assert status_topic("SENSOR-1") == "agri/devices/SENSOR-1/status"
    assert event["event_type"] == event_schema["properties"]["event_type"]["const"]
    UUID(event["event_id"])
    Draft202012Validator(
        payload_schema,
        format_checker=FormatChecker(),
    ).validate(event["payload"])


def test_simulator_rejects_unknown_status():
    with pytest.raises(ValueError, match="ONLINE or OFFLINE"):
        make_status_event("SENSOR-1", "unknown")
