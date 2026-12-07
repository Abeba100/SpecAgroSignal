from datetime import datetime

from pydantic import BaseModel, Field


class SettingsUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    timezone: str | None = Field(default=None, max_length=80)
    refresh_seconds: int | None = Field(default=None, ge=5, le=300)
    critical_alerts: bool | None = None
    temp_threshold: float | None = Field(default=None, ge=-30, le=60)


class TelemetryIn(BaseModel):
    code: str = Field(min_length=1, max_length=40)
    value: float = Field(allow_inf_nan=False)
    unit: str | None = Field(default=None, max_length=20)
    device_name: str | None = Field(default=None, max_length=120)
    signal: int | None = Field(default=None, ge=0, le=100)


class ModuleUpdate(BaseModel):
    enabled: bool


class MemberRoleUpdate(BaseModel):
    role: str = Field(pattern="^(owner|manager|technician|employee|viewer)$")


class MetricConfigUpdate(BaseModel):
    enabled: bool | None = None
    warning_min: float | None = Field(default=None, ge=-10000, le=100000)
    warning_max: float | None = Field(default=None, ge=-10000, le=100000)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=180)
    password: str = Field(min_length=8, max_length=200)


class InvitationCreate(BaseModel):
    email: str = Field(min_length=3, max_length=180)
    role: str = Field(pattern="^(manager|technician|employee|viewer)$")


class InvitationAccept(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    full_name: str = Field(min_length=2, max_length=140)
    password: str = Field(min_length=10, max_length=200)


class PlanChange(BaseModel):
    plan_code: str = Field(pattern="^(basic|professional|enterprise)$")


class ModuleActionCreate(BaseModel):
    action: str = Field(min_length=2, max_length=80)
    value: str | None = Field(default="", max_length=200)


class EquipmentTaskUpdate(BaseModel):
    status: str = Field(pattern="^(planned|in_progress|completed)$")


class PresenceEventCreate(BaseModel):
    employee_name: str = Field(min_length=2, max_length=140)
    badge_id: str = Field(min_length=2, max_length=60)
    event_type: str = Field(pattern="^(check_in|check_out)$")
    location: str = Field(default="Главный вход", max_length=140)


class SmsRecipientCreate(BaseModel):
    name: str = Field(min_length=2, max_length=140)
    phone: str = Field(min_length=7, max_length=30)
    minimum_severity: str = Field(pattern="^(info|warning|critical)$")


class DeviceMetricV1(BaseModel):
    code: str = Field(pattern="^[a-z][a-z0-9_]{0,39}$")
    value: float = Field(allow_inf_nan=False)
    unit: str = Field(default="", max_length=20)
    quality: str = Field(default="good", pattern="^(good|uncertain|bad)$")
    sensor: str = Field(default="", max_length=80)


class DeviceDiagnosticsV1(BaseModel):
    wifi_rssi: int | None = Field(default=None, ge=-120, le=0)
    signal: int | None = Field(default=None, ge=0, le=100)
    uptime_s: int | None = Field(default=None, ge=0)
    supply_v: float | None = Field(default=None, ge=0, le=60)


class DevicePayloadV1(BaseModel):
    protocol: str = Field(pattern="^specagro\\.telemetry\\.v1$")
    device_id: str = Field(pattern="^[a-z0-9][a-z0-9-]{2,79}$")
    boot_id: str = Field(min_length=8, max_length=80)
    sequence: int = Field(ge=0)
    sent_at: datetime | None = None
    firmware: str = Field(default="unknown", min_length=1, max_length=40)
    metrics: list[DeviceMetricV1] = Field(min_length=1, max_length=32)
    diagnostics: DeviceDiagnosticsV1 = Field(default_factory=DeviceDiagnosticsV1)


class SignedDeviceEnvelope(BaseModel):
    body: str = Field(min_length=20, max_length=16384)
    signature: str = Field(pattern="^[0-9a-fA-F]{64}$")


class DeviceProvisionRequest(BaseModel):
    hardware_id: str = Field(pattern="^[a-z0-9][a-z0-9-]{2,79}$")
    rotate_key: bool = False


class DeviceChannelUpdate(BaseModel):
    enabled: bool | None = None
    calibration_offset: float | None = Field(default=None, ge=-10000, le=10000)
    calibration_scale: float | None = Field(default=None, gt=0, le=10000)
