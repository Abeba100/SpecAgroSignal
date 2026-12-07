import base64
import hashlib
import hmac
import json
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import func, select

from app.database import Base, SessionLocal, engine
from app.main import process_signed_device_envelope
from app.models import DeviceIdentity, TelemetryPacket, TelemetryReading
from app.schemas import SignedDeviceEnvelope
from app.security import derive_device_key
from app.seed import seed_database, seed_platform


def envelope_for(payload: dict, device_key: str) -> SignedDeviceEnvelope:
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    body = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    signature = hmac.new(device_key.encode("ascii"), body.encode("ascii"), hashlib.sha256).hexdigest()
    return SignedDeviceEnvelope(body=body, signature=signature)


def main():
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_database(db)
        seed_platform(db)
        identity = db.scalar(select(DeviceIdentity).where(DeviceIdentity.hardware_id == "farm01-node01"))
        key = derive_device_key(identity.hardware_id, identity.key_version)
        boot_id = uuid.uuid4().hex[:16]
        payload = {
            "protocol": "specagro.telemetry.v1",
            "device_id": identity.hardware_id,
            "boot_id": boot_id,
            "sequence": 7,
            "sent_at": datetime.now(timezone.utc).isoformat(),
            "firmware": "1.0.0-test",
            "metrics": [
                {"code": "temp", "value": 21.75, "unit": "°C", "quality": "good", "sensor": "SHT85"},
                {"code": "humidity", "value": 61.4, "unit": "%", "quality": "good", "sensor": "SHT85"},
                {"code": "co2", "value": 799, "unit": "ppm", "quality": "good", "sensor": "SCD30"},
                {"code": "fan_current", "value": 1.18, "unit": "A", "quality": "good", "sensor": "INA219"},
            ],
            "diagnostics": {"wifi_rssi": -62, "signal": 76, "uptime_s": 45, "supply_v": 5.01},
        }
        envelope = envelope_for(payload, key)
        readings_before = db.scalar(select(func.count(TelemetryReading.id)).where(TelemetryReading.source == "device-test-v1"))
        result = process_signed_device_envelope(envelope, db, source="device-test-v1")
        assert result["accepted"] is True and result["duplicate"] is False
        assert set(result["accepted_metrics"]) == {"temp", "humidity", "co2", "fan_current"}
        assert result["farm_id"] == identity.device.farm_id
        assert db.scalar(select(func.count(TelemetryPacket.id)).where(TelemetryPacket.boot_id == boot_id)) == 1
        readings_after = db.scalar(select(func.count(TelemetryReading.id)).where(TelemetryReading.source == "device-test-v1"))
        assert readings_after - readings_before == 4

        duplicate = process_signed_device_envelope(envelope, db, source="device-test-v1")
        assert duplicate["duplicate"] is True
        assert db.scalar(select(func.count(TelemetryReading.id)).where(TelemetryReading.source == "device-test-v1")) == readings_after

        try:
            process_signed_device_envelope(SignedDeviceEnvelope(body=envelope.body, signature="0" * 64), db)
            raise AssertionError("invalid device signature must be rejected")
        except HTTPException as error:
            assert error.status_code == 401
        print("signed device protocol, replay protection and farm routing checks: ok")


if __name__ == "__main__":
    main()
