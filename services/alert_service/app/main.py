from contextlib import asynccontextmanager
from datetime import datetime, timezone
from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from .config import MQTT_ENABLED, SERVICE_NAME
from .database import Base, engine, get_db
from .migrations import migrate_alert_schema
from .models import Alert
from .schemas import AlertAction, AlertRead
from .mqtt_client import AlertMqttWorker

worker = AlertMqttWorker()

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    migrate_alert_schema(engine)
    if MQTT_ENABLED:
        try:
            worker.start()
        except Exception:
            # REST remains available if the MQTT broker is temporarily offline.
            import logging
            logging.getLogger(__name__).exception("Démarrage MQTT impossible; API REST maintenue")
    yield
    if MQTT_ENABLED:
        worker.stop()

app = FastAPI(title="Agri IoT Alert Service", version="1.0.0", lifespan=lifespan)

@app.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        mqtt_status = (
            "disabled"
            if not MQTT_ENABLED
            else ("connected" if worker.connected or worker.client.is_connected() else "disconnected")
        )
        result = {
            "status": "ok" if mqtt_status in ("disabled", "connected") else "degraded",
            "service": SERVICE_NAME,
            "database": "connected",
            "mqtt": mqtt_status,
        }
        if result["status"] == "degraded":
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=result)
        return result
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"status": "degraded", "service": SERVICE_NAME, "database": "disconnected"},
        ) from exc

@app.get("/api/v1/alerts", response_model=list[AlertRead])
def list_alerts(
    status: str | None = Query(default=None),
    device_id: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    stmt = select(Alert).order_by(Alert.created_at.desc()).limit(limit)
    if status:
        stmt = stmt.where(Alert.status == status.upper())
    if device_id:
        stmt = stmt.where(Alert.device_id == device_id)
    return db.scalars(stmt).all()

@app.get("/api/v1/alerts/{alert_id}", response_model=AlertRead)
def get_alert(alert_id: str, db: Session = Depends(get_db)):
    alert = db.scalar(select(Alert).where(Alert.alert_id == alert_id))
    if not alert:
        raise HTTPException(status_code=404, detail="Alerte introuvable")
    return alert

@app.post("/api/v1/alerts/{alert_id}/acknowledge", response_model=AlertAction)
def acknowledge_alert(alert_id: str, db: Session = Depends(get_db)):
    alert = db.scalar(select(Alert).where(Alert.alert_id == alert_id))
    if not alert:
        raise HTTPException(status_code=404, detail="Alerte introuvable")
    if alert.status == "RESOLVED":
        raise HTTPException(status_code=409, detail="Une alerte résolue ne peut pas être acquittée")
    alert.status = "ACKNOWLEDGED"
    alert.acknowledged_at = datetime.now(timezone.utc)
    db.commit()
    return {"status": alert.status, "alert_id": alert.alert_id}

@app.post("/api/v1/alerts/{alert_id}/resolve", response_model=AlertAction)
def resolve_alert(alert_id: str, db: Session = Depends(get_db)):
    alert = db.scalar(select(Alert).where(Alert.alert_id == alert_id))
    if not alert:
        raise HTTPException(status_code=404, detail="Alerte introuvable")
    alert.status = "RESOLVED"
    alert.resolved_at = datetime.now(timezone.utc)
    db.commit()
    return {"status": alert.status, "alert_id": alert.alert_id}
