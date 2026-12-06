# API Gateway — Agri IoT Platform (Phase 9)

## Purpose
The Gateway is a REST reverse proxy / single entry point. It forwards HTTP requests to
existing services. It does **not** contain device, ingestion, analysis, alert or monitoring
business rules, and it does not connect directly to MQTT.

## Routes
- `GET /health`
- `GET /api/v1` (route directory)
- `/api/v1/devices/{path}` -> `DEVICE_SERVICE_URL/{path}`
- `/api/v1/ingestion/{path}` -> `INGESTION_SERVICE_URL/{path}`
- `/api/v1/analysis/{path}` -> `ANALYSIS_SERVICE_URL/{path}`
- `/api/v1/alerts` -> `ALERT_SERVICE_URL/api/v1/alerts`
- `/api/v1/alerts/{path}` -> `ALERT_SERVICE_URL/api/v1/alerts/{path}`
- `/api/v1/monitoring/{path}` -> `MONITORING_SERVICE_URL/{path}`

For devices, ingestion, analysis, and monitoring, the segment after the service name
is forwarded unchanged to the upstream root. For example,
`/api/v1/monitoring/health` is sent to `http://127.0.0.1:8005/health`.

The Alert Service exposes its API under `/api/v1/alerts`, so the Gateway maps
`/api/v1/alerts` and its child paths directly to that upstream prefix. For example,
`/api/v1/alerts?status=OPEN` is sent to
`http://127.0.0.1:8004/api/v1/alerts?status=OPEN`, and
`/api/v1/alerts/{alert_id}` is sent to
`http://127.0.0.1:8004/api/v1/alerts/{alert_id}`. The previous explicit form
`/api/v1/alerts/api/v1/alerts` remains supported and resolves to the same list endpoint.

## Windows / PowerShell installation

From the project root:
```powershell
New-Item -ItemType Directory -Force .\services\api_gateway
# Extract the ZIP into the PROJECT ROOT, preserving the services\api_gateway path.
Expand-Archive -Path "$env:USERPROFILE\Downloads\api_gateway_phase9.zip" -DestinationPath "." -Force
```
Do not overwrite an existing `services\api_gateway` without inspecting it first.

## Run locally

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r .\services\api_gateway\requirements.txt
Copy-Item .\services\api_gateway\.env.example .\services\api_gateway\.env
$env:DEVICE_SERVICE_URL="http://127.0.0.1:8001"
$env:INGESTION_SERVICE_URL="http://127.0.0.1:8002"
$env:ANALYSIS_SERVICE_URL="http://127.0.0.1:8003"
$env:ALERT_SERVICE_URL="http://127.0.0.1:8004"
$env:MONITORING_SERVICE_URL="http://127.0.0.1:8005"
python -m uvicorn app.main:app --app-dir .\services\api_gateway --host 0.0.0.0 --port 8000 --reload
```

Open:
- `http://127.0.0.1:8000/health`
- `http://127.0.0.1:8000/api/v1`
- `http://127.0.0.1:8000/docs`

Start the downstream services first. The Alert Service port `8004` is a provisional default:
confirm the actual port from its configuration before using it.

## Tests

Run from the project root:
```powershell
python -m pytest .\services\api_gateway\tests -v
```
The tests validate Gateway health, route directory, alert-path forwarding, response
handling, and unknown-route behavior. They use a mocked upstream; run the services and
call a known endpoint through the Gateway for a live integration check.

Example:
```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/alerts
```

## Integration rules
1. Confirm each service's real port and route paths before integration.
2. Keep each service's business logic and database independent.
3. Do not use `localhost` between containers in Docker Compose; use Compose service DNS names.
4. Do not add MQTT subscriptions or database access to the Gateway.
5. Gateway `502` means upstream connection failure; `504` means timeout.
6. Do not claim Phase 9 integration complete until each real downstream route has been tested.

## Docker
Build from this directory:
```powershell
docker build -t agri-api-gateway .\services\api_gateway
```
When used in Compose, set URLs to service DNS names, for example
`http://device-service:8001`, not `localhost`. Compose service names and ports must match
your actual compose file.
