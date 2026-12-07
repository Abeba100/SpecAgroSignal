#pragma once

#define FIRMWARE_VERSION "1.2.0-dht11"
#define TELEMETRY_PROTOCOL "specagro.telemetry.v1"
#define TELEMETRY_INTERVAL_MS 10000UL

// Waveshare ESP32 One, 40-pin connector:
// physical 3 = GPIO18/SDA, physical 5 = GPIO23/SCL,
// physical 11 = GPIO19/RX, physical 40 = GPIO25/TX.
#define I2C_SDA_PIN 18
#define I2C_SCL_PIN 23
#define FAN_PWM_PIN 14
#define PN532_IRQ_PIN 4
#define PN532_RESET_PIN 5
#define DHT11_PIN 27

// Automatic baseline correction is unsuitable for a continuously occupied
// livestock building that may not regularly reach fresh-air CO2 levels.
#define SCD30_AUTOCALIBRATION 0

// The MOSFET output is always forced LOW at boot. Set serial test to 1 only
// after the low-voltage fan circuit has passed the wiring checks.
#define ENABLE_FAN_OUTPUT 0
#define ENABLE_FAN_SERIAL_TEST 0

// Current bench profile: the only installed sensor is the training DHT11.
// Change these flags only when the corresponding physical modules arrive.
#define ENABLE_DHT11 1
#define ENABLE_SHT85 0
#define ENABLE_SCD30 0
#define ENABLE_INA219 0
#define ENABLE_PN532 0
