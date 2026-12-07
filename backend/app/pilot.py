"""Isolated pilot database: never convert or erase an existing demonstration farm."""
import os
from sqlalchemy import select
from .models import (Farm, Zone, Metric, Device, Organization, OrganizationFarm,
    AppUser, OrganizationMembership, UserCredential, Subscription,
    FeatureEntitlement, FarmModuleConfig, FarmMetricConfig)
from .security import hash_password


def seed_pilot(db):
    farm = db.scalar(select(Farm).limit(1))
    if farm:
        if farm.name != "Курятник · пилот":
            raise RuntimeError("Pilot requires its own empty database; existing farm was left unchanged")
        return
    farm = Farm(name="Курятник · пилот", region="Опытная площадка", temp_threshold=27)
    db.add(farm); db.flush()
    zone = Zone(farm_id=farm.id, name="Курятник", temp=0, humidity=0, air="Нет данных", status="Нет данных", tone="warn")
    db.add(zone); db.flush()
    db.add(Device(farm_id=farm.id, zone_id=zone.id, name="Training DHT11", device_type="sensor", status="Офлайн", tone="danger", temperature=0, signal=0))
    for code, label, unit, icon, lo, hi in [
        ("temp", "Температура", "°C", "thermometer", -10, 27),
        ("humidity", "Влажность", "%", "droplet", 40, 80),
        ("co2", "CO₂", "ppm", "wind", 0, 1200)]:
        db.add(Metric(farm_id=farm.id, code=code, label=label, value=0, unit=unit, status="Нет данных", tone="warn", delta="Ожидается реальный датчик", icon=icon))
        db.add(FarmMetricConfig(farm_id=farm.id, code=code, label=label, unit=unit, enabled=code != "co2", warning_min=lo, warning_max=hi))
    org = Organization(name="СпецАгроСигнал · Пилот", slug="specagro-pilot")
    db.add(org); db.flush()
    db.add(OrganizationFarm(organization_id=org.id, farm_id=farm.id))
    user = AppUser(email="owner@specagro.local", full_name="Потапов Семён")
    db.add(user); db.flush()
    db.add(OrganizationMembership(organization_id=org.id, user_id=user.id, role="owner"))
    db.add(UserCredential(user_id=user.id, password_hash=hash_password(os.environ["DEFAULT_ADMIN_PASSWORD"]), must_change_password=True))
    db.add(Subscription(organization_id=org.id, plan_code="enterprise", status="active"))
    for code in ["climate_monitoring", "device_monitoring", "analytics", "equipment_monitoring", "ventilation_control", "staff_presence", "sms_alerts"]:
        enabled = code in {"climate_monitoring", "device_monitoring"}
        db.add(FeatureEntitlement(organization_id=org.id, feature_code=code, enabled=enabled, source="pilot"))
        db.add(FarmModuleConfig(farm_id=farm.id, feature_code=code, enabled=enabled))
    db.commit()
