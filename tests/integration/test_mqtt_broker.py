import socket
import threading
from uuid import uuid4

import paho.mqtt.client as mqtt
import pytest


def test_mqtt_publish_is_received_on_isolated_topic():
    try:
        with socket.create_connection(("127.0.0.1", 1883), timeout=1):
            pass
    except OSError:
        pytest.skip("Local MQTT broker is not available.")

    topic = f"agri/audit/test/{uuid4()}"
    payload = b'{"test":"round-trip"}'
    subscriber_connected = threading.Event()
    subscription_complete = threading.Event()
    message_received = threading.Event()
    received_payloads = []
    publisher_connected = threading.Event()

    subscriber = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"agri-audit-sub-{uuid4()}",
    )
    publisher = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"agri-audit-pub-{uuid4()}",
    )

    def on_subscriber_connect(client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            subscriber_connected.set()
            client.subscribe(topic, qos=1)

    def on_subscribe(client, userdata, message_id, reason_codes, properties):
        subscription_complete.set()

    def on_message(client, userdata, message):
        received_payloads.append(message.payload)
        message_received.set()

    def on_publisher_connect(client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            publisher_connected.set()

    subscriber.on_connect = on_subscriber_connect
    subscriber.on_subscribe = on_subscribe
    subscriber.on_message = on_message
    publisher.on_connect = on_publisher_connect

    subscriber.connect("127.0.0.1", 1883, keepalive=30)
    subscriber.loop_start()
    publisher.loop_start()
    try:
        assert subscriber_connected.wait(5)
        assert subscription_complete.wait(5)
        publisher.connect("127.0.0.1", 1883, keepalive=30)
        assert publisher_connected.wait(5)
        result = publisher.publish(topic, payload, qos=1)
        result.wait_for_publish(timeout=5)
        assert result.is_published()
        assert message_received.wait(5)
        assert received_payloads == [payload]
    finally:
        publisher.disconnect()
        subscriber.disconnect()
        publisher.loop_stop()
        subscriber.loop_stop()
