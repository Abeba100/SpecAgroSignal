from datetime import datetime, timedelta
import os

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import (
    AppUser, AuditLog, Device, DeviceChannel, DeviceIdentity, EquipmentTask, Farm, FarmEvent, FarmMetricConfig,
    FarmModuleConfig, FeatureEntitlement, Metric, Organization,
    OrganizationFarm, OrganizationMembership, SmsRecipient, StaffPresence,
    Subscription, TrendPoint, UserCredential, Zone,
)
from .security import derive_device_key, device_key_fingerprint, hash_password


METRICS = [
    dict(code="temp", label="Температура", value=22.4, unit="°C", status="Норма", tone="good", delta="+0.6° за час", icon="thermometer"),
    dict(code="humidity", label="Влажность", value=64, unit="%", status="Норма", tone="good", delta="-2% за час", icon="droplet"),
    dict(code="co2", label="CO₂", value=820, unit="ppm", status="Норма", tone="good", delta="+35 ppm", icon="wind"),
]

ZONES = [
    dict(name="Секция A · Молодняк", temp=21.8, humidity=62, air="Хорошо", status="Норма", tone="good"),
    dict(name="Секция B · Дойное стадо", temp=22.7, humidity=65, air="Хорошо", status="Норма", tone="good"),
    dict(name="Секция C · Сухостой", temp=27.9, humidity=71, air="Средне", status="Внимание", tone="warn"),
    dict(name="Кормовой блок", temp=20.1, humidity=56, air="Хорошо", status="Норма", tone="good"),
]

EVENTS = [
    ("20:48", "Повышенная температура", "Секция C: 27.9°C, порог 27°C", "warning"),
    ("18:14", "Вентиляция восстановлена", "Вентилятор V-03 снова передаёт телеметрию", "success"),
    ("15:31", "Рост влажности", "Секция B: кратковременный рост до 69%", "info"),
    ("12:05", "Синхронизация датчиков", "Все 24 устройства успешно синхронизированы", "success"),
    ("09:42", "Проверка резервного канала", "Резервный LTE-канал доступен", "success"),
]

TREND = [42, 46, 44, 49, 53, 51, 57, 61, 59, 63, 66, 62, 68, 72, 70, 74, 71, 69, 73, 76, 72, 68, 65, 64]
COMFORT = [51, 53, 58, 60, 62, 66, 64, 69, 73, 71, 78, 80, 79, 83, 86, 84, 87]


def seed_database(db: Session) -> None:
    existing = db.scalar(select(Farm.id).limit(1))
    if existing:
        return

    farm = Farm(name="Ферма №1", region="Московская область")
    db.add(farm)
    db.flush()

    for item in METRICS:
        db.add(Metric(farm_id=farm.id, **item))

    zones = []
    for item in ZONES:
        zone = Zone(farm_id=farm.id, **item)
        db.add(zone)
        zones.append(zone)
    db.flush()

    for i in range(8):
        db.add(Device(
            farm_id=farm.id,
            zone_id=zones[i % len(zones)].id,
            name=f"{'Датчик климата' if i % 2 else 'Контроллер'} {i + 1:02d}",
            device_type="sensor" if i % 2 else "controller",
            status="Контроль" if i == 5 else "Онлайн",
            tone="warn" if i == 5 else "good",
            temperature=round(20.4 + i * 0.8, 1),
            signal=92 - i * 3,
        ))

    now = datetime.now().replace(second=0, microsecond=0)
    for idx, (time_label, title, description, severity) in enumerate(EVENTS):
        hour, minute = map(int, time_label.split(":"))
        created = now.replace(hour=hour, minute=minute)
        if created > now:
            created -= timedelta(days=1)
        db.add(FarmEvent(
            farm_id=farm.id,
            title=title,
            description=description,
            severity=severity,
            created_at=created,
        ))

    for idx, value in enumerate(TREND):
        db.add(TrendPoint(farm_id=farm.id, series="temperature", position=idx, value=value))
    for idx, value in enumerate(COMFORT):
        db.add(TrendPoint(farm_id=farm.id, series="comfort", position=idx, value=value))

    db.commit()


PLATFORM_FEATURES = {
    "climate_monitoring": True,
    "device_monitoring": True,
    "analytics": True,
    "equipment_monitoring": True,
    "ventilation_control": True,
    "staff_presence": True,
    "sms_alerts": True,
}


