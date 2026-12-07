#include <Arduino.h>
#include <ArduinoJson.h>
#include <PubSubClient.h>
#include <WiFi.h>
#include <Wire.h>
#include <mbedtls/base64.h>
#include <mbedtls/md.h>
#include <time.h>

#include "device_config.h"
#if __has_include("secrets.h")
#include "secrets.h"
#else
#include "secrets.example.h"
#endif

#if ENABLE_DHT11
#include <DHT.h>
DHT dht11(DHT11_PIN, DHT11);
#endif
#if ENABLE_SHT85
#include <SHTSensor.h>
SHTSensor sht85(SHTSensor::SHT85);
#endif
#if ENABLE_SCD30
#include <SparkFun_SCD30_Arduino_Library.h>
SCD30 scd30;
#endif
#if ENABLE_INA219
#include <Adafruit_INA219.h>
Adafruit_INA219 ina219;
#endif
#if ENABLE_PN532
#include <Adafruit_PN532.h>
Adafruit_PN532 pn532(PN532_IRQ_PIN, PN532_RESET_PIN, &Wire);
#endif

WiFiClient networkClient;
PubSubClient mqtt(networkClient);

String bootId;
uint32_t sequenceNumber = 0;
uint32_t lastPublishAt = 0;
uint32_t lastReconnectAttempt = 0;
uint32_t lastWifiAttempt = 0;
bool shtReady = false;
bool scdReady = false;
bool inaReady = false;
bool pn532Ready = false;
#if ENABLE_FAN_OUTPUT
bool fanIsOn = false;
#endif

static String hex32(uint32_t value) {
  char buffer[9];
  snprintf(buffer, sizeof(buffer), "%08lx", static_cast<unsigned long>(value));
  return String(buffer);
}

static String base64Url(const String &plain) {
  size_t outputLength = 0;
  const size_t capacity = 4 * ((plain.length() + 2) / 3) + 1;
  unsigned char *buffer = new unsigned char[capacity];
  if (!buffer) return "";
  int result = mbedtls_base64_encode(buffer, capacity, &outputLength,
                                     reinterpret_cast<const unsigned char *>(plain.c_str()), plain.length());
  if (result != 0) {
    delete[] buffer;
    return "";
  }
  String encoded;
  encoded.reserve(outputLength);
  for (size_t i = 0; i < outputLength; ++i) {
    char value = static_cast<char>(buffer[i]);
    if (value == '+') value = '-';
    if (value == '/') value = '_';
    if (value != '=') encoded += value;
  }
  delete[] buffer;
  return encoded;
}

static String hmacSha256(const String &body) {
  unsigned char digest[32];
  mbedtls_md_context_t context;
  mbedtls_md_init(&context);
  const mbedtls_md_info_t *info = mbedtls_md_info_from_type(MBEDTLS_MD_SHA256);
  if (!info || mbedtls_md_setup(&context, info, 1) != 0) return "";
  mbedtls_md_hmac_starts(&context, reinterpret_cast<const unsigned char *>(DEVICE_KEY), strlen(DEVICE_KEY));
  mbedtls_md_hmac_update(&context, reinterpret_cast<const unsigned char *>(body.c_str()), body.length());
  mbedtls_md_hmac_finish(&context, digest);
  mbedtls_md_free(&context);
  char output[65];
  for (size_t i = 0; i < sizeof(digest); ++i) snprintf(output + i * 2, 3, "%02x", digest[i]);
  output[64] = '\0';
  return String(output);
}

static void addMetric(JsonArray metrics, const char *code, float value, const char *unit,
                      const char *sensor, const char *quality = "good") {
  if (isnan(value) || isinf(value)) return;
  JsonObject item = metrics.add<JsonObject>();
  item["code"] = code;
  item["value"] = serialized(String(value, 2));
  item["unit"] = unit;
  item["quality"] = quality;
  item["sensor"] = sensor;
}

static String utcTimestamp() {
  struct tm timeInfo;
  if (!getLocalTime(&timeInfo, 50)) return "";
  char buffer[25];
  strftime(buffer, sizeof(buffer), "%Y-%m-%dT%H:%M:%SZ", &timeInfo);
  return String(buffer);
}

static int signalPercent() {
  if (WiFi.status() != WL_CONNECTED) return 0;
  return constrain(2 * (WiFi.RSSI() + 100), 0, 100);
}


static void setFanOutput(bool enabled) {
#if ENABLE_FAN_OUTPUT
  fanIsOn = enabled;
  digitalWrite(FAN_PWM_PIN, enabled ? HIGH : LOW);
  Serial.printf("Fan test output: %s\n", enabled ? "ON" : "OFF");
#else
  (void)enabled;
#endif
}

static void readSerialCommands() {
#if ENABLE_FAN_OUTPUT && ENABLE_FAN_SERIAL_TEST
  static String command;
  while (Serial.available()) {
    const char value = static_cast<char>(Serial.read());
    if (value == '\r') continue;
    if (value != '\n') {
      if (command.length() < 32) command += value;
      continue;
    }
    command.trim();
    command.toLowerCase();
    if (command == "fan on") setFanOutput(true);
    else if (command == "fan off") setFanOutput(false);
    else if (command.length()) Serial.println("Commands: fan on | fan off");
    command = "";
  }
#endif
}

static void connectNetwork() {
  if (WiFi.status() == WL_CONNECTED) return;
  if (lastWifiAttempt != 0 && millis() - lastWifiAttempt < 10000) return;
  lastWifiAttempt = millis();
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.printf("Connecting to Wi-Fi '%s'...\n", WIFI_SSID);
}

