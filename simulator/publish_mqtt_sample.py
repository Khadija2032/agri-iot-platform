import argparse
import json
from datetime import datetime, timezone

import paho.mqtt.client as mqtt


def main():
    parser = argparse.ArgumentParser(description="Publish one sample measurement to the Agri IoT MQTT broker")
    parser.add_argument("--device-id", required=True)
    parser.add_argument("--temperature", type=float, default=25.0)
    parser.add_argument("--air-humidity", type=float, default=60.0)
    parser.add_argument("--soil-moisture", type=float, default=45.0)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=1883)
    args = parser.parse_args()

    payload = {
        "device_id": args.device_id,
        "temperature": args.temperature,
        "air_humidity": args.air_humidity,
        "soil_moisture": args.soil_moisture,
        "measured_at": datetime.now(timezone.utc).isoformat(),
    }
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="agri-test-publisher")
    client.connect(args.host, args.port, 60)
    client.loop_start()
    try:
        info = client.publish(
            f"agri/v1/devices/{args.device_id}/measurements",
            json.dumps(payload),
            qos=1,
        )
        info.wait_for_publish(timeout=10)
        if not info.is_published():
            raise RuntimeError("MQTT publish was not acknowledged by the broker")
        print("Measurement published:")
        print(json.dumps(payload, indent=2))
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
