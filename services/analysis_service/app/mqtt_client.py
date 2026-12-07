import json
import logging
import threading
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt
from sqlalchemy import select

from .config import (
    MQTT_BROKER_HOST,
    MQTT_BROKER_PORT,
    MQTT_KEEPALIVE,
    MEASUREMENT_CREATED_TOPIC,
)
from .database import SessionLocal
from .models import OutboxEvent
from .processing import process_measurement_event, InvalidEvent

logger = logging.getLogger("analysis.mqtt")


class AnalysisMqttWorker:
    def __init__(self):
        self.connected = False
        self._stop_event = threading.Event()
        self._publisher_thread = None
        self.client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id="agri-analysis-service",
            protocol=mqtt.MQTTv311,
            manual_ack=True,
            clean_session=False
        )
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message

    def start(self):
        self._stop_event.clear()
        self.client.connect_async(
            MQTT_BROKER_HOST,
            MQTT_BROKER_PORT,
            MQTT_KEEPALIVE,
        )
        self.client.loop_start()
        self._publisher_thread = threading.Thread(
            target=self._publish_outbox_loop,
            name="analysis-outbox-publisher",
            daemon=True,
        )
        self._publisher_thread.start()
        logger.info(
            "MQTT worker started: broker=%s:%s topic=%s",
            MQTT_BROKER_HOST,
            MQTT_BROKER_PORT,
            MEASUREMENT_CREATED_TOPIC,
        )

    def stop(self):
        self._stop_event.set()
        if self._publisher_thread:
            self._publisher_thread.join(timeout=3)
        self.client.loop_stop()
        try:
            self.client.disconnect()
        except Exception:
            logger.exception("Error while disconnecting MQTT client")

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        self.connected = (reason_code == 0)
        if self.connected:
            logger.info("Connected to MQTT broker")
            client.subscribe(MEASUREMENT_CREATED_TOPIC, qos=1)
        else:
            logger.error("MQTT connection refused: %s", reason_code)

    def _on_disconnect(self, client, userdata, disconnect_flags, reason_code, properties):
        self.connected = False
        logger.warning("Disconnected from MQTT broker: %s", reason_code)

    def _on_message(self, client, userdata, message):
        try:
            event = json.loads(message.payload.decode("utf-8"))
            with SessionLocal() as db:
                outcome = process_measurement_event(db, event)
            logger.info("Measurement event handled: %s", outcome)
            client.ack(message.mid, message.qos)
        except (UnicodeDecodeError, json.JSONDecodeError, InvalidEvent) as exc:
            logger.error("Invalid MQTT event discarded: %s", exc)
            # Message invalide : ACK pour éviter une boucle infinie de redélivrance.
            client.ack(message.mid, message.qos)
        except Exception:
            # Erreur de persistance : pas d'ACK, MQTT pourra redélivrer le message.
            logger.exception("Could not persist measurement event; message not acknowledged")

    def _publish_outbox_loop(self):
        while not self._stop_event.is_set():
            if self.connected:
                try:
                    self.publish_pending_events()
                except Exception:
                    logger.exception("Outbox publishing cycle failed")
            self._stop_event.wait(1.0)

    def publish_pending_events(self, limit=50):
        with SessionLocal() as db:
            pending = db.scalars(
                select(OutboxEvent)
                .where(OutboxEvent.published_at.is_(None))
                .order_by(OutboxEvent.created_at)
                .limit(limit)
            ).all()

            for row in pending:
                try:
                    info = self.client.publish(row.topic, row.event_json, qos=1)
                    info.wait_for_publish(timeout=5)
                    if not info.is_published():
                        raise TimeoutError("MQTT publish not confirmed before timeout")
                    row.published_at = datetime.now(timezone.utc)
                    row.attempts += 1
                    row.last_error = None
                    db.commit()
                    logger.info("Published outbox event %s to %s", row.event_id, row.topic)
                except Exception as exc:
                    db.rollback()
                    current = db.get(OutboxEvent, row.id)
                    if current:
                        current.attempts += 1
                        current.last_error = str(exc)
                        db.commit()
                    logger.exception("Failed to publish outbox event %s", row.event_id)
