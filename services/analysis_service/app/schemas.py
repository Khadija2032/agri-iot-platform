from datetime import datetime
from pydantic import BaseModel, ConfigDict


class AnalysisRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    analysis_id: str
    measurement_id: str
    device_id: str
    temperature: float | None
    air_humidity: float | None
    soil_moisture: float | None
    measured_at: str | None
    analyzed_at: datetime
    has_anomaly: bool
    severity: str | None
    anomalies: list[dict]
