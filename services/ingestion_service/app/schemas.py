from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class MeasurementInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    device_id: str = Field(min_length=2, max_length=80)
    temperature: float | None = Field(default=None, ge=-30, le=80)
    air_humidity: float | None = Field(default=None, ge=0, le=100)
    soil_moisture: float | None = Field(default=None, ge=0, le=100)
    measured_at: datetime | None = None

    @model_validator(mode="after")
    def at_least_one_sensor_value(self):
        if all(value is None for value in (self.temperature, self.air_humidity, self.soil_moisture)):
            raise ValueError("At least one sensor value must be provided.")
        return self


class MeasurementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    measurement_id: str
    device_id: str
    temperature: float | None
    air_humidity: float | None
    soil_moisture: float | None
    measured_at: datetime
    received_at: datetime
