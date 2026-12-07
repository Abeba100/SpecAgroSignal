import hmac
import json
import math
import os
import re
import signal
import threading
import uuid
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import paho.mqtt.client as mqtt


HTTP_PORT = int(os.getenv("GATEWAY_PORT", "8080"))
MQTT_HOST = os.getenv("MQTT_HOST", "mqtt")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TOPIC_ROOT = os.getenv("MQTT_TOPIC_ROOT", "specagro/farm-01/telemetry").rstrip("/")
GATEWAY_API_KEY = os.environ["GATEWAY_API_KEY"]
GATEWAY_ID = os.getenv("GATEWAY_ID", "farm-01-gateway")
MAX_BODY_BYTES = 16 * 1024

SLUG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
CODE_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,39}$")


class MqttPublisher:
    def __init__(self) -> None:
        self.connected = threading.Event()
        self.client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=GATEWAY_ID,
        )
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect

    def _on_connect(self, client, userdata, flags, reason_code, properties) -> None:
        if reason_code == 0:
            self.connected.set()
            print(f"Local gateway connected to MQTT at {MQTT_HOST}:{MQTT_PORT}")
        else:
            self.connected.clear()
            print(f"Local gateway MQTT connection failed: {reason_code}")

    def _on_disconnect(self, client, userdata, disconnect_flags, reason_code, properties) -> None:
        self.connected.clear()
        print(f"Local gateway disconnected from MQTT: {reason_code}")

    def start(self) -> None:
        self.client.connect_async(MQTT_HOST, MQTT_PORT, keepalive=30)
        self.client.loop_start()

    def stop(self) -> None:
        self.client.disconnect()
        self.client.loop_stop()

    def publish(self, topic: str, payload: dict) -> int:
        if not self.connected.wait(timeout=5):
            raise RuntimeError("MQTT broker is unavailable")
        message = self.client.publish(
            topic,
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
            qos=1,
        )
        message.wait_for_publish(timeout=5)
        if not message.is_published():
            raise RuntimeError("MQTT publish confirmation timed out")
        return message.mid


publisher = MqttPublisher()


def validate_reading(raw: object) -> tuple[str, dict]:
    if not isinstance(raw, dict):
        raise ValueError("JSON body must be an object")

    zone = raw.get("zone")
    code = raw.get("code")
    value = raw.get("value")
    device_name = raw.get("device_name")
    unit = raw.get("unit", "")
    signal_strength = raw.get("signal")

    if not isinstance(zone, str) or not SLUG_PATTERN.fullmatch(zone):
        raise ValueError("zone must be a lowercase slug")
    if not isinstance(code, str) or not CODE_PATTERN.fullmatch(code):
        raise ValueError("code must be a metric identifier")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise ValueError("value must be a finite number")
    if not isinstance(device_name, str) or not 1 <= len(device_name) <= 120:
        raise ValueError("device_name is required")
    if not isinstance(unit, str) or len(unit) > 20:
        raise ValueError("unit is too long")
    if signal_strength is not None and (
        isinstance(signal_strength, bool)
        or not isinstance(signal_strength, int)
        or not 0 <= signal_strength <= 100
    ):
        raise ValueError("signal must be an integer from 0 to 100")

    reading = {
        "code": code,
        "value": float(value),
        "unit": unit,
        "device_name": device_name,
        "signal": signal_strength,
    }
    return zone, reading


class GatewayHandler(BaseHTTPRequestHandler):
    server_version = "SpecAgroGateway/1.0"

    def log_message(self, format_string: str, *args) -> None:
        print(f"gateway http: {format_string % args}")

    def send_json(self, status: int, body: dict) -> None:
        encoded = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def do_GET(self) -> None:
        if self.path != "/health":
            self.send_json(HTTPStatus.NOT_FOUND, {"detail": "Not found"})
            return
        connected = publisher.connected.is_set()
        self.send_json(
            HTTPStatus.OK if connected else HTTPStatus.SERVICE_UNAVAILABLE,
            {
                "status": "ok" if connected else "degraded",
                "gateway_id": GATEWAY_ID,
                "mqtt": "connected" if connected else "disconnected",
            },
        )

    def do_POST(self) -> None:
        if self.path != "/api/v1/readings":
            self.send_json(HTTPStatus.NOT_FOUND, {"detail": "Not found"})
            return
        provided_key = self.headers.get("X-Gateway-Key", "")
        if not GATEWAY_API_KEY or not hmac.compare_digest(provided_key, GATEWAY_API_KEY):
            self.send_json(HTTPStatus.UNAUTHORIZED, {"detail": "Invalid gateway key"})
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            content_length = 0
        if content_length <= 0 or content_length > MAX_BODY_BYTES:
            self.send_json(HTTPStatus.BAD_REQUEST, {"detail": "Invalid request size"})
            return

        try:
            raw = json.loads(self.rfile.read(content_length).decode("utf-8"))
            zone, reading = validate_reading(raw)
            topic = f"{MQTT_TOPIC_ROOT}/{zone}/{reading['code']}"
            message_id = publisher.publish(topic, reading)
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            self.send_json(HTTPStatus.UNPROCESSABLE_ENTITY, {"detail": str(exc)})
            return
        except RuntimeError as exc:
            self.send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"detail": str(exc)})
            return

        self.send_json(
            HTTPStatus.ACCEPTED,
            {
                "accepted": True,
                "gateway_id": GATEWAY_ID,
                "reading_id": uuid.uuid4().hex,
                "mqtt_message_id": message_id,
                "topic": topic,
                "received_at": datetime.now(timezone.utc).isoformat(),
            },
        )


def main() -> None:
    publisher.start()
    server = ThreadingHTTPServer(("0.0.0.0", HTTP_PORT), GatewayHandler)

    def request_shutdown(signum, frame) -> None:
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, request_shutdown)
    signal.signal(signal.SIGINT, request_shutdown)
    print(f"SpecAgro local gateway listening on :{HTTP_PORT}")
    try:
        server.serve_forever()
    finally:
        server.server_close()
        publisher.stop()


if __name__ == "__main__":
    main()
