from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class Farm(Base):
    __tablename__ = "farms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), default="Ферма №1")
    region: Mapped[str] = mapped_column(String(160), default="Московская область")
    timezone: Mapped[str] = mapped_column(String(80), default="Москва (UTC+3)")
    refresh_seconds: Mapped[int] = mapped_column(Integer, default=10)
    critical_alerts: Mapped[bool] = mapped_column(Boolean, default=True)
    temp_threshold: Mapped[float] = mapped_column(Float, default=27.0)

    metrics: Mapped[list["Metric"]] = relationship(back_populates="farm", cascade="all, delete-orphan")
    zones: Mapped[list["Zone"]] = relationship(back_populates="farm", cascade="all, delete-orphan")
    devices: Mapped[list["Device"]] = relationship(back_populates="farm", cascade="all, delete-orphan")
    events: Mapped[list["FarmEvent"]] = relationship(back_populates="farm", cascade="all, delete-orphan")
    trends: Mapped[list["TrendPoint"]] = relationship(back_populates="farm", cascade="all, delete-orphan")
    telemetry: Mapped[list["TelemetryReading"]] = relationship(back_populates="farm", cascade="all, delete-orphan")


class Metric(Base):
    __tablename__ = "metrics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), index=True)
    code: Mapped[str] = mapped_column(String(40), index=True)
    label: Mapped[str] = mapped_column(String(80))
    value: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(40), default="Норма")
    tone: Mapped[str] = mapped_column(String(20), default="good")
    delta: Mapped[str] = mapped_column(String(80), default="")
    icon: Mapped[str] = mapped_column(String(40), default="activity")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    farm: Mapped[Farm] = relationship(back_populates="metrics")


class Zone(Base):
    __tablename__ = "zones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), index=True)
    name: Mapped[str] = mapped_column(String(140))
    temp: Mapped[float] = mapped_column(Float)
    humidity: Mapped[float] = mapped_column(Float)
    air: Mapped[str] = mapped_column(String(40), default="Хорошо")
    status: Mapped[str] = mapped_column(String(40), default="Норма")
    tone: Mapped[str] = mapped_column(String(20), default="good")

    farm: Mapped[Farm] = relationship(back_populates="zones")
    devices: Mapped[list["Device"]] = relationship(back_populates="zone")


class Device(Base):
    __tablename__ = "devices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), index=True)
    zone_id: Mapped[int | None] = mapped_column(ForeignKey("zones.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(120))
    device_type: Mapped[str] = mapped_column(String(40), default="sensor")
    status: Mapped[str] = mapped_column(String(40), default="Онлайн")
    tone: Mapped[str] = mapped_column(String(20), default="good")
    temperature: Mapped[float] = mapped_column(Float, default=0)
    signal: Mapped[int] = mapped_column(Integer, default=100)

    farm: Mapped[Farm] = relationship(back_populates="devices")
    zone: Mapped[Zone | None] = relationship(back_populates="devices")


class DeviceIdentity(Base):
    """Provisioned physical node. Its secret is derived, never stored in the database."""
    __tablename__ = "device_identities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id"), unique=True, index=True)
    hardware_id: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    key_version: Mapped[int] = mapped_column(Integer, default=1)
    key_fingerprint: Mapped[str] = mapped_column(String(64))
    protocol_version: Mapped[str] = mapped_column(String(60), default="specagro.telemetry.v1")
    firmware_version: Mapped[str] = mapped_column(String(40), default="not-connected")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_boot_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    last_sequence: Mapped[int] = mapped_column(Integer, default=-1)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    last_rssi: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    device: Mapped[Device] = relationship()
    channels: Mapped[list["DeviceChannel"]] = relationship(back_populates="identity", cascade="all, delete-orphan")


class DeviceChannel(Base):
    __tablename__ = "device_channels"
    __table_args__ = (UniqueConstraint("device_identity_id", "code", name="uq_device_channel_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_identity_id: Mapped[int] = mapped_column(ForeignKey("device_identities.id"), index=True)
    code: Mapped[str] = mapped_column(String(60), index=True)
    unit: Mapped[str] = mapped_column(String(20), default="")
    sensor_model: Mapped[str] = mapped_column(String(80), default="")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    calibration_offset: Mapped[float] = mapped_column(Float, default=0)
    calibration_scale: Mapped[float] = mapped_column(Float, default=1)
    last_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_quality: Mapped[str] = mapped_column(String(20), default="unknown")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    identity: Mapped[DeviceIdentity] = relationship(back_populates="channels")


class TelemetryPacket(Base):
    __tablename__ = "telemetry_packets"
    __table_args__ = (UniqueConstraint("device_identity_id", "boot_id", "sequence", name="uq_device_packet_sequence"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_identity_id: Mapped[int] = mapped_column(ForeignKey("device_identities.id"), index=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), index=True)
    boot_id: Mapped[str] = mapped_column(String(80))
    sequence: Mapped[int] = mapped_column(Integer)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    protocol_version: Mapped[str] = mapped_column(String(60))
    firmware_version: Mapped[str] = mapped_column(String(40), default="unknown")
    payload_hash: Mapped[str] = mapped_column(String(64))
    clock_status: Mapped[str] = mapped_column(String(20), default="synced")
    metric_count: Mapped[int] = mapped_column(Integer, default=0)
    received_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class FarmEvent(Base):
    __tablename__ = "farm_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), index=True)
    title: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(String(500))
    severity: Mapped[str] = mapped_column(String(30), default="info")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)

    farm: Mapped[Farm] = relationship(back_populates="events")


class TrendPoint(Base):
    __tablename__ = "trend_points"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), index=True)
    series: Mapped[str] = mapped_column(String(40), index=True)
    position: Mapped[int] = mapped_column(Integer)
    value: Mapped[float] = mapped_column(Float)

    farm: Mapped[Farm] = relationship(back_populates="trends")


