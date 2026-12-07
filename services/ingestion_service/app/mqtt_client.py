import json
import logging
import os
import threading
from datetime import datetime, timezone

import paho.mqtt.client as mqtt
from jsonschema.exceptions import ValidationError as JSONSchemaValidationError
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy import select

from .database import SessionLocal
from .models import OutboxEvent
from .processing import save_measurement

logger = logging.getLogger("ingestion.mqtt")
RAW_TOPIC = os.getenv("INGESTION_MQTT_TOPIC", "agri/v1/devices/+/measurements")
BROKER_HOST = os.getenv("MQTT_BROKER_HOST", "127.0.0.1")
BROKER_PORT = int(os.getenv("MQTT_BROKER_PORT", "1883"))


class MqttIngestion:
    def __init__(self):
        self.client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=os.getenv("INGESTION_MQTT_CLIENT_ID", "agri-ingestion-service"),
            manual_ack=True,
            protocol=mqtt.MQTTv311, 
            clean_session=False
        )
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message
        self.client.reconnect_delay_set(min_delay=1, max_delay=30)
        self.publisher_thread = None
        self.stop_event = threading.Event()

    def start(self):
        self.client.connect_async(BROKER_HOST, BROKER_PORT, keepalive=60)
        self.client.loop_start()
        self.publisher_thread = threading.Thread(
            target=self.publish_outbox_forever,
            name="ingestion-outbox-publisher",
            daemon=True,
        )
        self.publisher_thread.start()
        logger.info("MQTT started: broker=%s:%s topic=%s", BROKER_HOST, BROKER_PORT, RAW_TOPIC)

    def stop(self):
        self.stop_event.set()
        try:
            self.client.disconnect()
        finally:
            self.client.loop_stop()
        if self.publisher_thread and self.publisher_thread.is_alive():
            self.publisher_thread.join(timeout=5)

    @staticmethod
    def acknowledge(client, message):
        # QoS 0 messages do not require a manual acknowledgement.
        if message.qos > 0:
            client.ack(message.mid, message.qos)

    def on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            logger.info("Connected to MQTT broker")
            client.subscribe(RAW_TOPIC, qos=1)
        else:
            logger.error("MQTT connection rejected: %s", reason_code)

    def on_message(self, client, userdata, message):
        try:
            payload = json.loads(message.payload.decode("utf-8"))
            with SessionLocal() as db:
                saved = save_measurement(payload, db)
            logger.info("Stored measurement %s from %s", saved.measurement_id, saved.device_id)
            # Ack only after measurement + outbox event are committed.
            self.acknowledge(client, message)
        except (
            UnicodeDecodeError,
            json.JSONDecodeError,
            JSONSchemaValidationError,
            PydanticValidationError,
            ValueError,
            TypeError,
        ) as exc:
            logger.warning("Rejected invalid MQTT message on %s: %s", message.topic, exc)
            # Invalid payloads are acknowledged to avoid an infinite poison-message loop.
            self.acknowledge(client, message)
        except Exception:
            # Persistence or infrastructure failure: do not ack; allow redelivery.
            logger.exception("Could not persist MQTT message; leaving it unacknowledged")

    def publish_outbox_forever(self):
        while not self.stop_event.is_set():
            try:
                if self.client.is_connected():
                    with SessionLocal() as db:
                        pending = db.scalars(
                            select(OutboxEvent)
                            .where(OutboxEvent.published_at.is_(None))
                            .order_by(OutboxEvent.created_at)
                            .limit(20)
                        ).all()
                        for item in pending:
                            info = self.client.publish(item.topic, item.event_json, qos=1)
                            info.wait_for_publish(timeout=5)
                            if info.is_published():
                                item.published_at = datetime.now(timezone.utc)
                                item.attempts += 1
                                item.last_error = None
                            else:
                                item.attempts += 1
                                item.last_error = "MQTT publish acknowledgement timeout"
                                db.commit()
                                break
                            db.commit()
            except Exception:
                logger.exception("Outbox publisher failed; it will retry")
            self.stop_event.wait(2)