def seed_platform(db: Session) -> None:
    """Attach existing v8 data to the first organization without altering legacy tables."""
    farm = db.scalar(select(Farm).order_by(Farm.id).limit(1))
    if not farm:
        return

    organization = db.scalar(select(Organization).order_by(Organization.id).limit(1))
    if not organization:
        organization = Organization(name="СпецАгроСигнал · Демо", slug="specagro-demo")
        db.add(organization)
        db.flush()
    if not db.scalar(select(OrganizationFarm).where(OrganizationFarm.farm_id == farm.id)):
        db.add(OrganizationFarm(organization_id=organization.id, farm_id=farm.id))

    people = [
        ("owner@specagro.local", "Алексей Смирнов", "owner"),
        ("manager@specagro.local", "Елена Волкова", "manager"),
        ("technician@specagro.local", "Илья Петров", "technician"),
    ]
    owner = None
    for email, full_name, role in people:
        user = db.scalar(select(AppUser).where(AppUser.email == email))
        if not user:
            user = AppUser(email=email, full_name=full_name)
            db.add(user)
            db.flush()
        if role == "owner":
            owner = user
        if not db.scalar(select(OrganizationMembership).where(OrganizationMembership.organization_id == organization.id, OrganizationMembership.user_id == user.id)):
            db.add(OrganizationMembership(organization_id=organization.id, user_id=user.id, role=role))
        if not db.scalar(select(UserCredential).where(UserCredential.user_id == user.id)):
            demo_password = os.environ["DEFAULT_ADMIN_PASSWORD"]
            db.add(UserCredential(user_id=user.id, password_hash=hash_password(demo_password), must_change_password=True))

    subscription = db.scalar(select(Subscription).where(Subscription.organization_id == organization.id))
    if not subscription:
        subscription = Subscription(
            organization_id=organization.id,
            plan_code="enterprise",
            status="active",
            current_period_end=datetime.utcnow() + timedelta(days=30),
        )
        db.add(subscription)
    elif os.getenv("DEMO_ENABLE_ALL_MODULES", "true").lower() == "true":
        subscription.plan_code = "enterprise"
        subscription.status = "active"

    for code, allowed in PLATFORM_FEATURES.items():
        entitlement = db.scalar(select(FeatureEntitlement).where(FeatureEntitlement.organization_id == organization.id, FeatureEntitlement.feature_code == code))
        if not entitlement:
            entitlement = FeatureEntitlement(organization_id=organization.id, feature_code=code, enabled=allowed, source="plan")
            db.add(entitlement)
        else:
            entitlement.enabled = allowed
        module_config = db.scalar(select(FarmModuleConfig).where(FarmModuleConfig.farm_id == farm.id, FarmModuleConfig.feature_code == code))
        if not module_config:
            module_config = FarmModuleConfig(
                farm_id=farm.id,
                feature_code=code,
                enabled=allowed,
            )
            db.add(module_config)
        else:
            module_config.enabled = allowed

    metric_configs = [
        ("temp", "Температура", "°C", -10, farm.temp_threshold),
        ("humidity", "Влажность", "%", 40, 80),
        ("co2", "CO₂", "ppm", 0, 1200),
    ]
    for code, label, unit, minimum, maximum in metric_configs:
        if not db.scalar(select(FarmMetricConfig).where(FarmMetricConfig.farm_id == farm.id, FarmMetricConfig.code == code)):
            db.add(FarmMetricConfig(farm_id=farm.id, code=code, label=label, unit=unit, enabled=True, warning_min=minimum, warning_max=maximum))

    # Two pre-registered ESP32 nodes make the commissioning flow visible in the
    # demo. Their individual keys are derived only when an owner provisions one.
    devices = db.scalars(select(Device).where(Device.farm_id == farm.id).order_by(Device.id).limit(2)).all()
    channel_templates = [
        ("temp", "°C", "SHT85"),
        ("humidity", "%", "SHT85"),
        ("co2", "ppm", "SCD30"),
        ("fan_current", "A", "INA219"),
    ]
    for index, device in enumerate(devices, start=1):
        identity = db.scalar(select(DeviceIdentity).where(DeviceIdentity.device_id == device.id))
        if not identity:
            hardware_id = f"farm01-node{index:02d}"
            device_key = derive_device_key(hardware_id, 1)
            identity = DeviceIdentity(
                device_id=device.id,
                hardware_id=hardware_id,
                key_version=1,
                key_fingerprint=device_key_fingerprint(device_key),
            )
            db.add(identity)
            db.flush()
        for code, unit, sensor_model in channel_templates:
            if not db.scalar(select(DeviceChannel).where(DeviceChannel.device_identity_id == identity.id, DeviceChannel.code == code)):
                db.add(DeviceChannel(device_identity_id=identity.id, code=code, unit=unit, sensor_model=sensor_model))

    if not db.scalar(select(EquipmentTask.id).where(EquipmentTask.farm_id == farm.id).limit(1)):
        devices = db.scalars(select(Device).where(Device.farm_id == farm.id).order_by(Device.id)).all()
        db.add_all([
            EquipmentTask(farm_id=farm.id, device_id=devices[0].id if devices else None, title="Проверка силового шкафа", status="planned", due_at=datetime.utcnow() + timedelta(days=3), assigned_to="Илья Петров"),
            EquipmentTask(farm_id=farm.id, device_id=devices[2].id if len(devices) > 2 else None, title="Очистка вентилятора V-03", status="in_progress", due_at=datetime.utcnow() + timedelta(days=1), assigned_to="Илья Петров"),
        ])
    if not db.scalar(select(StaffPresence.id).where(StaffPresence.farm_id == farm.id).limit(1)):
        db.add_all([
            StaffPresence(farm_id=farm.id, employee_name="Елена Волкова", badge_id="EMP-002", event_type="check_in", location="Главный вход", created_at=datetime.utcnow() - timedelta(hours=3)),
            StaffPresence(farm_id=farm.id, employee_name="Илья Петров", badge_id="EMP-003", event_type="check_in", location="Техническая зона", created_at=datetime.utcnow() - timedelta(hours=2)),
        ])
    if not db.scalar(select(SmsRecipient.id).where(SmsRecipient.organization_id == organization.id).limit(1)):
        db.add_all([
            SmsRecipient(organization_id=organization.id, name="Алексей Смирнов", phone="+7 900 000-00-01", enabled=True, minimum_severity="critical"),
            SmsRecipient(organization_id=organization.id, name="Елена Волкова", phone="+7 900 000-00-02", enabled=True, minimum_severity="warning"),
        ])

    if not db.scalar(select(AuditLog.id).where(AuditLog.organization_id == organization.id).limit(1)):
        db.add(AuditLog(
            organization_id=organization.id,
            farm_id=farm.id,
            actor_user_id=owner.id if owner else None,
            action="platform_initialized",
            entity_type="organization",
            entity_id=str(organization.id),
            details="Создана SaaS-конфигурация v11 и подключена существующая ферма.",
        ))
    db.commit()
