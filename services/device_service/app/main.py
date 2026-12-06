from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .models import Device
from .schemas import DeviceCreate, DeviceRead, DeviceUpdate


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Creates only the tables owned by Device Service in devices.db.
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Agri IoT - Device Service",
    description="Independent service responsible for ESP32 device registration.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/health", tags=["Health"])
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "service": "device-service", "database": "connected"}
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Device database is unavailable.",
        ) from exc


@app.post(
    "/api/v1/devices",
    response_model=DeviceRead,
    status_code=status.HTTP_201_CREATED,
    tags=["Devices"],
)
def create_device(payload: DeviceCreate, db: Session = Depends(get_db)):
    device = Device(
        device_id=payload.device_id,
        name=payload.name,
        zone=payload.zone,
        is_active=True,
    )
    db.add(device)
    try:
        db.commit()
        db.refresh(device)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Device '{payload.device_id}' already exists.",
        ) from exc
    return device


@app.get("/api/v1/devices", response_model=list[DeviceRead], tags=["Devices"])
def list_devices(
    include_inactive: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    statement = select(Device).order_by(Device.created_at.desc())
    if not include_inactive:
        statement = statement.where(Device.is_active.is_(True))
    return list(db.scalars(statement).all())


@app.get(
    "/api/v1/devices/{device_id}",
    response_model=DeviceRead,
    tags=["Devices"],
)
def get_device(device_id: str, db: Session = Depends(get_db)):
    device = db.get(Device, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found.")
    return device


@app.patch(
    "/api/v1/devices/{device_id}",
    response_model=DeviceRead,
    tags=["Devices"],
)
def update_device(
    device_id: str,
    payload: DeviceUpdate,
    db: Session = Depends(get_db),
):
    device = db.get(Device, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found.")

    for field_name, value in payload.model_dump(exclude_unset=True).items():
        setattr(device, field_name, value)

    db.commit()
    db.refresh(device)
    return device


@app.delete(
    "/api/v1/devices/{device_id}",
    response_model=DeviceRead,
    tags=["Devices"],
)
def deactivate_device(device_id: str, db: Session = Depends(get_db)):
    device = db.get(Device, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found.")

    # Soft delete: preserve the registry record and its identity.
    device.is_active = False
    db.commit()
    db.refresh(device)
    return device