static bool connectMqtt() {
  if (mqtt.connected()) return true;
  if (millis() - lastReconnectAttempt < 5000) return false;
  lastReconnectAttempt = millis();
  return mqtt.connect(DEVICE_ID);
}

static bool publishTelemetry() {
  JsonDocument inner;
  inner["protocol"] = TELEMETRY_PROTOCOL;
  inner["device_id"] = DEVICE_ID;
  inner["boot_id"] = bootId;
  inner["sequence"] = sequenceNumber;
  String timestamp = utcTimestamp();
  if (timestamp.length()) inner["sent_at"] = timestamp;
  inner["firmware"] = FIRMWARE_VERSION;
  JsonArray metrics = inner["metrics"].to<JsonArray>();

  bool climateAdded = false;
#if ENABLE_DHT11
  const float dhtHumidity = dht11.readHumidity();
  const float dhtTemperature = dht11.readTemperature();
  if (!isnan(dhtTemperature) && !isnan(dhtHumidity)) {
    addMetric(metrics, "temp", dhtTemperature, "°C", "DHT11", "uncertain");
    addMetric(metrics, "humidity", dhtHumidity, "%", "DHT11", "uncertain");
    climateAdded = true;
  } else {
    Serial.println("DHT11 read failed");
  }
#endif
#if ENABLE_SHT85
  if (shtReady && sht85.readSample()) {
    addMetric(metrics, "temp", sht85.getTemperature(), "°C", "SHT85");
    addMetric(metrics, "humidity", sht85.getHumidity(), "%", "SHT85");
    climateAdded = true;
  }
#endif
#if ENABLE_SCD30
  if (scdReady && scd30.dataAvailable()) {
    addMetric(metrics, "co2", scd30.getCO2(), "ppm", "SCD30");
    if (!climateAdded) {
      addMetric(metrics, "temp", scd30.getTemperature(), "°C", "SCD30", "uncertain");
      addMetric(metrics, "humidity", scd30.getHumidity(), "%", "SCD30", "uncertain");
    }
  }
#endif
#if ENABLE_INA219
  if (inaReady) addMetric(metrics, "fan_current", ina219.getCurrent_mA() / 1000.0F, "A", "INA219");
#endif

  if (metrics.size() == 0) {
    Serial.println("No valid sensor readings; packet skipped");
    return false;
  }
  JsonObject diagnostics = inner["diagnostics"].to<JsonObject>();
  diagnostics["wifi_rssi"] = WiFi.RSSI();
  diagnostics["signal"] = signalPercent();
  diagnostics["uptime_s"] = millis() / 1000;
#if ENABLE_INA219
  if (inaReady) diagnostics["supply_v"] = serialized(String(ina219.getBusVoltage_V(), 2));
#endif

  String innerJson;
  serializeJson(inner, innerJson);
  String body = base64Url(innerJson);
  String signature = hmacSha256(body);
  if (!body.length() || !signature.length()) return false;

  JsonDocument envelope;
  envelope["body"] = body;
  envelope["signature"] = signature;
  String packet;
  serializeJson(envelope, packet);
  bool published = mqtt.publish(MQTT_TOPIC, packet.c_str(), false);
  if (published) {
    Serial.printf("Published packet %lu (%u bytes)\n", static_cast<unsigned long>(sequenceNumber), packet.length());
    ++sequenceNumber;
  }
  return published;
}

void setup() {
  Serial.begin(115200);
  delay(250);
  bootId = hex32(esp_random()) + hex32(esp_random());
  Wire.begin(I2C_SDA_PIN, I2C_SCL_PIN);

#if ENABLE_DHT11
  dht11.begin();
#endif

#if ENABLE_FAN_OUTPUT
  pinMode(FAN_PWM_PIN, OUTPUT);
  setFanOutput(false);
#endif

#if ENABLE_SHT85
  shtReady = sht85.init(Wire);
  if (shtReady) sht85.setAccuracy(SHTSensor::SHT_ACCURACY_HIGH);
#endif
#if ENABLE_SCD30
  scdReady = scd30.begin(Wire, SCD30_AUTOCALIBRATION != 0);
#endif
#if ENABLE_INA219
  inaReady = ina219.begin(&Wire);
#endif
#if ENABLE_PN532
  pn532.begin();
  pn532Ready = pn532.getFirmwareVersion() != 0;
  if (pn532Ready) pn532.SAMConfig();
#endif

  connectNetwork();
  configTime(0, 0, "pool.ntp.org", "time.cloudflare.com");
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setBufferSize(4096);
  Serial.printf("SpecAgroSignal node %s, boot %s\n", DEVICE_ID, bootId.c_str());
}

void loop() {
  readSerialCommands();
  if (WiFi.status() != WL_CONNECTED) connectNetwork();
  if (WiFi.status() == WL_CONNECTED) {
    connectMqtt();
    mqtt.loop();
  }

#if ENABLE_PN532
  if (pn532Ready) {
    uint8_t uid[7];
    uint8_t uidLength = 0;
    if (pn532.readPassiveTargetID(PN532_MIFARE_ISO14443A, uid, &uidLength, 20)) {
      Serial.print("RFID UID:");
      for (uint8_t i = 0; i < uidLength; ++i) Serial.printf("%02X", uid[i]);
      Serial.println();
    }
  }
#endif

  if (mqtt.connected() && (lastPublishAt == 0 || millis() - lastPublishAt >= TELEMETRY_INTERVAL_MS)) {
    if (publishTelemetry()) lastPublishAt = millis();
  }
  delay(20);
}
