import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = Path(os.getenv("ALERT_DATA_DIR", PROJECT_ROOT / "data" / "alert_service"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

DATABASE_URL = os.getenv(
    "ALERT_DATABASE_URL",
    f"sqlite:///{(DATA_DIR / 'alerts.db').as_posix()}",
)
MQTT_HOST = os.getenv("MQTT_HOST", "127.0.0.1")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USERNAME = os.getenv("MQTT_USERNAME") or None
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD") or None
ANOMALY_TOPIC = "agri/v1/anomalies/detected"
ALERT_CREATED_TOPIC = "agri/v1/alerts/created"
SERVICE_NAME = "alert-service"
MQTT_ENABLED = os.getenv("ALERT_MQTT_ENABLED", "true").lower() == "true"
