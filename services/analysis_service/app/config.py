from pathlib import Path
import os

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = PROJECT_ROOT / "data" / "analysis_service"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DATABASE_URL = os.getenv(
    "ANALYSIS_DATABASE_URL",
    f"sqlite:///{(DATA_DIR / 'analysis.db').as_posix()}",
)

MQTT_BROKER_HOST = os.getenv("MQTT_BROKER_HOST", "127.0.0.1")
MQTT_BROKER_PORT = int(os.getenv("MQTT_BROKER_PORT", "1883"))
MQTT_KEEPALIVE = int(os.getenv("MQTT_KEEPALIVE", "60"))

MEASUREMENT_CREATED_TOPIC = "agri/v1/measurements/created"
MEASUREMENT_ANALYZED_TOPIC = "agri/v1/measurements/analyzed"
ANOMALY_DETECTED_TOPIC = "agri/v1/anomalies/detected"

SERVICE_NAME = "analysis-service"
SCHEMA_VERSION = "1.0"
