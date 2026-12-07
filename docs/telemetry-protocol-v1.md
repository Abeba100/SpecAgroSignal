# Протокол телеметрии `specagro.telemetry.v1`

## Транспорт

- MQTT topic: `specagro/v1/{organization_slug}/{farm_id}/{hardware_id}/telemetry`
- QoS клиента: 0 для первой стендовой прошивки; backend подписан с QoS 1.
- REST-резерв: `POST /api/v1/device-ingest/v1/telemetry` с тем же envelope.
- Кодировка: UTF-8 JSON.

## Подписанный envelope

```json
{
  "body": "BASE64URL_COMPACT_JSON_WITHOUT_PADDING",
  "signature": "LOWERCASE_HEX_HMAC_SHA256_OF_BODY"
}
```

HMAC вычисляется от ASCII-строки `body` индивидуальным 64-символьным ключом
устройства. В базе ключ не хранится: backend выводит его из master key,
hardware ID и версии ключа. Смена ключа немедленно отзывает предыдущий.

## Содержимое body

```json
{
  "protocol": "specagro.telemetry.v1",
  "device_id": "farm01-node01",
  "boot_id": "8f27c2aa9b103d41",
  "sequence": 42,
  "sent_at": "2026-08-31T12:00:00Z",
  "firmware": "1.1.0",
  "metrics": [
    {"code":"temp","value":22.41,"unit":"°C","quality":"good","sensor":"SHT85"},
    {"code":"humidity","value":63.2,"unit":"%","quality":"good","sensor":"SHT85"},
    {"code":"co2","value":812,"unit":"ppm","quality":"good","sensor":"SCD30"},
    {"code":"fan_current","value":0.18,"unit":"A","quality":"good","sensor":"INA219"}
  ],
  "diagnostics": {"wifi_rssi":-61,"signal":78,"uptime_s":5400,"supply_v":5.03}
}
```

Пара `(boot_id, sequence)` уникальна для устройства. Повторный пакет получает
успешный ответ с `duplicate: true`, но не создаёт повторных измерений. Показания
с `quality: bad`, выключенные или незарегистрированные каналы не попадают в
операционные показатели. Коэффициент и смещение калибровки применяются на
backend, поэтому прошивку не нужно менять после полевой поверки.

## Ответ backend

```json
{
  "accepted": true,
  "duplicate": false,
  "device_id": "farm01-node01",
  "sequence": 42,
  "clock_status": "synced",
  "rejected_metrics": []
}
```

`clock_status: drift` означает расхождение часов более 10 минут. Пакет
принимается, но для обслуживания следует проверить NTP и доступ устройства к
сети.
