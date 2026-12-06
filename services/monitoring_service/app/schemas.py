from pydantic import BaseModel
from typing import Optional, Any

class HealthResponse(BaseModel):
    status: str
    service: str

class DeviceMonitoring(BaseModel):
    device_id: str
    reported_status: Optional[str] = None
    availability: str
    last_seen_at: str
    last_event_type: str

class MonitoringSummary(BaseModel):
    total_devices: int
    online: int
    offline: int
    unknown: int