class TelemetryReading(Base):
    __tablename__ = "telemetry_readings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), index=True)
    code: Mapped[str] = mapped_column(String(40), index=True)
    value: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(20), default="")
    device_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    signal: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(String(40), default="api")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)

    farm: Mapped[Farm] = relationship(back_populates="telemetry")


class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class OrganizationFarm(Base):
    __tablename__ = "organization_farms"
    __table_args__ = (UniqueConstraint("organization_id", "farm_id", name="uq_organization_farm"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), unique=True, index=True)


class AppUser(Base):
    __tablename__ = "app_users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(180), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(140))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class OrganizationMembership(Base):
    __tablename__ = "organization_memberships"
    __table_args__ = (UniqueConstraint("organization_id", "user_id", name="uq_organization_member"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_users.id"), index=True)
    role: Mapped[str] = mapped_column(String(30), default="employee")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Subscription(Base):
    __tablename__ = "subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), unique=True, index=True)
    plan_code: Mapped[str] = mapped_column(String(40), default="professional")
    status: Mapped[str] = mapped_column(String(30), default="active")
    current_period_end: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class FeatureEntitlement(Base):
    __tablename__ = "feature_entitlements"
    __table_args__ = (UniqueConstraint("organization_id", "feature_code", name="uq_organization_feature"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    feature_code: Mapped[str] = mapped_column(String(60), index=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    source: Mapped[str] = mapped_column(String(30), default="plan")


class FarmModuleConfig(Base):
    __tablename__ = "farm_module_configs"
    __table_args__ = (UniqueConstraint("farm_id", "feature_code", name="uq_farm_module"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), index=True)
    feature_code: Mapped[str] = mapped_column(String(60), index=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    settings_json: Mapped[str] = mapped_column(Text, default="{}")


class FarmMetricConfig(Base):
    __tablename__ = "farm_metric_configs"
    __table_args__ = (UniqueConstraint("farm_id", "code", name="uq_farm_metric"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), index=True)
    code: Mapped[str] = mapped_column(String(60), index=True)
    label: Mapped[str] = mapped_column(String(100))
    unit: Mapped[str] = mapped_column(String(20), default="")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    warning_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    warning_max: Mapped[float | None] = mapped_column(Float, nullable=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    farm_id: Mapped[int | None] = mapped_column(ForeignKey("farms.id"), nullable=True, index=True)
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("app_users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(80), index=True)
    entity_type: Mapped[str] = mapped_column(String(60))
    entity_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    details: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class UserCredential(Base):
    __tablename__ = "user_credentials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_users.id"), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class OrganizationInvitation(Base):
    __tablename__ = "organization_invitations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    email: Mapped[str] = mapped_column(String(180), index=True)
    role: Mapped[str] = mapped_column(String(30), default="employee")
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    invited_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("app_users.id"), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ModuleAction(Base):
    __tablename__ = "module_actions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), index=True)
    module_code: Mapped[str] = mapped_column(String(60), index=True)
    action: Mapped[str] = mapped_column(String(80))
    value: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[str] = mapped_column(String(30), default="simulated")
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("app_users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class EquipmentTask(Base):
    __tablename__ = "equipment_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), index=True)
    device_id: Mapped[int | None] = mapped_column(ForeignKey("devices.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(180))
    status: Mapped[str] = mapped_column(String(30), default="planned")
    due_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    assigned_to: Mapped[str] = mapped_column(String(140), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class StaffPresence(Base):
    __tablename__ = "staff_presence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id"), index=True)
    employee_name: Mapped[str] = mapped_column(String(140))
    badge_id: Mapped[str] = mapped_column(String(60), index=True)
    event_type: Mapped[str] = mapped_column(String(20))
    location: Mapped[str] = mapped_column(String(140), default="Главный вход")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class SmsRecipient(Base):
    __tablename__ = "sms_recipients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    name: Mapped[str] = mapped_column(String(140))
    phone: Mapped[str] = mapped_column(String(30))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    minimum_severity: Mapped[str] = mapped_column(String(20), default="warning")
