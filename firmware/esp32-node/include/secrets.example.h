#pragma once

// Copy this file to secrets.h. Wi-Fi values are entered locally; the device
// values are copied from Dashboard -> Equipment -> ESP32.
#define WIFI_SSID "YOUR_WIFI_NAME"
#define WIFI_PASSWORD "YOUR_WIFI_PASSWORD"

#define DEVICE_ID "farm01-node01"
#define DEVICE_KEY "0000000000000000000000000000000000000000000000000000000000000000"
#define MQTT_HOST "192.168.1.100"
#define MQTT_PORT 1883
#define MQTT_TOPIC "specagro/v1/specagro-demo/1/farm01-node01/telemetry"

