# Phase 6 — Alert Service

Microservice indépendant qui consomme `anomaly.detected.v1` sur
`agri/v1/anomalies/detected`, enregistre les alertes dans SQLite, et publie
`alert.created.v1` sur `agri/v1/alerts/created` via une table Outbox.

## Lancement depuis la racine du projet

```powershell
python -m pip install -r services\alert_service\requirements.txt
python -m uvicorn services.alert_service.app.main:app --host 127.0.0.1 --port 8004
```

Variables facultatives : `MQTT_HOST`, `MQTT_PORT`, `MQTT_USERNAME`,
`MQTT_PASSWORD`, `ALERT_DATABASE_URL`, `ALERT_DATA_DIR`.

API : `/health`, `/docs`, `/api/v1/alerts`.
