# Phase 4 — Ingestion Service

## Responsibility
Ingestion Service receives raw sensor messages from MQTT, validates them against the Phase 2 JSON Schema and Pydantic model, stores them in its own SQLite database, and records a `measurement.created` event in a transactional outbox.

## Database ownership
- SQLite file: `data/ingestion_service/measurements.db`
- Tables: `measurements`, `outbox_events`
- No other service may open this database.

## MQTT contract
- Input topic: `agri/v1/devices/{device_id}/measurements`
- Subscription filter: `agri/v1/devices/+/measurements`
- Output event topic: `agri/v1/measurements/created`
- MQTT QoS: 1

QoS 1 provides at-least-once delivery, not exactly-once delivery. Consumers must be idempotent and deduplicate by `event_id` in later phases. The outbox ensures a measurement and its outgoing event are committed together before publishing.

## HTTP API
- `GET /health` — database and MQTT readiness
- `GET /api/v1/measurements?device_id=SIM_ZONE_01&limit=50` — read-only inspection endpoint

## Run locally
```powershell
python -m uvicorn services.ingestion_service.app.main:app --reload --host 127.0.0.1 --port 8002
```

## Publish a test measurement
```powershell
python simulator/publish_mqtt_sample.py --device-id SIM_ZONE_01 --temperature 25 --air-humidity 60 --soil-moisture 45
```

The one-shot publisher sends MQTT directly. For a registered device with status events
and continuous measurements, use:

```powershell
python simulator/device_simulator.py --device-id SIM_ZONE_01 --name "Serre A" --zone "Zone A" --scenario mixed
```

The device simulator registers through the Gateway, publishes status on
`agri/devices/{device_id}/status`, and sends measurements on the ingestion topic.
It publishes `OFFLINE` on a clean exit and configures an MQTT last will for an
unexpected disconnect.
