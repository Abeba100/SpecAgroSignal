"""Receive-only Digi-Star gateway: serial -> parser -> signed MQTT TLS.

Configuration belongs on the farm gateway; never accept serial write commands.
"""
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import signal
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import paho.mqtt.client as mqtt
from emulator import Emulator
from outbox import Outbox
from parser import Parser
from transport import SerialTransport


def env(name, default=""):
    return os.getenv(name, default)


def main():
    mode = env("DIGISTAR_MODE", "serial")
    if mode not in ("serial", "emulator"):
        raise ValueError("DIGISTAR_MODE must be serial or emulator")
    tenant = int(env("TENANT_ID", "3610"))
    farm = int(env("FARM_ID", "3610"))
    device = env("DEVICE_ID", "demo-tulip-01")
    key = env("DIGISTAR_DEVICE_KEY")
    if len(key) < 24:
        raise ValueError("Set a unique DIGISTAR_DEVICE_KEY (at least 24 characters)")
    root = f"specagro/digistar/v1/{tenant}/{farm}/{device}"
    boot = str(uuid.uuid4())
    stopped = threading.Event()
    state = {"mode": mode, "serial_status": "starting", "mqtt_status": "offline", "backend_status": "unknown",
             "port": env("SERIAL_PORT", "COM3"), "baud_rate": int(env("SERIAL_BAUD", "9600")),
             "parity": env("SERIAL_PARITY", "N"), "stop_bits": float(env("SERIAL_STOP_BITS", "1")),
             "parser": env("PARSER_PROFILE", "ascii-weight" if mode == "emulator" else "raw"),
             "parsed_weight": None, "raw_stream": [], "last_rx": 0, "last_ack": 0, "error": ""}
    path = Path(env("OFFLINE_BUFFER", "data/outbox.sqlite"))
    path.parent.mkdir(parents=True, exist_ok=True)
    queue = Outbox(path)
    parser = Parser(state["parser"])
    transport = SerialTransport(state["port"], state["baud_rate"], state["parity"], state["stop_bits"], int(env("SERIAL_DATA_BITS", "8")))
    emulator = Emulator(float(env("DEMO_CYCLE_SECONDS", "180")))
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"digistar-{device}")
    client.max_inflight_messages_set(20)
    client.max_queued_messages_set(100)
    client.reconnect_delay_set(1, 30)
    if env("MQTT_USERNAME"):
        client.username_pw_set(env("MQTT_USERNAME"), env("MQTT_PASSWORD"))
    tls = env("MQTT_TLS", "true").lower() == "true"
    if tls:
        client.tls_set(ca_certs=env("MQTT_CA") or None,
                       certfile=env("MQTT_CERT") or None, keyfile=env("MQTT_KEY") or None)
    elif env("APP_ENV", "development") == "production":
        raise ValueError("Production requires MQTT TLS")

    def envelope(kind, payload):
        body = {"event_id": str(uuid.uuid4()), "boot_id": boot, "sent_at": time.time(),
                "tenant_id": tenant, "farm_id": farm, "device_id": device, "kind": kind, **payload}
        encoded = base64.b64encode(json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()).decode()
        return json.dumps({"body": encoded, "signature": hmac.new(key.encode(), encoded.encode(), hashlib.sha256).hexdigest()})

    client.will_set(root + "/status", envelope("status", {"online": False, "will": True}), qos=1, retain=False)

    def on_connect(c, userdata, flags, reason, props):
        state["mqtt_status"] = "online" if reason == 0 else "offline"
        if reason == 0:
            c.subscribe(root + "/ack", qos=1)

    def on_disconnect(c, userdata, flags, reason, props):
        state["mqtt_status"] = "offline"

    def on_message(c, userdata, message):
        if message.topic == root + "/ack":
            state["last_ack"] = time.time()

    client.on_connect, client.on_disconnect, client.on_message = on_connect, on_disconnect, on_message
    client.connect_async(env("MQTT_HOST", "localhost"), int(env("MQTT_PORT", "8883" if tls else "1883")), 15)
    client.loop_start()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/health":
                self.send_error(404)
                return
            # Local health port exposes no secrets; diagnostics are served through the authenticated backend.
            payload = json.dumps({k: v for k, v in state.items() if k != "raw_stream"}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer((env("HEALTH_HOST", "127.0.0.1"), int(env("HEALTH_PORT", "8091"))), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, lambda *_: stopped.set())
    start, last_send, last_status, last_phase = time.monotonic(), 0, 0, None
    pending = None
    latest = None
    try:
        while not stopped.wait(.08):
            now = time.time()
            sample = None
            chunk = b""
            if mode == "emulator":
                if now - last_send >= 1:
                    sample = emulator.sample(time.monotonic() - start)
                    chunk = f'WT,{sample["weight_kg"]:+09.1f},kg\r\n'.encode()
                state["serial_status"] = "emulated"
            else:
                chunk = transport.read()
                state["serial_status"] = "open" if transport.connection else "disconnected"
                state["error"] = transport.error
            if chunk:
                state["last_rx"] = now
                state["raw_stream"].append({"at": now, "hex": chunk.hex(), "text": chunk.decode("ascii", errors="replace")})
                state["raw_stream"] = state["raw_stream"][-12:]
                latest = None
                for _, weight in parser.feed(chunk):
                    if weight:
                        latest = weight.kg
                state["parsed_weight"] = latest
            if chunk and now - last_send >= 1:
                payload = {"weight_kg": latest, "diagnostics": dict(state), "rejected_frames": parser.rejected}
                if sample:
                    payload["demo"] = sample
                queue.add(root + "/telemetry", envelope("telemetry", payload))
                if sample and sample["phase"] != last_phase:
                    queue.add(root + "/feeding", envelope("feeding", {"phase": sample["phase"], "session_id": sample["session_id"]}))
                    if sample["phase"] == "complete":
                        queue.add(root + "/alarm", envelope("alarm", {"code": "feeding_complete", "session_id": sample["session_id"]}))
                    last_phase = sample["phase"]
                last_send = now
            state["buffered_messages"] = queue.count()
            state["backend_status"] = "online" if now - state["last_ack"] < 20 else "offline"
            if now - last_status > 5 and client.is_connected():
                # Heartbeats never wait behind old telemetry in the offline queue.
                client.publish(root + "/status", envelope("status", {"online": True, "diagnostics": dict(state)}), qos=1)
                last_status = now
            if pending:
                row_id, info = pending
                if info.is_published():
                    queue.ack(row_id)
                    pending = None
            elif client.is_connected():
                row = queue.first()
                if row:
                    info = client.publish(row[1], row[2], qos=1)
                    if info.rc == mqtt.MQTT_ERR_SUCCESS:
                        pending = (row[0], info)
    finally:
        transport.close()
        if client.is_connected():
            info = client.publish(root + "/status", envelope("status", {"online": False}), qos=1)
            info.wait_for_publish(timeout=2)
        client.disconnect()
        client.loop_stop()
        server.shutdown()


if __name__ == "__main__":
    main()
