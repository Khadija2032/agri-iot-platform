import json
import logging
import threading
import paho.mqtt.client as mqtt
from .config import settings
from .processing import process_event

logger = logging.getLogger(__name__)

class MonitoringMqttConsumer:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.client = None
        self.thread = None

    def start(self):
        if not settings.mqtt_enabled:
            logger.info("MQTT désactivé par configuration")
            return
        self.client = mqtt.Client(client_id=settings.mqtt_client_id)
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.on_disconnect = self._on_disconnect
        self.thread = threading.Thread(target=self._run, daemon=True, name="monitoring-mqtt")
        self.thread.start()

    def _run(self):
        try:
            self.client.connect(settings.mqtt_host, settings.mqtt_port, keepalive=60)
            self.client.loop_forever()
        except Exception:
            logger.exception("Connexion MQTT impossible; le service REST reste disponible")

    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            client.subscribe([(settings.status_topic, 1), (settings.measurement_topic, 1)])
            logger.info("Abonné aux topics monitoring")
        else:
            logger.error("Connexion MQTT refusée, code=%s", rc)

    def _on_disconnect(self, client, userdata, rc):
        if rc:
            logger.warning("Déconnexion MQTT inattendue, code=%s", rc)

    def _on_message(self, client, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("Le payload MQTT doit être un objet JSON")
            result = process_event(self.db_path, payload, msg.topic)
            logger.info("Événement monitoring traité: %s", result)
        except Exception:
            logger.exception("Événement MQTT invalide sur %s", msg.topic)

    def stop(self):
        if self.client:
            try:
                self.client.disconnect()
                self.client.loop_stop()
            except Exception:
                logger.exception("Erreur lors de l'arrêt MQTT")
