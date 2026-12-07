import base64
import hashlib
import hmac
import json
import os
import time
import uuid
from datetime import datetime, timezone

import paho.mqtt.client as mqtt
from sqlalchemy import select

from app.database import SessionLocal
from app.models import Device, DeviceIdentity, Organization, OrganizationFarm, TelemetryPacket
from app.security import derive_device_key


def main():
    boot_id = uuid.uuid4().hex[:16]
    with SessionLocal() as db:
        identity = db.scalar(select(DeviceIdentity).where(DeviceIdentity.hardware_id == "farm01-node01"))
        device = db.get(Device, identity.device_id)
        organization = db.scalar(
            select(Organization)
            .join(OrganizationFarm, OrganizationFarm.organization_id == Organization.id)
            .where(OrganizationFarm.farm_id == device.farm_id)
        )
        device_key = derive_device_key(identity.hardware_id, identity.key_version)
        topic = f"specagro/v1/{organization.slug}/{device.farm_id}/{identity.hardware_id}/telemetry"

    payload = {
        "protocol": "specagro.telemetry.v1",
        "device_id": identity.hardware_id,
        "boot_id": boot_id,
        "sequence": 1,
        "sent_at": datetime.now(timezone.utc).isoformat(),
        "firmware": "1.0.0-mqtt-test",
        "metrics": [
            {"code": "temp", "value": 22.1, "unit": "°C", "quality": "good", "sensor": "SHT85"},
            {"code": "humidity", "value": 62.8, "unit": "%", "quality": "good", "sensor": "SHT85"},
        ],
        "diagnostics": {"wifi_rssi": -58, "signal": 84, "uptime_s": 120},
    }
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    body = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    signature = hmac.new(device_key.encode("ascii"), body.encode("ascii"), hashlib.sha256).hexdigest()
    packet = json.dumps({"body": body, "signature": signature}, separators=(",", ":"))

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"v11-check-{boot_id}")
    client.connect(os.getenv("MQTT_HOST", "mqtt"), int(os.getenv("MQTT_PORT", "1883")), 20)
    client.loop_start()
    publish = client.publish(topic, packet, qos=1)
    publish.wait_for_publish(timeout=5)
    client.disconnect()
    client.loop_stop()

    deadline = time.time() + 8
    while time.time() < deadline:
        with SessionLocal() as db:
            stored = db.scalar(select(TelemetryPacket).where(TelemetryPacket.boot_id == boot_id))
            if stored:
                assert stored.firmware_version == "1.0.0-mqtt-test"
                print("signed ESP32 packet through Mosquitto and backend: ok")
                return
        time.sleep(0.25)
    raise AssertionError("MQTT packet was not stored by backend")


if __name__ == "__main__":
    main()
