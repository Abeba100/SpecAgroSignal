import json
import math
import os
import random
import time
import urllib.error
import urllib.request

INTERVAL = float(os.getenv("SIMULATOR_INTERVAL", "3"))
GATEWAY_URL = os.getenv("GATEWAY_URL", "http://gateway:8080/api/v1/readings")
GATEWAY_API_KEY = os.environ["GATEWAY_API_KEY"]
step = 0

devices = [
    {"slug": "section-a", "device": "Контроллер 01", "temp": 21.8, "humidity": 62, "co2": 720, "phase": 0.0, "signal": 93},
    {"slug": "section-b", "device": "Датчик климата 02", "temp": 22.7, "humidity": 65, "co2": 860, "phase": 0.8, "signal": 88},
    {"slug": "section-c", "device": "Контроллер 03", "temp": 26.2, "humidity": 70, "co2": 1080, "phase": 1.6, "signal": 89},
    {"slug": "feed-block", "device": "Датчик климата 04", "temp": 20.1, "humidity": 56, "co2": 690, "phase": 2.4, "signal": 85},
    {"slug": "section-a", "device": "Контроллер 05", "temp": 22.0, "humidity": 61, "co2": 740, "phase": 3.0, "signal": 82},
    {"slug": "section-b", "device": "Датчик климата 06", "temp": 23.0, "humidity": 66, "co2": 890, "phase": 3.8, "signal": 78},
    {"slug": "section-c", "device": "Контроллер 07", "temp": 26.0, "humidity": 69, "co2": 1050, "phase": 4.6, "signal": 76},
    {"slug": "feed-block", "device": "Датчик климата 08", "temp": 20.3, "humidity": 57, "co2": 710, "phase": 5.4, "signal": 72},
]

def send_to_gateway(payload):
    request = urllib.request.Request(
        GATEWAY_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "X-Gateway-Key": GATEWAY_API_KEY},
        method="POST",
    )
    last_error = None
    for attempt in range(5):
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                if response.status == 202:
                    return
        except (OSError, urllib.error.HTTPError) as exc:
            last_error = exc
            time.sleep(min(2 ** attempt, 5))
    raise RuntimeError(f"local gateway is unavailable: {last_error}")


print(f"SpecAgroSignal farm sensor simulator started; gateway={GATEWAY_URL}")
while True:
    summaries = []
    for index, zone in enumerate(devices):
        wave = math.sin(step / (12 + index) + zone["phase"])
        # Section C periodically crosses the configured temperature thresholds.
        temp_amp = 1.8 if zone["slug"] == "section-c" else 0.7
        temperature = round(zone["temp"] + temp_amp * wave + random.uniform(-0.15, 0.15), 1)
        humidity = round(zone["humidity"] + 2.5 * math.sin(step / 17 + zone["phase"]) + random.uniform(-0.5, 0.5), 1)
        co2 = round(zone["co2"] + 110 * max(0, wave) + random.uniform(-12, 12))
        signal = max(60, min(100, zone["signal"] + random.randint(-2, 2)))

        packets = [
            ("temp", temperature, "°C"),
            ("humidity", humidity, "%"),
            ("co2", co2, "ppm"),
        ]
        for code, value, unit in packets:
            payload = {
                "zone": zone["slug"],
                "code": code,
                "value": value,
                "unit": unit,
                "device_name": zone["device"],
                "signal": signal,
            }
            send_to_gateway(payload)

        summaries.append(f"{zone['slug']}: {temperature}°C {humidity}% CO2={co2}")

    print(" | ".join(summaries))
    step += 1
    time.sleep(INTERVAL)
