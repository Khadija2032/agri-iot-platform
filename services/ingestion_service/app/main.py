import logging
import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .models import Measurement
from .schemas import MeasurementRead

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    mqtt_worker = None
    mqtt_enabled = os.getenv("INGESTION_MQTT_ENABLED", "true").lower() == "true"
    if mqtt_enabled:
        from .mqtt_client import MqttIngestion
        mqtt_worker = MqttIngestion()
        mqtt_worker.start()
    app.state.mqtt_worker = mqtt_worker
    yield
    if mqtt_worker is not None:
        mqtt_worker.stop()


app = FastAPI(
    title="Agri IoT - Ingestion Service",
    description="Receives sensor measurements over MQTT, stores them and publishes measurement.created events.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/health", tags=["Health"])
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        worker = getattr(app.state, "mqtt_worker", None)
        mqtt_enabled = os.getenv("INGESTION_MQTT_ENABLED", "true").lower() == "true"
        mqtt_status = "disabled" if not mqtt_enabled else (
            "connected" if worker is not None and worker.client.is_connected() else "disconnected"
        )
        result = {
            "status": "ok" if mqtt_status in ("disabled", "connected") else "degraded",
            "service": "ingestion-service",
            "database": "connected",
            "mqtt": mqtt_status,
        }
        if result["status"] == "degraded":
            raise HTTPException(status_code=503, detail=result)
        return result
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Ingestion database is unavailable.",
        ) from exc


@app.get("/api/v1/measurements", response_model=list[MeasurementRead], tags=["Measurements"])
def list_measurements(
    device_id: str | None = None,
    limit: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
):
    statement = select(Measurement).order_by(Measurement.received_at.desc()).limit(limit)
    if device_id:
        statement = statement.where(Measurement.device_id == device_id)
    return list(db.scalars(statement).all())
