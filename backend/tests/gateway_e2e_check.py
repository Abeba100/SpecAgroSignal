import json
import os
import time
import urllib.request
from datetime import datetime, timezone

from sqlalchemy import func, select

from app.database import SessionLocal
from app.models import Farm, FarmEvent, TelemetryReading, Zone


GATEWAY_URL = os.getenv("GATEWAY_URL", "http://gateway:8080/api/v1/readings")
GATEWAY_API_KEY = os.environ["GATEWAY_API_KEY"]
BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000")


def json_request(url: str, payload: dict | None = None, headers: dict | None = None) -> dict:
    request_headers = {"Accept": "application/json", **(headers or {})}
    data = None
    method = "GET"
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request_headers["Content-Type"] = "application/json"
        method = "POST"
    request = urllib.request.Request(url, data=data, headers=request_headers, method=method)
    with urllib.request.urlopen(request, timeout=8) as response:
        return json.loads(response.read().decode("utf-8"))


def send_reading(device_name: str, code: str, value: float, unit: str) -> dict:
    return json_request(
        GATEWAY_URL,
        {
            "zone": "section-a",
            "code": code,
            "value": value,
            "unit": unit,
            "device_name": device_name,
            "signal": 95,
        },
        {"X-Gateway-Key": GATEWAY_API_KEY},
    )


def latest_event_id() -> int:
    with SessionLocal() as db:
        return db.scalar(select(func.coalesce(func.max(FarmEvent.id), 0)))


def wait_for_zone_tone(zone_id: int, expected: str, timeout: float = 8) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        with SessionLocal() as db:
            zone = db.get(Zone, zone_id)
            if zone and zone.tone == expected:
                return
        time.sleep(0.2)
    raise AssertionError(f"zone did not switch to {expected}")


def main() -> None:
    with SessionLocal() as db:
        farm = db.scalar(select(Farm).order_by(Farm.id).limit(1))
        zone = db.scalar(select(Zone).where(Zone.farm_id == farm.id, Zone.name.contains("Секция A")))
        assert farm and zone
        zone_id = zone.id
        threshold = farm.temp_threshold

    # Establish a known normal state before forcing an alarm transition.
    normal_values = (("temp", threshold - 5, "°C"), ("humidity", 60, "%"), ("co2", 700, "ppm"))
    for device_name in ("Контроллер 01", "Контроллер 05"):
        for code, value, unit in normal_values:
            accepted = send_reading(device_name, code, value, unit)
            assert accepted["accepted"] is True
            assert accepted["topic"].endswith(f"/section-a/{code}")
    wait_for_zone_tone(zone_id, "good")

    event_floor = latest_event_id()
    started_at = datetime.now(timezone.utc).replace(tzinfo=None)
    alarm_value = threshold + 12
    gateway_result = None
    for device_name in ("Контроллер 01", "Контроллер 05"):
        gateway_result = send_reading(device_name, "temp", alarm_value, "°C")

    deadline = time.time() + 10
    warning = None
    readings_count = 0
    while time.time() < deadline:
        with SessionLocal() as db:
            readings_count = db.scalar(
                select(func.count(TelemetryReading.id)).where(
                    TelemetryReading.source == "mqtt",
                    TelemetryReading.code == "temp",
                    TelemetryReading.value == alarm_value,
                    TelemetryReading.created_at >= started_at,
                    TelemetryReading.device_name.in_(("Контроллер 01", "Контроллер 05")),
                )
            )
            warning = db.scalar(
                select(FarmEvent).where(
                    FarmEvent.id > event_floor,
                    FarmEvent.severity == "warning",
                    FarmEvent.title.contains("Секция A"),
                ).order_by(FarmEvent.id.desc())
            )
            if readings_count >= 2 and warning:
                warning_id = warning.id
                warning_title = warning.title
                warning_description = warning.description
                break
        time.sleep(0.2)
    else:
        raise AssertionError("gateway readings or warning did not reach PostgreSQL")

    login = json_request(
        f"{BACKEND_URL}/api/v1/auth/login",
        {
            "email": "owner@specagro.local",
            "password": os.environ["DEFAULT_ADMIN_PASSWORD"],
        },
    )
    dashboard = json_request(
        f"{BACKEND_URL}/api/v1/dashboard",
        headers={"Authorization": f"Bearer {login['access_token']}"},
    )
    visible_event = next((item for item in dashboard["events"] if item["id"] == warning_id), None)
    assert visible_event, "warning is stored but not exposed to the application"
    assert "порог" in visible_event["description"].lower()

    print(
        "sensor -> local gateway -> MQTT -> FastAPI -> PostgreSQL -> app warning: ok\n"
        f"gateway={gateway_result['gateway_id']} topic={gateway_result['topic']}\n"
        f"event={warning_id} {warning_title}: {warning_description}"
    )


if __name__ == "__main__":
    main()
