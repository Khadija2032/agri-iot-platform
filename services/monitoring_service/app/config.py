import os
from dataclasses import dataclass

@dataclass
class Settings:
    host: str = os.getenv("MONITORING_HOST", "0.0.0.0")
    port: int = int(os.getenv("MONITORING_PORT", "8005"))
    db_path: str = os.getenv("MONITORING_DB_PATH", "data/monitoring_service/monitoring.db")
    mqtt_enabled: bool = os.getenv("MQTT_ENABLED", "true").lower() in {"1", "true", "yes"}
    mqtt_host: str = os.getenv("MQTT_HOST", "localhost")
    mqtt_port: int = int(os.getenv("MQTT_PORT", "1883"))
    mqtt_client_id: str = os.getenv("MQTT_CLIENT_ID", "agri-monitoring-service")
    status_topic: str = os.getenv("MQTT_STATUS_TOPIC", "agri/devices/+/status")
    measurement_topic: str = os.getenv("MQTT_MEASUREMENT_TOPIC", "agri/v1/measurements/created")
    offline_after_seconds: int = int(os.getenv("MONITORING_OFFLINE_AFTER_SECONDS", "300"))

settings = Settings()

