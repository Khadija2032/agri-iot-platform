
import argparse
import json
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import paho.mqtt.client as mqtt

if __package__:
    from .mqtt_events import make_status_event, measurement_topic, status_topic
    from .scenarios import generate_measurement
else:
    from mqtt_events import make_status_event, measurement_topic, status_topic


def send_request(url: str, method: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None

    request = Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"} if data is not None else {},
        method=method,
    )

    with urlopen(request, timeout=5) as response:
        result = response.read().decode("utf-8")
        return json.loads(result) if result else {}


def register_device(api_url: str, device: dict) -> bool:
    """Register or reactivate a device through the Gateway proxy."""
    collection_url = f"{api_url}/api/v1/devices/api/v1/devices"
    device_url = f"{collection_url}/{device['device_id']}"

    try:
        result = send_request(collection_url, "POST", device)
        print(f"Équipement enregistré : {result}")
        return True

    except HTTPError as error:
        if error.code == 409:
            try:
                existing = send_request(device_url, "GET")
                updates = {}
                if not existing.get("is_active"):
                    updates["is_active"] = True
                if existing.get("name") != device["name"]:
                    updates["name"] = device["name"]
                if existing.get("zone") != device["zone"]:
                    updates["zone"] = device["zone"]
                if updates:
                    existing = send_request(device_url, "PATCH", updates)
                print(f"Équipement déjà présent : {existing}")
                return True
            except (HTTPError, URLError, TimeoutError, OSError, KeyError) as retry_error:
                print(f"Erreur pendant la vérification de l'équipement : {retry_error}")
                return False

        print(f"Erreur HTTP pendant l'enregistrement : {error.code}")
        print(error.read().decode("utf-8", errors="replace"))
        return False

    except (URLError, TimeoutError, OSError) as error:
        print(f"Backend inaccessible pendant l'enregistrement : {error}")
        return False


def publish(client: mqtt.Client, topic: str, payload: dict) -> None:
    info = client.publish(topic, json.dumps(payload), qos=1)
    info.wait_for_publish(timeout=10)
    if not info.is_published():
        raise RuntimeError(f"MQTT publish was not acknowledged for topic {topic}.")


def main():
    parser = argparse.ArgumentParser(
        description="Simulateur indépendant d'un équipement IoT agricole"
    )

    parser.add_argument("--device-id", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--zone", required=True)

    parser.add_argument(
        "--scenario",
        choices=["normal", "heat", "drought", "mixed"],
        default="normal",
    )

    parser.add_argument("--interval", type=int, default=5)
    parser.add_argument(
        "--api",
        default="http://127.0.0.1:8000",
        help="API Gateway base URL",
    )
    parser.add_argument("--mqtt-host", default="127.0.0.1")
    parser.add_argument("--mqtt-port", type=int, default=1883)

    args = parser.parse_args()

    if args.interval < 1:
        parser.error("--interval doit être supérieur ou égal à 1")
    if any(character in args.device_id for character in "/+#"):
        parser.error("--device-id cannot contain MQTT topic separators or wildcards")

    api_url = args.api.rstrip("/")

    device = {
        "device_id": args.device_id,
        "name": args.name,
        "zone": args.zone,
    }

    print("=" * 55)
    print("DÉMARRAGE DU SIMULATEUR IoT")
    print(f"Équipement : {args.device_id}")
    print(f"Zone       : {args.zone}")
    print(f"Scénario   : {args.scenario}")
    print(f"Intervalle : {args.interval} secondes")
    print("=" * 55)

    # Tant que l'équipement n'est pas enregistré,
    # le simulateur réessaie toutes les 5 secondes.
    while True:
        if register_device(api_url, device):
            break

        time.sleep(5)

    connected = threading.Event()
    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"agri-simulator-{args.device_id}",
    )
    client.will_set(
        status_topic(args.device_id),
        json.dumps(make_status_event(args.device_id, "OFFLINE")),
        qos=1,
    )

    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            connected.set()

    client.on_connect = on_connect
    client.connect(args.mqtt_host, args.mqtt_port, keepalive=60)
    client.loop_start()

    sample_number = 0

    try:
        if not connected.wait(timeout=10):
            raise TimeoutError("MQTT connection was not established within 10 seconds.")
        publish(
            client,
            status_topic(args.device_id),
            make_status_event(args.device_id, "ONLINE"),
        )
        while True:
            sample_number += 1

            values = generate_measurement(
                args.scenario,
                sample_number,
            )

            measurement = {
                "device_id": args.device_id,
                **values,
            }
            publish(client, measurement_topic(args.device_id), measurement)
            print(f"Mesure MQTT envoyée : {measurement}")

            time.sleep(args.interval)

    except KeyboardInterrupt:
        print(f"\nArrêt du simulateur : {args.device_id}")
    finally:
        try:
            if client.is_connected():
                publish(
                    client,
                    status_topic(args.device_id),
                    make_status_event(args.device_id, "OFFLINE"),
                )
        finally:
            client.disconnect()
            client.loop_stop()


if __name__ == "__main__":
    main()
