# Phase 3 — Device Service

## Responsibility
Device Service is the single owner of the device registry. It stores device identity and descriptive metadata only. It does not store sensor measurements, analysis results, alerts, or monitoring history.

## Storage ownership
- SQLite file: `data/device_service/devices.db`
- Table: `devices`
- Primary key: `device_id`
- No other service is allowed to open this database file.

## HTTP API
- `GET /health` — service and database health
- `POST /api/v1/devices` — register a device
- `GET /api/v1/devices` — list active devices
- `GET /api/v1/devices?include_inactive=true` — include deactivated devices
- `GET /api/v1/devices/{device_id}` — retrieve one device
- `PATCH /api/v1/devices/{device_id}` — update metadata or active status
- `DELETE /api/v1/devices/{device_id}` — soft-deactivate; does not physically delete the row

## Run locally
From the project root, with the virtual environment activated:

```powershell
python -m uvicorn services.device_service.app.main:app --reload --host 127.0.0.1 --port 8001
```

Open Swagger at `http://127.0.0.1:8001/docs`.

## Important migration rule
Do not copy or delete records from the legacy `agri_iot.db` automatically in this phase. First validate this service independently. Migration of existing device records will be a separate controlled step, with a backup and duplicate checks.
