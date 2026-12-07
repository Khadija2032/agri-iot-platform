import json
import logging
import threading
import time
from datetime import datetime, timezone
import paho.mqtt.client as mqtt
from sqlalchemy import select
from .config import MQTT_HOST, MQTT_PORT, MQTT_USERNAME, MQTT_PASSWORD, ANOMALY_TOPIC
from .database import SessionLocal
from .models import Base, OutboxEvent
from .processing import process_anomaly_event

logger = logging.getLogger(__name__)

class AlertMqttWorker:
    def __init__(self):
        self.connected = False
        self.client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id="agri-alert-service",
            protocol=mqtt.MQTTv311,
            clean_session=False,
            manual_ack=True,
        )
        if MQTT_USERNAME:
            self.client.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        self.client.reconnect_delay_set(min_delay=1, max_delay=30)
        self._publisher_stop = threading.Event()
        self._publisher_thread = None

    @staticmethod
    def _acknowledge(client, message):
        if getattr(message, "qos", 0) > 0:
            client.ack(message.mid, message.qos)

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        self.connected = (reason_code == 0)
        if self.connected:
            client.subscribe(ANOMALY_TOPIC, qos=1)
            logger.info("Abonné à %s", ANOMALY_TOPIC)
        else:
            logger.error("Connexion MQTT refusée: %s", reason_code)

    def _on_disconnect(self, client, userdata, disconnect_flags, reason_code, properties):
        self.connected = False
        logger.warning("Déconnexion MQTT: %s", reason_code)

    def _on_message(self, client, userdata, message):
        db = SessionLocal()
        try:
            event = json.loads(message.payload.decode("utf-8"))
            process_anomaly_event(db, event)
            # Acquitter uniquement après persistance réussie (alerte + outbox).
            self._acknowledge(client, message)
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError, TypeError) as exc:
            db.rollback()
            logger.warning("Événement MQTT invalide ignoré sur %s: %s", message.topic, exc)
            # Éviter une boucle infinie sur un message malformé.
            self._acknowledge(client, message)
        except Exception:
            db.rollback()
            logger.exception("Échec persistance MQTT; message conservé non acquitté")
        finally:
            db.close()

    def start(self):
        Base.metadata.create_all(bind=SessionLocal.kw["bind"])
        self.client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
        self.client.loop_start()
        self._publisher_stop.clear()
        self._publisher_thread = threading.Thread(target=self._publish_loop, daemon=True)
        self._publisher_thread.start()

    def _publish_loop(self):
        while not self._publisher_stop.is_set():
            db = SessionLocal()
            try:
                pending = db.scalars(
                    select(OutboxEvent).where(OutboxEvent.published_at.is_(None)).order_by(OutboxEvent.id).limit(50)
                ).all()
                for item in pending:
                    info = self.client.publish(item.topic, item.payload, qos=1)
                    info.wait_for_publish(timeout=5)
                    if info.rc == mqtt.MQTT_ERR_SUCCESS and info.is_published():
                        item.published_at = datetime.now(timezone.utc)
                        item.attempts += 1
                    else:
                        item.attempts += 1
                        item.last_error = f"MQTT publish rc={info.rc}"
                db.commit()
            except Exception as exc:
                db.rollback()
                logger.warning("Outbox publication: %s", exc)
            finally:
                db.close()
            self._publisher_stop.wait(2)

    def stop(self):
        self._publisher_stop.set()
        if self._publisher_thread:
            self._publisher_thread.join(timeout=3)
        try:
            self.client.loop_stop()
            self.client.disconnect()
        except Exception:
            logger.exception("Erreur arrêt MQTT")
