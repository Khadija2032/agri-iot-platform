from datetime import datetime
from pydantic import BaseModel, ConfigDict

class AlertRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    alert_id: str
    source_measurement_id: str
    analysis_id: str | None
    device_id: str
    alert_type: str
    severity: str
    message: str
    status: str
    created_at: datetime
    acknowledged_at: datetime | None
    resolved_at: datetime | None

class AlertAction(BaseModel):
    status: str
    alert_id: str
