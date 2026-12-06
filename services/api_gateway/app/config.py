from functools import lru_cache
from pydantic import BaseModel
import os

class Settings(BaseModel):
    service_name: str = "api-gateway"
    host: str = "0.0.0.0"
    port: int = 8000
    request_timeout_seconds: float = 10.0
    # These are base URLs only (scheme + host + port), without a path.
    device_service_url: str = "http://127.0.0.1:8001"
    ingestion_service_url: str = "http://127.0.0.1:8002"
    analysis_service_url: str = "http://127.0.0.1:8003"
    alert_service_url: str = "http://127.0.0.1:8004"
    monitoring_service_url: str = "http://127.0.0.1:8005"

    @classmethod
    def from_env(cls):
        return cls(
            service_name=os.getenv("SERVICE_NAME", "api-gateway"),
            host=os.getenv("GATEWAY_HOST", "0.0.0.0"),
            port=int(os.getenv("GATEWAY_PORT", "8000")),
            request_timeout_seconds=float(os.getenv("REQUEST_TIMEOUT_SECONDS", "10")),
            device_service_url=os.getenv("DEVICE_SERVICE_URL", "http://127.0.0.1:8001"),
            ingestion_service_url=os.getenv("INGESTION_SERVICE_URL", "http://127.0.0.1:8002"),
            analysis_service_url=os.getenv("ANALYSIS_SERVICE_URL", "http://127.0.0.1:8003"),
            alert_service_url=os.getenv("ALERT_SERVICE_URL", "http://127.0.0.1:8004"),
            monitoring_service_url=os.getenv("MONITORING_SERVICE_URL", "http://127.0.0.1:8005"),
        )

@lru_cache
def get_settings() -> Settings:
    return Settings.from_env()
