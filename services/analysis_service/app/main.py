from contextlib import asynccontextmanager
import json

from fastapi import FastAPI, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .models import AnalysisResult
from .mqtt_client import AnalysisMqttWorker
from .schemas import AnalysisRead
from .config import SERVICE_NAME

mqtt_worker = AnalysisMqttWorker()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    mqtt_worker.start()
    yield
    mqtt_worker.stop()


app = FastAPI(
    title="Agri IoT — Analysis Service",
    description="Service indépendant d'analyse des mesures IoT agricoles.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/health", tags=["Health"])
def health():
    database_status = "connected"
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("SELECT 1")
    except Exception:
        database_status = "disconnected"

    status = "ok" if database_status == "connected" and mqtt_worker.connected else "degraded"
    return {
        "status": status,
        "service": SERVICE_NAME,
        "database": database_status,
        "mqtt": "connected" if mqtt_worker.connected else "disconnected",
    }


@app.get("/api/v1/analyses", response_model=list[AnalysisRead], tags=["Analyses"])
def list_analyses(
    device_id: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    statement = select(AnalysisResult).order_by(AnalysisResult.analyzed_at.desc()).limit(limit)
    if device_id:
        statement = statement.where(AnalysisResult.device_id == device_id)
    rows = db.scalars(statement).all()
    return [
        {
            "analysis_id": row.analysis_id,
            "measurement_id": row.measurement_id,
            "device_id": row.device_id,
            "temperature": row.temperature,
            "air_humidity": row.air_humidity,
            "soil_moisture": row.soil_moisture,
            "measured_at": row.measured_at,
            "analyzed_at": row.analyzed_at,
            "has_anomaly": row.has_anomaly,
            "severity": row.severity,
            "anomalies": json.loads(row.anomalies_json),
        }
        for row in rows
    ]


@app.get("/api/v1/analyses/{measurement_id}", response_model=AnalysisRead, tags=["Analyses"])
def get_analysis(measurement_id: str, db: Session = Depends(get_db)):
    row = db.scalar(
        select(AnalysisResult).where(AnalysisResult.measurement_id == measurement_id)
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Analyse introuvable.")
    return {
        "analysis_id": row.analysis_id,
        "measurement_id": row.measurement_id,
        "device_id": row.device_id,
        "temperature": row.temperature,
        "air_humidity": row.air_humidity,
        "soil_moisture": row.soil_moisture,
        "measured_at": row.measured_at,
        "analyzed_at": row.analyzed_at,
        "has_anomaly": row.has_anomaly,
        "severity": row.severity,
        "anomalies": json.loads(row.anomalies_json),
    }
