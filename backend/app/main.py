import asyncio
import hashlib
import json
import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from statistics import median

import paho.mqtt.client as mqtt
from fastapi import Depends, FastAPI, Header, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import or_, select, text
from sqlalchemy.orm import Session

from .database import Base, SessionLocal, engine, get_db
from .models import (
    AppUser, AuditLog, Device, DeviceChannel, DeviceIdentity, EquipmentTask, Farm, FarmEvent, FarmMetricConfig,
    FarmModuleConfig, FeatureEntitlement, Metric, Organization,
    ModuleAction, OrganizationFarm, OrganizationInvitation, OrganizationMembership,
    SmsRecipient, StaffPresence, Subscription, TelemetryPacket, TelemetryReading, TrendPoint,
    UserCredential, Zone,
)
from .schemas import (
    DeviceChannelUpdate, DevicePayloadV1, DeviceProvisionRequest, EquipmentTaskUpdate, InvitationAccept, InvitationCreate, LoginRequest,
    MemberRoleUpdate, MetricConfigUpdate, ModuleActionCreate, ModuleUpdate,
    PlanChange, PresenceEventCreate, SettingsUpdate, SignedDeviceEnvelope, SmsRecipientCreate, TelemetryIn,
)
from .security import (
    create_access_token, decode_access_token, decode_device_body, derive_device_key,
    device_key_fingerprint, hash_password, invitation_token, token_digest,
    verify_device_signature, verify_password,
)
from .seed import seed_database, seed_platform
from . import feeding

PILOT_MODE = os.getenv("PILOT_MODE", "false").lower() == "true"


websocket_clients: dict[WebSocket, int] = {}
bearer_scheme = HTTPBearer(auto_error=False)
# Latest gas readings per zone are kept in memory so the MVP can calculate
# air quality without changing the existing database schema/volume.
zone_air_state: dict[tuple[int, int], dict[str, float]] = {}
zone_divergence_state: dict[tuple[int, int], bool] = {}

FEATURE_CATALOG = [
    {"code": "climate_monitoring", "name": "Микроклимат", "description": "Температура, влажность, CO₂", "icon": "thermometer"},
    {"code": "device_monitoring", "name": "Контроль устройств", "description": "Связь, состояние и история оборудования", "icon": "sensor"},
    {"code": "analytics", "name": "Аналитика", "description": "Тренды, сравнения и рекомендации", "icon": "chart"},
    {"code": "equipment_monitoring", "name": "Оборудование", "description": "Наработка, аварии и обслуживание", "icon": "server"},
    {"code": "ventilation_control", "name": "Управление вентиляцией", "description": "Сценарии и дистанционные команды", "icon": "wind"},
    {"code": "staff_presence", "name": "Присутствие сотрудников", "description": "Смены, входы и нахождение на объекте", "icon": "users"},
    {"code": "sms_alerts", "name": "SMS-уведомления", "description": "Критические сообщения без интернета", "icon": "bell"},
]

PLAN_CATALOG = [
    {"code": "basic", "name": "Базовый", "price": "от 7 900 ₽/мес", "features": ["climate_monitoring", "device_monitoring"]},
    {"code": "professional", "name": "Профессиональный", "price": "от 19 900 ₽/мес", "features": ["climate_monitoring", "device_monitoring", "analytics", "equipment_monitoring"]},
    {"code": "enterprise", "name": "Корпоративный", "price": "от 49 900 ₽/мес", "features": [item["code"] for item in FEATURE_CATALOG]},
]


def get_auth_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    x_farm_id: int | None = Header(default=None, alias="X-Farm-Id"),
    db: Session = Depends(get_db),
) -> dict:
    if not credentials:
        raise HTTPException(status_code=401, detail="Authentication required")
    payload = decode_access_token(credentials.credentials)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    user = db.get(AppUser, int(payload["sub"]))
    membership = db.scalar(select(OrganizationMembership).where(
        OrganizationMembership.organization_id == int(payload["org"]),
        OrganizationMembership.user_id == int(payload["sub"]),
    ))
    if not user or not user.is_active or not membership:
        raise HTTPException(status_code=403, detail="Access denied")
    links = db.scalars(select(OrganizationFarm).where(OrganizationFarm.organization_id == membership.organization_id).order_by(OrganizationFarm.id)).all()
    if not links:
        raise HTTPException(status_code=403, detail="No farms assigned")
    selected_link = next((item for item in links if item.farm_id == x_farm_id), links[0]) if x_farm_id else links[0]
    if x_farm_id and selected_link.farm_id != x_farm_id:
        raise HTTPException(status_code=403, detail="Farm does not belong to this organization")
    farm = db.get(Farm, selected_link.farm_id)
    if not farm:
        raise HTTPException(status_code=404, detail="Farm not found")
    return {"user": user, "membership": membership, "organization_id": membership.organization_id, "farm": farm}


def require_roles(*allowed_roles: str):
    def dependency(context: dict = Depends(get_auth_context)) -> dict:
        if context["membership"].role not in allowed_roles:
            raise HTTPException(status_code=403, detail="Insufficient role")
        return context
    return dependency


def serialize_metric(item: Metric, current_value: float | None = None, source_label: str | None = None) -> dict:
    raw_value = item.value if current_value is None else current_value
    value = int(raw_value) if float(raw_value).is_integer() else round(raw_value, 1)
    return {
        "id": item.code,
        "label": item.label,
        "value": str(value),
        "unit": item.unit,
        "status": item.status,
        "tone": item.tone,
        "delta": source_label or item.delta,
        "icon": item.icon,
    }


def serialize_zone(item: Zone, snapshot: dict | None = None) -> dict:
    snapshot = snapshot or {}
    temp = snapshot.get("temp", item.temp)
    humidity = snapshot.get("humidity", item.humidity)
    return {
        "id": item.id,
        "name": item.name,
        "temp": f"{temp:.1f}°C" if temp is not None else "Нет данных",
        "humidity": f"{humidity:.0f}%" if humidity is not None else "Нет данных",
        "air": item.air,
        "status": "Нет данных" if PILOT_MODE and not snapshot.get("counts", {}).get("temp") else item.status,
        "tone": "warn" if PILOT_MODE and not snapshot.get("counts", {}).get("temp") else item.tone,
        "sensor_count": snapshot.get("counts", {}).get("temp", 0),
        "temp_min": snapshot.get("minimums", {}).get("temp"),
        "temp_max": snapshot.get("maximums", {}).get("temp"),
        "temp_spread": round(snapshot["maximums"]["temp"] - snapshot["minimums"]["temp"], 1) if snapshot.get("counts", {}).get("temp", 0) else None,
    }


def serialize_device(item: Device, last_seen: datetime | None = None) -> dict:
    return {
        "id": item.id,
        "name": item.name,
        "type": item.device_type,
        "status": item.status,
        "tone": item.tone,
        "temperature": round(item.temperature, 1) if not PILOT_MODE or (last_seen and (datetime.utcnow() - last_seen).total_seconds() <= 90) else None,
        "signal": None if PILOT_MODE and item.name == "Training DHT11" else item.signal,
        "zone": item.zone.name if item.zone else "Без зоны",
        "zone_id": item.zone_id,
        "last_seen": last_seen.isoformat() if last_seen else None,
        "last_seen_label": format_last_seen(last_seen),
    }


def format_last_seen(last_seen: datetime | None) -> str:
    if not last_seen:
        return "Данных ещё нет"
    seconds = max(0, int((datetime.utcnow() - last_seen).total_seconds()))
    if seconds < 10:
        return "Только что"
    if seconds < 60:
        return f"{seconds} сек. назад"
    if seconds < 3600:
        return f"{seconds // 60} мин. назад"
    return last_seen.strftime("%d.%m.%Y · %H:%M")


def latest_device_readings(db: Session, farm_id: int) -> dict[str, TelemetryReading]:
    readings = db.scalars(
        select(TelemetryReading)
        .where(TelemetryReading.farm_id == farm_id, TelemetryReading.device_name.is_not(None))
        .order_by(TelemetryReading.created_at.desc())
        .limit(1000)
    ).all()
    latest = {}
    for reading in readings:
        latest.setdefault(reading.device_name, reading)
    return latest


def refresh_device_statuses(db: Session, farm_id: int, create_events: bool = True) -> dict[str, TelemetryReading]:
    latest = latest_device_readings(db, farm_id)
    devices = db.scalars(select(Device).where(Device.farm_id == farm_id)).all()
    changed = False
    for device in devices:
        reading = latest.get(device.name)
        age = (datetime.utcnow() - reading.created_at).total_seconds() if reading else None
        if age is None or age > 90:
            status, tone = "Офлайн", "danger"
        elif age > 30 or (device.name != "Training DHT11" and device.signal < 75):
            status, tone = "Контроль", "warn"
        else:
            status, tone = "Онлайн", "good"
        if device.status != status:
            previous = device.status
            device.status, device.tone = status, tone
            changed = True
            if create_events:
                severity = "success" if status == "Онлайн" else "warning"
                db.add(FarmEvent(
                    farm_id=farm_id,
                    title=f"{device.name}: {status}",
                    description=f"Состояние изменилось: {previous} → {status}. Последний сигнал: {format_last_seen(reading.created_at if reading else None)}.",
                    severity=severity,
                ))
        else:
            device.tone = tone
    if changed:
        db.commit()
    return latest


ZONE_CODES = ("temp", "humidity", "co2")


def get_zone_snapshot(db: Session, zone: Zone, override_device: str | None = None, override_code: str | None = None, override_value: float | None = None) -> dict:
    """Aggregate one fresh value per reporting device, preventing last-packet flicker."""
    device_names = db.scalars(select(Device.name).where(Device.zone_id == zone.id)).all()
    values = {code: {} for code in ZONE_CODES}
    if device_names:
        cutoff = datetime.utcnow() - timedelta(seconds=90)
        readings = db.scalars(
            select(TelemetryReading)
            .where(
                TelemetryReading.farm_id == zone.farm_id,
                TelemetryReading.device_name.in_(device_names),
                TelemetryReading.code.in_(ZONE_CODES),
                TelemetryReading.created_at >= cutoff,
            )
            .order_by(TelemetryReading.created_at.desc())
            .limit(500)
        ).all()
        for reading in readings:
            values[reading.code].setdefault(reading.device_name, reading.value)
    if override_device and override_code in values and override_value is not None:
        values[override_code][override_device] = override_value

    result = {
        "temp": None if PILOT_MODE else zone.temp,
        "humidity": None if PILOT_MODE else zone.humidity,
        "co2": None,
        "counts": {},
        "minimums": {},
        "maximums": {},
    }
    for code, device_values in values.items():
        samples = list(device_values.values())
        result["counts"][code] = len(samples)
        if samples:
            result[code] = round(float(median(samples)), 1)
            result["minimums"][code] = round(min(samples), 1)
            result["maximums"][code] = round(max(samples), 1)
    return result


def get_farm_snapshot(db: Session, zones: list[Zone]) -> tuple[dict[int, dict], dict[str, float]]:
    """Single source of truth for dashboard cards and room rows."""
    zone_snapshots = {zone.id: get_zone_snapshot(db, zone) for zone in zones}
    farm_values = {}
    for code in ZONE_CODES:
        values = [snapshot[code] for snapshot in zone_snapshots.values() if snapshot.get(code) is not None]
        if values:
            farm_values[code] = round(sum(values) / len(values), 1)
    return zone_snapshots, farm_values


def aggregate_zone_history(readings: list[TelemetryReading]) -> dict:
    buckets = {code: {} for code in ZONE_CODES}
    for reading in readings:
        if reading.code not in buckets:
            continue
        bucket = reading.created_at.replace(second=(reading.created_at.second // 10) * 10, microsecond=0)
        buckets[reading.code].setdefault(bucket, {})[reading.device_name or "unknown"] = reading.value
    history = {code: [] for code in ZONE_CODES}
    for code, code_buckets in buckets.items():
        for timestamp in sorted(code_buckets)[-24:]:
            samples = list(code_buckets[timestamp].values())
            history[code].append({"value": round(float(median(samples)), 1), "time": timestamp.strftime("%H:%M:%S")})
    return history


def serialize_event(item: FarmEvent) -> dict:
    return {
        "id": item.id,
        "time": item.created_at.strftime("%H:%M"),
        "title": item.title,
        "description": item.description,
        "severity": item.severity,
        "created_at": item.created_at.isoformat(),
    }


def farm_settings(farm: Farm) -> dict:
    return {
        "name": farm.name,
        "region": farm.region,
        "timezone": farm.timezone,
        "refresh_seconds": farm.refresh_seconds,
        "critical_alerts": farm.critical_alerts,
        "temp_threshold": farm.temp_threshold,
    }


def organization_for_farm(db: Session, farm_id: int) -> Organization | None:
    return db.scalar(
        select(Organization)
        .join(OrganizationFarm, OrganizationFarm.organization_id == Organization.id)
        .where(OrganizationFarm.farm_id == farm_id)
    )


def current_actor(db: Session, organization_id: int) -> tuple[AppUser | None, OrganizationMembership | None]:
    membership = db.scalar(
        select(OrganizationMembership)
        .where(OrganizationMembership.organization_id == organization_id)
        .order_by(OrganizationMembership.id)
        .limit(1)
    )
    user = db.get(AppUser, membership.user_id) if membership else None
    return user, membership


def add_audit(db: Session, organization_id: int, farm_id: int | None, action: str, entity_type: str, entity_id: str | None, details: str, actor_user_id: int | None = None) -> None:
    actor, _ = current_actor(db, organization_id)
    db.add(AuditLog(
        organization_id=organization_id,
        farm_id=farm_id,
        actor_user_id=actor_user_id or (actor.id if actor else None),
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
    ))


def platform_context(db: Session, farm: Farm, authenticated_user: AppUser | None = None, authenticated_membership: OrganizationMembership | None = None) -> dict:
    organization = organization_for_farm(db, farm.id)
    if not organization:
        return {"configured": False}
    subscription = db.scalar(select(Subscription).where(Subscription.organization_id == organization.id))
    entitlements = {
        item.feature_code: item.enabled
        for item in db.scalars(select(FeatureEntitlement).where(FeatureEntitlement.organization_id == organization.id)).all()
    }
    module_configs = {
        item.feature_code: item
        for item in db.scalars(select(FarmModuleConfig).where(FarmModuleConfig.farm_id == farm.id)).all()
    }
    modules = []
    for item in FEATURE_CATALOG:
        config = module_configs.get(item["code"])
        included = bool(entitlements.get(item["code"], False))
        modules.append({**item, "included": included, "enabled": bool(config.enabled) if config and included else False})

    memberships = db.scalars(
        select(OrganizationMembership)
        .where(OrganizationMembership.organization_id == organization.id)
        .order_by(OrganizationMembership.id)
    ).all()
    team = []
    for membership in memberships:
        user = db.get(AppUser, membership.user_id)
        if user:
            team.append({"id": user.id, "membership_id": membership.id, "name": user.full_name, "email": user.email, "role": membership.role, "active": user.is_active})

    actor, actor_membership = (authenticated_user, authenticated_membership) if authenticated_user and authenticated_membership else current_actor(db, organization.id)
    configs = db.scalars(select(FarmMetricConfig).where(FarmMetricConfig.farm_id == farm.id).order_by(FarmMetricConfig.id)).all()
    audit_items = db.scalars(select(AuditLog).where(AuditLog.organization_id == organization.id).order_by(AuditLog.created_at.desc()).limit(12)).all()
    users = {item.id: item for item in db.scalars(select(AppUser).where(AppUser.id.in_([log.actor_user_id for log in audit_items if log.actor_user_id]))).all()} if audit_items else {}
    farms = []
    farm_links = db.scalars(select(OrganizationFarm).where(OrganizationFarm.organization_id == organization.id)).all()
    for link in farm_links:
        linked_farm = db.get(Farm, link.farm_id)
        if linked_farm:
            farms.append({"id": linked_farm.id, "name": linked_farm.name, "region": linked_farm.region, "active": linked_farm.id == farm.id})
    invitations = db.scalars(select(OrganizationInvitation).where(OrganizationInvitation.organization_id == organization.id, OrganizationInvitation.accepted_at.is_(None)).order_by(OrganizationInvitation.created_at.desc())).all()

    plan = next((item for item in PLAN_CATALOG if item["code"] == (subscription.plan_code if subscription else "basic")), PLAN_CATALOG[0])
    equipment_tasks = db.scalars(select(EquipmentTask).where(EquipmentTask.farm_id == farm.id).order_by(EquipmentTask.due_at)).all()
    module_actions = db.scalars(select(ModuleAction).where(ModuleAction.farm_id == farm.id).order_by(ModuleAction.created_at.desc()).limit(20)).all()
    presence_events = db.scalars(select(StaffPresence).where(StaffPresence.farm_id == farm.id).order_by(StaffPresence.created_at.desc()).limit(30)).all()
    latest_presence = {}
    for event in presence_events:
        latest_presence.setdefault(event.badge_id, event)
    present = [item for item in latest_presence.values() if item.event_type == "check_in"]
    sms_recipients = db.scalars(select(SmsRecipient).where(SmsRecipient.organization_id == organization.id).order_by(SmsRecipient.id)).all()
    identities = db.scalars(
        select(DeviceIdentity)
        .join(Device, DeviceIdentity.device_id == Device.id)
        .where(Device.farm_id == farm.id)
        .order_by(DeviceIdentity.id)
    ).all()
    registry = []
    now = datetime.utcnow()
    for identity in identities:
        device = db.get(Device, identity.device_id)
        age_seconds = (now - identity.last_seen_at).total_seconds() if identity.last_seen_at else None
        status = "Онлайн" if age_seconds is not None and age_seconds <= 90 else "Нет свежих данных" if age_seconds is not None and age_seconds <= 900 else "Не подключён"
        last_seen_label = "Ещё не выходил на связь" if age_seconds is None else "только что" if age_seconds < 60 else f"{int(age_seconds // 60)} мин назад"
        registry.append({
            "id": identity.id,
            "device_id": device.id,
            "device_name": device.name,
            "zone": device.zone.name if device.zone else "Без зоны",
            "hardware_id": identity.hardware_id,
            "protocol": identity.protocol_version,
            "firmware": identity.firmware_version,
            "key_version": identity.key_version,
            "enabled": identity.enabled,
            "status": status,
            "tone": "good" if status == "Онлайн" else "warn",
            "last_seen": last_seen_label,
            "rssi": identity.last_rssi,
            "channels": [{
                "id": channel.id,
                "code": channel.code,
                "unit": channel.unit,
                "sensor_model": channel.sensor_model,
                "enabled": channel.enabled,
                "calibration_offset": channel.calibration_offset,
                "calibration_scale": channel.calibration_scale,
                "last_value": channel.last_value,
                "quality": channel.last_quality,
            } for channel in identity.channels],
        })
    module_data = {
        "equipment": {
            "online": len([item for item in db.scalars(select(Device).where(Device.farm_id == farm.id)).all() if item.status == "Онлайн"]),
            "provisioned": len(identities),
            "registry": registry,
            "tasks": [{"id": item.id, "title": item.title, "status": item.status, "due_at": item.due_at.isoformat() if item.due_at else None, "assigned_to": item.assigned_to, "device_id": item.device_id} for item in equipment_tasks],
        },
        "ventilation": {
            "mode": next((item.value for item in module_actions if item.module_code == "ventilation_control" and item.action == "set_mode"), "automatic"),
            "fan_speed": next((item.value for item in module_actions if item.module_code == "ventilation_control" and item.action == "fan_speed"), "65"),
            "commands": [{"id": item.id, "action": item.action, "value": item.value, "status": item.status, "time": item.created_at.strftime("%H:%M")} for item in module_actions if item.module_code == "ventilation_control"][:10],
        },
        "staff": {
            "present": [{"name": item.employee_name, "badge_id": item.badge_id, "location": item.location, "since": item.created_at.strftime("%H:%M")} for item in present],
            "events": [{"id": item.id, "name": item.employee_name, "event_type": item.event_type, "location": item.location, "time": item.created_at.strftime("%H:%M")} for item in presence_events[:12]],
        },
        "sms": {
            "provider_connected": False,
            "recipients": [{"id": item.id, "name": item.name, "phone": item.phone, "enabled": item.enabled, "minimum_severity": item.minimum_severity} for item in sms_recipients],
            "queued": len([item for item in module_actions if item.module_code == "sms_alerts" and item.status == "queued"]),
        },
    }
    return {
        "configured": True,
        "organization": {"id": organization.id, "name": organization.name, "slug": organization.slug},
        "farm_id": farm.id,
        "farms": farms,
        "current_user": {"id": actor.id, "name": actor.full_name, "email": actor.email, "role": actor_membership.role} if actor and actor_membership else None,
        "subscription": {
            "plan_code": plan["code"], "plan_name": plan["name"], "price": plan["price"],
            "status": subscription.status if subscription else "inactive",
            "period_end": subscription.current_period_end.isoformat() if subscription and subscription.current_period_end else None,
        },
        "plans": PLAN_CATALOG,
        "modules": modules,
        "team": team,
        "invitations": [{"id": item.id, "email": item.email, "role": item.role, "expires_at": item.expires_at.isoformat()} for item in invitations if item.expires_at > datetime.utcnow()],
        "metric_configs": [{"code": item.code, "label": item.label, "unit": item.unit, "enabled": item.enabled, "warning_min": item.warning_min, "warning_max": item.warning_max} for item in configs],
        "audit": [{"id": item.id, "action": item.action, "details": item.details, "actor": users[item.actor_user_id].full_name if item.actor_user_id in users else "Система", "time": item.created_at.strftime("%d.%m · %H:%M")} for item in audit_items],
        "module_data": module_data,
    }


async def broadcast(payload: dict) -> None:
    dead = []
    farm_id = payload.get("farm_id")
    for socket, socket_farm_id in list(websocket_clients.items()):
        if farm_id is not None and socket_farm_id != farm_id:
            continue
        try:
            await socket.send_json(payload)
        except Exception:
            dead.append(socket)
    for socket in dead:
        websocket_clients.pop(socket, None)


def process_telemetry(
    payload: TelemetryIn,
    db: Session,
    source: str = "api",
    farm_override: Farm | None = None,
    device_override: Device | None = None,
    commit: bool = True,
) -> dict:
    if payload.code not in {"temp", "humidity", "co2", "fan_current"}:
        raise HTTPException(status_code=422, detail="Unsupported telemetry metric")
    if PILOT_MODE and source not in {"api", "esp32-mqtt-v1", "device-api-v1", "mqtt"}:
        raise HTTPException(status_code=422, detail="Demonstration telemetry disabled in pilot")
    farm = farm_override or db.scalar(select(Farm).order_by(Farm.id).limit(1))
    if not farm:
        raise HTTPException(status_code=404, detail="Farm not found")

    metric = db.scalar(select(Metric).where(Metric.farm_id == farm.id, Metric.code == payload.code))

    device = None
    zone = None
    previous_zone_tone = None
    previous_device_status = None
    if device_override:
        if device_override.farm_id != farm.id:
            raise HTTPException(status_code=400, detail="Device and farm do not match")
        device = device_override
    elif payload.device_name:
        device = db.scalar(select(Device).where(Device.farm_id == farm.id, Device.name == payload.device_name))
    if PILOT_MODE and not device:
        raise HTTPException(status_code=422, detail="Pilot requires a registered device")
    if device:
        previous_device_status = device.status
        zone = device.zone
        device.status = "Контроль" if (payload.signal is not None and payload.signal < 75) else "Онлайн"
        device.tone = "warn" if device.status == "Контроль" else "good"
        if payload.code == "temp":
            device.temperature = payload.value
        if payload.signal is not None:
            device.signal = payload.signal
        if previous_device_status == "Офлайн" and device.status == "Онлайн":
            db.add(FarmEvent(farm_id=farm.id, title=f"{device.name}: связь восстановлена", description=f"Устройство снова передаёт телеметрию. Качество связи {device.signal}%.", severity="success"))

    # Update the room row linked to the reporting device.
    if zone:
        previous_zone_tone = zone.tone
        snapshot = get_zone_snapshot(db, zone, payload.device_name, payload.code, payload.value)
        zone.temp = snapshot["temp"] if snapshot["temp"] is not None else zone.temp
        zone.humidity = snapshot["humidity"] if snapshot["humidity"] is not None else zone.humidity
        co2 = snapshot["co2"]
        zone_air_state[(farm.id, zone.id)] = {code: snapshot[code] for code in ("co2",) if snapshot[code] is not None}
        temp_spread = snapshot["maximums"].get("temp", zone.temp) - snapshot["minimums"].get("temp", zone.temp)
        divergence_warning = snapshot["counts"].get("temp", 0) > 1 and temp_spread >= 2.0
        divergence_key = (farm.id, zone.id)
        previous_divergence = zone_divergence_state.get(divergence_key, False)
        zone_divergence_state[divergence_key] = divergence_warning
        if divergence_warning != previous_divergence and farm.critical_alerts:
            db.add(FarmEvent(
                farm_id=farm.id,
                title=(f"Расхождение датчиков: {zone.name}" if divergence_warning else f"Датчики согласованы: {zone.name}"),
                description=(f"Разница температур достигла {temp_spread:.1f}°C. Проверьте размещение и калибровку датчиков." if divergence_warning else "Разница между источниками температуры снова в допустимых пределах."),
                severity="warning" if divergence_warning else "success",
            ))

        if co2 is not None and co2 >= 1800:
            zone.air = "Плохо"
        elif co2 is not None and co2 >= 1200:
            zone.air = "Средне"
        else:
            zone.air = "Нет данных" if PILOT_MODE and co2 is None else "Хорошо"

        zone_warning = (
            (snapshot["temp"] is not None and zone.temp >= farm.temp_threshold)
            or (snapshot["humidity"] is not None and zone.humidity < 40)
            or (snapshot["humidity"] is not None and zone.humidity > 80)
            or (co2 is not None and co2 >= 1200)
            or divergence_warning
        )
        zone.status = "Внимание" if zone_warning else "Норма"
        zone.tone = "warn" if zone_warning else "good"

        if previous_zone_tone != zone.tone and farm.critical_alerts:
            if zone.tone == "warn":
                deviations = []
                if zone.temp >= farm.temp_threshold:
                    deviations.append(f"температура {zone.temp:.1f}°C (порог {farm.temp_threshold:g}°C)")
                if snapshot["humidity"] is not None and zone.humidity < 40:
                    deviations.append(f"влажность {zone.humidity:.0f}% (минимум 40%)")
                if snapshot["humidity"] is not None and zone.humidity > 80:
                    deviations.append(f"влажность {zone.humidity:.0f}% (максимум 80%)")
                if co2 is not None and co2 >= 1200:
                    deviations.append(f"CO₂ {co2:g} ppm (порог 1200 ppm)")
                if divergence_warning:
                    deviations.append(f"разница датчиков {temp_spread:.1f}°C (порог 2°C)")
                db.add(FarmEvent(
                    farm_id=farm.id,
                    title=f"Внимание: {zone.name}",
                    description="Отклонение: " + "; ".join(deviations) + ".",
                    severity="warning",
                ))
            elif previous_zone_tone == "warn":
                db.add(FarmEvent(
                    farm_id=farm.id,
                    title=f"Зона нормализована: {zone.name}",
                    description=f"Показатели снова в норме. Температура {zone.temp:.1f}°C, влажность {zone.humidity:.0f}%.",
                    severity="success",
                ))

    # Summary cards show farm-wide live values rather than a hard-coded reading.
    zones = db.scalars(select(Zone).where(Zone.farm_id == farm.id).order_by(Zone.id)).all()
    if metric and payload.code == "temp" and zones:
        metric.value = sum(item.temp for item in zones) / len(zones)
    elif metric and payload.code == "humidity" and zones:
        metric.value = sum(item.humidity for item in zones) / len(zones)
    elif metric and payload.code in {"co2"}:
        values = [state[payload.code] for (farm_id, _), state in zone_air_state.items() if farm_id == farm.id and payload.code in state]
        metric.value = sum(values) / len(values) if values else payload.value
    elif metric:
        metric.value = payload.value

    if metric and payload.unit:
        metric.unit = payload.unit
    if metric:
        metric.updated_at = datetime.utcnow()

    if metric and payload.code == "temp":
        metric.status = "Внимание" if any(item.temp >= farm.temp_threshold for item in zones) else "Норма"
        metric.tone = "warn" if metric.status == "Внимание" else "good"
    elif metric and payload.code == "co2":
        any_co2_warning = any(
            state.get("co2", 0) >= 1200
            for (farm_id, _), state in zone_air_state.items()
            if farm_id == farm.id
        )
        metric.status = "Внимание" if any_co2_warning else "Норма"
        metric.tone = "warn" if any_co2_warning else "good"
    elif metric and payload.code == "humidity":
        humidity_warning = any(item.humidity < 40 or item.humidity > 80 for item in zones)
        metric.status = "Внимание" if humidity_warning else "Норма"
        metric.tone = "warn" if humidity_warning else "good"

    db.add(TelemetryReading(
        farm_id=farm.id,
        code=payload.code,
        value=payload.value,
        unit=payload.unit or (metric.unit if metric else ""),
        device_name=payload.device_name,
        signal=payload.signal,
        source=source,
    ))

    if commit:
        db.commit()
        if metric:
            db.refresh(metric)
    else:
        db.flush()
    return {
        "farm_id": farm.id,
        "metric": serialize_metric(metric) if metric else None,
        "zone": serialize_zone(zone, snapshot) if zone else None,
        "device": serialize_device(device, datetime.utcnow()) if device else None,
    }


def process_signed_device_envelope(
    envelope: SignedDeviceEnvelope,
    db: Session,
    source: str = "device-api-v1",
    mqtt_topic: str | None = None,
) -> dict:
    try:
        body_bytes = decode_device_body(envelope.body)
        payload = DevicePayloadV1.model_validate(json.loads(body_bytes.decode("utf-8")))
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid device packet body") from exc

    identity = db.scalar(select(DeviceIdentity).where(DeviceIdentity.hardware_id == payload.device_id))
    if not identity or not identity.enabled:
        raise HTTPException(status_code=403, detail="Device is not provisioned or is disabled")
    device = db.get(Device, identity.device_id)
    farm = db.get(Farm, device.farm_id) if device else None
    organization = organization_for_farm(db, farm.id) if farm else None
    if not device or not farm or not organization:
        raise HTTPException(status_code=403, detail="Device has no active farm assignment")

    device_key = derive_device_key(identity.hardware_id, identity.key_version)
    if identity.key_fingerprint != device_key_fingerprint(device_key):
        raise HTTPException(status_code=500, detail="Device key configuration mismatch")
    if not verify_device_signature(envelope.body, envelope.signature, device_key):
        raise HTTPException(status_code=401, detail="Invalid device packet signature")

    expected_topic = f"specagro/v1/{organization.slug}/{farm.id}/{identity.hardware_id}/telemetry"
    if mqtt_topic and mqtt_topic != expected_topic:
        raise HTTPException(status_code=403, detail="MQTT topic does not match device assignment")

    existing = db.scalar(select(TelemetryPacket).where(
        TelemetryPacket.device_identity_id == identity.id,
        TelemetryPacket.boot_id == payload.boot_id,
        TelemetryPacket.sequence == payload.sequence,
    ))
    if existing:
        return {
            "accepted": True,
            "duplicate": True,
            "farm_id": farm.id,
            "device_id": identity.hardware_id,
            "sequence": payload.sequence,
            "accepted_metrics": [],
            "rejected_metrics": [],
        }

    now = datetime.utcnow()
    sent_at = payload.sent_at
    if sent_at and sent_at.tzinfo:
        sent_at = sent_at.astimezone(timezone.utc).replace(tzinfo=None)
    clock_status = "missing" if sent_at is None else "synced" if abs((now - sent_at).total_seconds()) <= 600 else "drift"
    signal = payload.diagnostics.signal
    if signal is None and payload.diagnostics.wifi_rssi is not None:
        signal = max(0, min(100, 2 * (payload.diagnostics.wifi_rssi + 100)))

    db.add(TelemetryPacket(
        device_identity_id=identity.id,
        farm_id=farm.id,
        boot_id=payload.boot_id,
        sequence=payload.sequence,
        sent_at=sent_at,
        protocol_version=payload.protocol,
        firmware_version=payload.firmware,
        payload_hash=hashlib.sha256(body_bytes).hexdigest(),
        clock_status=clock_status,
        metric_count=len(payload.metrics),
    ))
    identity.protocol_version = payload.protocol
    identity.firmware_version = payload.firmware
    identity.last_boot_id = payload.boot_id
    identity.last_sequence = payload.sequence
    identity.last_seen_at = now
    identity.last_rssi = payload.diagnostics.wifi_rssi
    db.flush()

    channels = {item.code: item for item in identity.channels}
    accepted_metrics = []
    rejected_metrics = []
    updates = []
    for item in payload.metrics:
        channel = channels.get(item.code)
        if not channel:
            rejected_metrics.append({"code": item.code, "reason": "channel_not_configured"})
            continue
        calibrated_value = item.value * channel.calibration_scale + channel.calibration_offset
        channel.last_value = calibrated_value
        channel.last_quality = item.quality
        channel.updated_at = now
        if not channel.enabled:
            rejected_metrics.append({"code": item.code, "reason": "channel_disabled"})
            continue
        if item.quality == "bad":
            rejected_metrics.append({"code": item.code, "reason": "bad_quality"})
            continue
        accepted_metrics.append(item.code)
        if item.code in {"temp", "humidity", "co2", "fan_current"}:
            updates.append(process_telemetry(
                TelemetryIn(
                    code=item.code,
                    value=calibrated_value,
                    unit=item.unit or channel.unit,
                    device_name=device.name,
                    signal=signal,
                ),
                db,
                source=source,
                farm_override=farm,
                device_override=device,
                commit=False,
            ))

    db.commit()
    latest_update = updates[-1] if updates else {"farm_id": farm.id, "metric": None, "zone": None, "device": serialize_device(device, now)}
    return {
        "accepted": True,
        "duplicate": False,
        "device_id": identity.hardware_id,
        "sequence": payload.sequence,
        "clock_status": clock_status,
        "accepted_metrics": accepted_metrics,
        "rejected_metrics": rejected_metrics,
        **latest_update,
    }


def start_mqtt(loop: asyncio.AbstractEventLoop):
    host = os.getenv("MQTT_HOST", "mqtt")
    port = int(os.getenv("MQTT_PORT", "1883"))
    topic = os.getenv("MQTT_TOPIC", "specagro/farm-01/telemetry/#")
    device_topic = os.getenv("MQTT_TOPIC_V11", "specagro/v1/#")

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="specagrosignal-backend")
    client.enable_logger()

    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            client.subscribe([(topic, 0), (device_topic, 1)])

    def on_message(client, userdata, message):
        try:
            raw = json.loads(message.payload.decode("utf-8"))
            updates = []
            with SessionLocal() as db:
                if isinstance(raw, dict) and "body" in raw and "signature" in raw:
                    update = process_signed_device_envelope(
                        SignedDeviceEnvelope.model_validate(raw),
                        db,
                        source="esp32-mqtt-v1",
                        mqtt_topic=message.topic,
                    )
                else:
                    payload = TelemetryIn.model_validate(raw)
                    update = process_telemetry(payload, db, source="mqtt")
                    if os.getenv("DIGISTAR_DEMO_ENABLED", "false").lower() == "true":
                        demo_farm = db.get(Farm, 3610)
                        if demo_farm and demo_farm.id != update.get("farm_id"):
                            updates.append(process_telemetry(payload, db, source="mqtt-demo", farm_override=demo_farm))
                updates.insert(0, update)
            for item in updates:
                asyncio.run_coroutine_threadsafe(
                    broadcast({"type": "telemetry", **item, "topic": message.topic}),
                    loop,
                )
        except Exception as exc:
            print(f"MQTT message error: {exc}")

    client.on_connect = on_connect
    client.on_message = on_message
    try:
        client.connect_async(host, port, keepalive=30)
        client.loop_start()
        return client
    except Exception as exc:
        print(f"MQTT start error: {exc}")
        return None


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Docker Desktop can restart dependent containers while PostgreSQL is still
    # recovering. Retry startup without changing or deleting existing data.
    for attempt in range(30):
        try:
            Base.metadata.create_all(bind=engine)
            break
        except Exception:
            if attempt == 29:
                raise
            await asyncio.sleep(2)
    with SessionLocal() as db:
        if not PILOT_MODE:
            seed_database(db)
            seed_platform(db)
        if PILOT_MODE:
            from .pilot import seed_pilot
            seed_pilot(db)
        else:
            feeding.seed_demo(db)
    loop = asyncio.get_running_loop()
    mqtt_client = start_mqtt(loop)
    app.state.mqtt_client = mqtt_client
    feeding_client = feeding.start(app, loop, broadcast)
    feeding_watchdog = asyncio.create_task(feeding.watchdog())
    async def device_watchdog():
        while True:
            await asyncio.sleep(15)
            try:
                with SessionLocal() as watchdog_db:
                    for watchdog_farm in watchdog_db.scalars(select(Farm).order_by(Farm.id)).all():
                        refresh_device_statuses(watchdog_db, watchdog_farm.id)
            except Exception as exc:
                print(f"Device watchdog error: {exc}")
    watchdog_task = asyncio.create_task(device_watchdog())
    yield
    watchdog_task.cancel()
    feeding_watchdog.cancel()
    feeding_client.disconnect()
    feeding_client.loop_stop()
    if mqtt_client:
        mqtt_client.loop_stop()
        mqtt_client.disconnect()


app = FastAPI(
    title="СпецАгроСигнал API",
    version="0.16.0",
    description="ESP32 monitoring plus receive-only Tulip / Digi-Star feeding telemetry",
    lifespan=lifespan,
)
feeding.install(app, get_auth_context, require_roles)

origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/v1/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok", "mqtt": "configured", "device_protocol": "specagro.telemetry.v1", "service": "specagrosignal-api"}


@app.post("/api/v1/auth/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(AppUser).where(AppUser.email == payload.email.strip().lower()))
    credential = db.scalar(select(UserCredential).where(UserCredential.user_id == user.id)) if user else None
    if not user or not credential or not verify_password(payload.password, credential.password_hash):
        raise HTTPException(status_code=401, detail="Неверная электронная почта или пароль")
    membership = db.scalar(select(OrganizationMembership).where(OrganizationMembership.user_id == user.id).order_by(OrganizationMembership.id).limit(1))
    if not membership or not user.is_active:
        raise HTTPException(status_code=403, detail="Пользователь не имеет доступа к организации")
    token = create_access_token(user.id, membership.organization_id)
    farm_link = db.scalar(select(OrganizationFarm).where(OrganizationFarm.organization_id == membership.organization_id).order_by(OrganizationFarm.id).limit(1))
    farm = db.get(Farm, farm_link.farm_id) if farm_link else None
    return {
        "access_token": token,
        "token_type": "bearer",
        "must_change_password": credential.must_change_password,
        "platform": platform_context(db, farm, user, membership) if farm else None,
    }


@app.get("/api/v1/auth/me")
def auth_me(context: dict = Depends(get_auth_context), db: Session = Depends(get_db)):
    return platform_context(db, context["farm"], context["user"], context["membership"])


@app.post("/api/v1/auth/accept-invitation")
def accept_invitation(payload: InvitationAccept, db: Session = Depends(get_db)):
    invitation = db.scalar(select(OrganizationInvitation).where(OrganizationInvitation.token_hash == token_digest(payload.token)))
    if not invitation or invitation.accepted_at or invitation.expires_at <= datetime.utcnow():
        raise HTTPException(status_code=400, detail="Приглашение недействительно или истекло")
    user = db.scalar(select(AppUser).where(AppUser.email == invitation.email))
    if not user:
        user = AppUser(email=invitation.email, full_name=payload.full_name.strip())
        db.add(user)
        db.flush()
    if db.scalar(select(OrganizationMembership).where(OrganizationMembership.organization_id == invitation.organization_id, OrganizationMembership.user_id == user.id)):
        raise HTTPException(status_code=409, detail="Пользователь уже состоит в организации")
    db.add(OrganizationMembership(organization_id=invitation.organization_id, user_id=user.id, role=invitation.role))
    credential = db.scalar(select(UserCredential).where(UserCredential.user_id == user.id))
    if credential:
        credential.password_hash = hash_password(payload.password)
        credential.must_change_password = False
    else:
        db.add(UserCredential(user_id=user.id, password_hash=hash_password(payload.password), must_change_password=False))
    invitation.accepted_at = datetime.utcnow()
    farm_link = db.scalar(select(OrganizationFarm).where(OrganizationFarm.organization_id == invitation.organization_id).order_by(OrganizationFarm.id).limit(1))
    add_audit(db, invitation.organization_id, farm_link.farm_id if farm_link else None, "invitation_accepted", "user", str(user.id), f"{user.full_name} принял приглашение.", user.id)
    db.commit()
    return {"access_token": create_access_token(user.id, invitation.organization_id), "token_type": "bearer"}


@app.get("/api/v1/dashboard")
def dashboard(context: dict = Depends(get_auth_context), db: Session = Depends(get_db)):
    farm = context["farm"]

    metrics = db.scalars(select(Metric).where(Metric.farm_id == farm.id).order_by(Metric.id)).all()
    zones = db.scalars(select(Zone).where(Zone.farm_id == farm.id).order_by(Zone.id)).all()
    zone_snapshots, farm_snapshot = get_farm_snapshot(db, zones)
    latest_by_device = refresh_device_statuses(db, farm.id)
    devices = db.scalars(select(Device).where(Device.farm_id == farm.id).order_by(Device.id)).all()
    events = db.scalars(select(FarmEvent).where(FarmEvent.farm_id == farm.id).order_by(FarmEvent.created_at.desc()).limit(20)).all()

    live_temp = db.scalars(
        select(TelemetryReading)
        .where(TelemetryReading.farm_id == farm.id, TelemetryReading.code == "temp")
        .order_by(TelemetryReading.created_at.desc())
        .limit(400)
    ).all()
    if len(live_temp) >= 2:
        trend_values = [point["value"] for point in aggregate_zone_history(live_temp)["temp"]]
    else:
        trend = db.scalars(select(TrendPoint).where(TrendPoint.farm_id == farm.id, TrendPoint.series == "temperature").order_by(TrendPoint.position)).all()
        trend_values = [item.value for item in trend]

    if PILOT_MODE and len(live_temp) < 2:
        trend_values = []

    comfort = db.scalars(select(TrendPoint).where(TrendPoint.farm_id == farm.id, TrendPoint.series == "comfort").order_by(TrendPoint.position)).all()

    return {
        "farm": farm_settings(farm),
        "data_mode": "pilot-real-only" if PILOT_MODE else "demo",
        "metrics": [({**serialize_metric(item), "value": "—", "status": "Нет данных", "tone": "warn", "delta": "Ожидается реальный датчик"} if PILOT_MODE and item.code not in farm_snapshot else serialize_metric(item, farm_snapshot.get(item.code), "Реальные датчики" if PILOT_MODE else f"Среднее по {len(zones)} зонам")) for item in metrics],
        "zones": [serialize_zone(item, zone_snapshots[item.id]) for item in zones],
        "devices": [serialize_device(item, latest_by_device.get(item.name).created_at if latest_by_device.get(item.name) else None) for item in devices],
        "events": [serialize_event(item) for item in events],
        "trend": trend_values,
        "comfort_trend": [] if PILOT_MODE else [item.value for item in comfort],
        "analytics": {
            "comfort_index": None if PILOT_MODE else 87,
            "observation": "Телеметрия поступает через MQTT. При превышении заданных порогов система автоматически создаёт событие.",
        },
        "platform": platform_context(db, farm, context["user"], context["membership"]),
        "updated_at": datetime.now().isoformat(),
    }


@app.get("/api/v1/zones/{zone_id}")
def zone_details(zone_id: int, context: dict = Depends(get_auth_context), db: Session = Depends(get_db)):
    zone = db.scalar(select(Zone).where(Zone.id == zone_id))
    if not zone or zone.farm_id != context["farm"].id:
        raise HTTPException(status_code=404, detail="Zone not found")

    devices = db.scalars(select(Device).where(Device.zone_id == zone.id).order_by(Device.id)).all()
    device_names = [item.name for item in devices]
    readings = []
    if device_names:
        readings = db.scalars(
            select(TelemetryReading)
            .where(TelemetryReading.farm_id == zone.farm_id, TelemetryReading.device_name.in_(device_names))
            .order_by(TelemetryReading.created_at.desc())
            .limit(400)
        ).all()

    history = aggregate_zone_history(readings)
    snapshot = get_zone_snapshot(db, zone)
    current = {code: snapshot[code] for code in ZONE_CODES}

    # A new installation has no live history yet, so return deterministic demo
    # curves until the simulator has populated PostgreSQL.
    bases = {"temp": snapshot["temp"] or 0, "humidity": snapshot["humidity"] or 0, "co2": current["co2"] or 780}
    amplitudes = {"temp": 0.8, "humidity": 3.0, "co2": 90}
    for code, points in history.items():
        if len(points) < 2 and not PILOT_MODE:
            points.extend([
                {"value": round(bases[code] + amplitudes[code] * ((i % 6) - 2.5) / 3, 1), "time": f"{i:02d}:00"}
                for i in range(24)
            ])

    name_prefix = zone.name.split(" · ")[0]
    events = db.scalars(
        select(FarmEvent)
        .where(FarmEvent.farm_id == zone.farm_id, or_(FarmEvent.title.contains(zone.name), FarmEvent.title.contains(name_prefix), FarmEvent.description.contains(zone.name), FarmEvent.description.contains(name_prefix)))
        .order_by(FarmEvent.created_at.desc())
        .limit(20)
    ).all()
    signal_values = [item.signal for item in devices if item.signal is not None and (not PILOT_MODE or item.name != "Training DHT11")]
    signal = round(sum(signal_values) / len(signal_values)) if signal_values else None

    latest_by_device = refresh_device_statuses(db, zone.farm_id)
    return {
        "zone": {**serialize_zone(zone, snapshot), "co2": current["co2"] if PILOT_MODE else round(current["co2"] or bases["co2"]), "signal": signal},
        "history": history,
        "events": [serialize_event(item) for item in events],
        "devices": [serialize_device(item, latest_by_device.get(item.name).created_at if latest_by_device.get(item.name) else None) for item in devices],
        "updated_at": datetime.now().isoformat(),
    }


@app.get("/api/v1/devices/{device_id}")
def device_details(device_id: int, context: dict = Depends(get_auth_context), db: Session = Depends(get_db)):
    device = db.scalar(select(Device).where(Device.id == device_id))
    if not device or device.farm_id != context["farm"].id:
        raise HTTPException(status_code=404, detail="Device not found")

    latest_by_device = refresh_device_statuses(db, device.farm_id)
    readings = db.scalars(
        select(TelemetryReading)
        .where(TelemetryReading.farm_id == device.farm_id, TelemetryReading.device_name == device.name)
        .order_by(TelemetryReading.created_at.desc())
        .limit(400)
    ).all()
    history = {code: [] for code in ("temp", "humidity", "co2")}
    current = {"temp": None if PILOT_MODE else device.temperature, "humidity": None, "co2": None}
    for reading in readings:
        if reading.code not in history:
            continue
        if current[reading.code] is None and (not PILOT_MODE or (datetime.utcnow() - reading.created_at).total_seconds() <= 90):
            current[reading.code] = reading.value
        if len(history[reading.code]) < 24:
            history[reading.code].append({"value": round(reading.value, 1), "time": reading.created_at.strftime("%H:%M")})
    for code in history:
        history[code].reverse()

    events = db.scalars(
        select(FarmEvent)
        .where(FarmEvent.farm_id == device.farm_id, or_(FarmEvent.title.contains(device.name), FarmEvent.description.contains(device.name)))
        .order_by(FarmEvent.created_at.desc())
        .limit(20)
    ).all()
    latest = latest_by_device.get(device.name)
    return {
        "device": serialize_device(device, latest.created_at if latest else None),
        "current": current,
        "history": history,
        "events": [serialize_event(item) for item in events],
        "updated_at": datetime.now().isoformat(),
    }


@app.get("/api/v1/platform/context")
def get_platform_context(context: dict = Depends(get_auth_context), db: Session = Depends(get_db)):
    return platform_context(db, context["farm"], context["user"], context["membership"])


@app.post("/api/v1/platform/invitations")
def create_invitation(payload: InvitationCreate, context: dict = Depends(require_roles("owner", "manager")), db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    existing_user = db.scalar(select(AppUser).where(AppUser.email == email))
    if existing_user and db.scalar(select(OrganizationMembership).where(OrganizationMembership.organization_id == context["organization_id"], OrganizationMembership.user_id == existing_user.id)):
        raise HTTPException(status_code=409, detail="Пользователь уже состоит в организации")
    raw_token = invitation_token()
    invitation = OrganizationInvitation(
        organization_id=context["organization_id"], email=email, role=payload.role,
        token_hash=token_digest(raw_token), invited_by_user_id=context["user"].id,
        expires_at=datetime.utcnow() + timedelta(days=7),
    )
    db.add(invitation)
    add_audit(db, context["organization_id"], context["farm"].id, "invitation_created", "invitation", email, f"Создано приглашение для {email} с ролью {payload.role}.", context["user"].id)
    db.commit()
    return {"activation_token": raw_token, "expires_at": invitation.expires_at.isoformat(), "platform": platform_context(db, context["farm"], context["user"], context["membership"])}


@app.put("/api/v1/platform/subscription")
def change_subscription(payload: PlanChange, context: dict = Depends(require_roles("owner")), db: Session = Depends(get_db)):
    plan = next((item for item in PLAN_CATALOG if item["code"] == payload.plan_code), None)
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    subscription = db.scalar(select(Subscription).where(Subscription.organization_id == context["organization_id"]))
    if not subscription:
        subscription = Subscription(organization_id=context["organization_id"], plan_code=payload.plan_code, status="active", current_period_end=datetime.utcnow() + timedelta(days=30))
        db.add(subscription)
    else:
        subscription.plan_code = payload.plan_code
        subscription.status = "active"
    allowed = set(plan["features"])
    for item in FEATURE_CATALOG:
        entitlement = db.scalar(select(FeatureEntitlement).where(FeatureEntitlement.organization_id == context["organization_id"], FeatureEntitlement.feature_code == item["code"]))
        if entitlement:
            entitlement.enabled = item["code"] in allowed
        config = db.scalar(select(FarmModuleConfig).where(FarmModuleConfig.farm_id == context["farm"].id, FarmModuleConfig.feature_code == item["code"]))
        if config and item["code"] not in allowed:
            config.enabled = False
    add_audit(db, context["organization_id"], context["farm"].id, "subscription_changed", "subscription", payload.plan_code, f"Выбран тариф {plan['name']}. Демонстрационное изменение без списания.", context["user"].id)
    db.commit()
    return platform_context(db, context["farm"], context["user"], context["membership"])


@app.post("/api/v1/modules/{module_code}/actions")
def create_module_action(module_code: str, payload: ModuleActionCreate, context: dict = Depends(require_roles("owner", "manager", "technician")), db: Session = Depends(get_db)):
    config = db.scalar(select(FarmModuleConfig).where(FarmModuleConfig.farm_id == context["farm"].id, FarmModuleConfig.feature_code == module_code, FarmModuleConfig.enabled.is_(True)))
    entitlement = db.scalar(select(FeatureEntitlement).where(FeatureEntitlement.organization_id == context["organization_id"], FeatureEntitlement.feature_code == module_code, FeatureEntitlement.enabled.is_(True)))
    if not config or not entitlement:
        raise HTTPException(status_code=403, detail="Модуль недоступен или выключен")
    allowed_actions = {
        "ventilation_control": {"set_mode", "fan_speed", "emergency_stop"},
        "equipment_monitoring": {"diagnostics", "acknowledge_alert"},
        "sms_alerts": {"send_test"},
    }
    if payload.action not in allowed_actions.get(module_code, set()):
        raise HTTPException(status_code=400, detail="Недопустимая команда модуля")
    status = "queued" if module_code == "sms_alerts" else "simulated"
    action = ModuleAction(organization_id=context["organization_id"], farm_id=context["farm"].id, module_code=module_code, action=payload.action, value=payload.value or "", status=status, actor_user_id=context["user"].id)
    db.add(action)
    add_audit(db, context["organization_id"], context["farm"].id, "module_action", "module", module_code, f"Команда {payload.action}: {payload.value or 'без значения'}. Статус: {status}.", context["user"].id)
    db.commit()
    return platform_context(db, context["farm"], context["user"], context["membership"])


@app.put("/api/v1/modules/equipment/tasks/{task_id}")
def update_equipment_task(task_id: int, payload: EquipmentTaskUpdate, context: dict = Depends(require_roles("owner", "manager", "technician")), db: Session = Depends(get_db)):
    task = db.get(EquipmentTask, task_id)
    if not task or task.farm_id != context["farm"].id:
        raise HTTPException(status_code=404, detail="Task not found")
    task.status = payload.status
    add_audit(db, context["organization_id"], context["farm"].id, "equipment_task_updated", "equipment_task", str(task.id), f"Задача «{task.title}»: {payload.status}.", context["user"].id)
    db.commit()
    return platform_context(db, context["farm"], context["user"], context["membership"])


@app.post("/api/v1/platform/devices/{device_id}/provision")
def provision_device(device_id: int, payload: DeviceProvisionRequest, context: dict = Depends(require_roles("owner", "manager")), db: Session = Depends(get_db)):
    device = db.get(Device, device_id)
    if not device or device.farm_id != context["farm"].id:
        raise HTTPException(status_code=404, detail="Device not found")
    collision = db.scalar(select(DeviceIdentity).where(DeviceIdentity.hardware_id == payload.hardware_id))
    identity = db.scalar(select(DeviceIdentity).where(DeviceIdentity.device_id == device.id))
    if collision and (not identity or collision.id != identity.id):
        raise HTTPException(status_code=409, detail="Hardware ID is already assigned")
    if not identity:
        identity = DeviceIdentity(device_id=device.id, hardware_id=payload.hardware_id, key_version=1, key_fingerprint="")
        db.add(identity)
        db.flush()
    elif identity.hardware_id != payload.hardware_id:
        identity.hardware_id = payload.hardware_id
        identity.key_version += 1
    elif payload.rotate_key:
        identity.key_version += 1
    identity.enabled = True
    device_key = derive_device_key(identity.hardware_id, identity.key_version)
    identity.key_fingerprint = device_key_fingerprint(device_key)

    if not identity.channels:
        for code, unit, sensor_model in [
            ("temp", "°C", "SHT85"), ("humidity", "%", "SHT85"),
            ("co2", "ppm", "SCD30"),
            ("fan_current", "A", "INA219"),
        ]:
            db.add(DeviceChannel(device_identity_id=identity.id, code=code, unit=unit, sensor_model=sensor_model))
    organization = organization_for_farm(db, device.farm_id)
    mqtt_topic = f"specagro/v1/{organization.slug}/{device.farm_id}/{identity.hardware_id}/telemetry"
    add_audit(
        db, context["organization_id"], device.farm_id, "device_provisioned", "device_identity", str(identity.id),
        f"ESP32-узел {identity.hardware_id} подготовлен для «{device.name}», ключ v{identity.key_version}.", context["user"].id,
    )
    db.commit()
    return {
        "hardware_id": identity.hardware_id,
        "device_key": device_key,
        "key_version": identity.key_version,
        "mqtt_host": os.getenv("MQTT_PUBLIC_HOST", "localhost"),
        "mqtt_port": int(os.getenv("MQTT_PUBLIC_PORT", "1883")),
        "mqtt_topic": mqtt_topic,
        "protocol": "specagro.telemetry.v1",
        "warning": "Ключ показывается для переноса в secrets.h. Не публикуйте этот файл и замените ключ при его утечке.",
        "platform": platform_context(db, context["farm"], context["user"], context["membership"]),
    }


@app.put("/api/v1/platform/device-channels/{channel_id}")
def update_device_channel(channel_id: int, payload: DeviceChannelUpdate, context: dict = Depends(require_roles("owner", "manager", "technician")), db: Session = Depends(get_db)):
    channel = db.get(DeviceChannel, channel_id)
    identity = db.get(DeviceIdentity, channel.device_identity_id) if channel else None
    device = db.get(Device, identity.device_id) if identity else None
    if not channel or not identity or not device or device.farm_id != context["farm"].id:
        raise HTTPException(status_code=404, detail="Device channel not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(channel, key, value)
    add_audit(
        db, context["organization_id"], device.farm_id, "device_channel_updated", "device_channel", str(channel.id),
        f"Канал {channel.code} узла {identity.hardware_id}: параметры обновлены.", context["user"].id,
    )
    db.commit()
    return platform_context(db, context["farm"], context["user"], context["membership"])


@app.post("/api/v1/modules/staff/presence")
def create_presence_event(payload: PresenceEventCreate, context: dict = Depends(require_roles("owner", "manager", "technician")), db: Session = Depends(get_db)):
    event = StaffPresence(farm_id=context["farm"].id, employee_name=payload.employee_name, badge_id=payload.badge_id, event_type=payload.event_type, location=payload.location)
    db.add(event)
    add_audit(db, context["organization_id"], context["farm"].id, "presence_event", "staff", payload.badge_id, f"{payload.employee_name}: {'вход' if payload.event_type == 'check_in' else 'выход'}, {payload.location}.", context["user"].id)
    db.commit()
    return platform_context(db, context["farm"], context["user"], context["membership"])


@app.post("/api/v1/modules/sms/recipients")
def create_sms_recipient(payload: SmsRecipientCreate, context: dict = Depends(require_roles("owner", "manager")), db: Session = Depends(get_db)):
    db.add(SmsRecipient(organization_id=context["organization_id"], name=payload.name, phone=payload.phone, enabled=True, minimum_severity=payload.minimum_severity))
    add_audit(db, context["organization_id"], context["farm"].id, "sms_recipient_added", "sms", payload.phone, f"Добавлен SMS-получатель {payload.name}.", context["user"].id)
    db.commit()
    return platform_context(db, context["farm"], context["user"], context["membership"])


@app.put("/api/v1/platform/modules/{feature_code}")
def update_farm_module(feature_code: str, payload: ModuleUpdate, context: dict = Depends(require_roles("owner", "manager")), db: Session = Depends(get_db)):
    farm = context["farm"]
    organization_id = context["organization_id"]
    entitlement = db.scalar(select(FeatureEntitlement).where(FeatureEntitlement.organization_id == organization_id, FeatureEntitlement.feature_code == feature_code))
    if payload.enabled and (not entitlement or not entitlement.enabled):
        raise HTTPException(status_code=403, detail="Feature is not included in the current subscription")
    config = db.scalar(select(FarmModuleConfig).where(FarmModuleConfig.farm_id == farm.id, FarmModuleConfig.feature_code == feature_code))
    if not config:
        raise HTTPException(status_code=404, detail="Unknown module")
    config.enabled = payload.enabled
    add_audit(db, organization_id, farm.id, "module_updated", "module", feature_code, f"Модуль {'включён' if payload.enabled else 'выключен'}: {feature_code}.", context["user"].id)
    db.commit()
    return platform_context(db, farm, context["user"], context["membership"])


@app.put("/api/v1/platform/members/{membership_id}/role")
def update_member_role(membership_id: int, payload: MemberRoleUpdate, context: dict = Depends(require_roles("owner", "manager")), db: Session = Depends(get_db)):
    membership = db.get(OrganizationMembership, membership_id)
    if not membership or membership.organization_id != context["organization_id"]:
        raise HTTPException(status_code=404, detail="Membership not found")
    if membership.role == "owner" and payload.role != "owner":
        owners = db.scalars(select(OrganizationMembership).where(OrganizationMembership.organization_id == membership.organization_id, OrganizationMembership.role == "owner")).all()
        if len(owners) <= 1:
            raise HTTPException(status_code=400, detail="Organization must have at least one owner")
    previous = membership.role
    membership.role = payload.role
    user = db.get(AppUser, membership.user_id)
    farm_link = db.scalar(select(OrganizationFarm).where(OrganizationFarm.organization_id == membership.organization_id).limit(1))
    add_audit(db, membership.organization_id, farm_link.farm_id if farm_link else None, "member_role_updated", "membership", str(membership.id), f"Роль {user.full_name if user else membership.user_id}: {previous} → {payload.role}.", context["user"].id)
    db.commit()
    farm = db.get(Farm, farm_link.farm_id) if farm_link else None
    return platform_context(db, farm, context["user"], context["membership"]) if farm else {"updated": True}


@app.put("/api/v1/platform/metrics/{code}")
def update_metric_config(code: str, payload: MetricConfigUpdate, context: dict = Depends(require_roles("owner", "manager", "technician")), db: Session = Depends(get_db)):
    farm = context["farm"]
    organization = organization_for_farm(db, farm.id)
    config = db.scalar(select(FarmMetricConfig).where(FarmMetricConfig.farm_id == farm.id, FarmMetricConfig.code == code)) if farm else None
    if not farm or not organization or not config:
        raise HTTPException(status_code=404, detail="Metric configuration not found")
    changes = payload.model_dump(exclude_unset=True)
    new_min = changes.get("warning_min", config.warning_min)
    new_max = changes.get("warning_max", config.warning_max)
    if new_min is not None and new_max is not None and new_min >= new_max:
        raise HTTPException(status_code=400, detail="Minimum must be less than maximum")
    for key, value in changes.items():
        setattr(config, key, value)
    if code == "temp" and new_max is not None:
        farm.temp_threshold = new_max
    add_audit(db, organization.id, farm.id, "metric_config_updated", "metric", code, f"Обновлены пороги показателя {config.label}.", context["user"].id)
    db.commit()
    return platform_context(db, farm, context["user"], context["membership"])


@app.get("/api/v1/settings")
def get_settings(context: dict = Depends(get_auth_context), db: Session = Depends(get_db)):
    return farm_settings(context["farm"])


@app.put("/api/v1/settings")
def update_settings(payload: SettingsUpdate, context: dict = Depends(require_roles("owner", "manager")), db: Session = Depends(get_db)):
    farm = context["farm"]

    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(farm, key, value)
    organization = organization_for_farm(db, farm.id)
    if organization:
        add_audit(db, organization.id, farm.id, "farm_settings_updated", "farm", str(farm.id), "Обновлены основные настройки фермы.", context["user"].id)
    db.commit()
    db.refresh(farm)
    return farm_settings(farm)


@app.post("/api/v1/telemetry")
def ingest_telemetry(payload: TelemetryIn, x_telemetry_key: str | None = Header(default=None, alias="X-Telemetry-Key"), db: Session = Depends(get_db)):
    expected_key = os.getenv("TELEMETRY_API_KEY", "local-telemetry-key")
    if x_telemetry_key != expected_key:
        raise HTTPException(status_code=401, detail="Invalid telemetry key")
    update = process_telemetry(payload, db, source="api")
    return {"accepted": True, **update}


@app.post("/api/v1/device-ingest/v1/telemetry")
async def ingest_device_telemetry(envelope: SignedDeviceEnvelope, db: Session = Depends(get_db)):
    update = process_signed_device_envelope(envelope, db)
    await broadcast({"type": "telemetry", **update, "topic": "device-api-v1"})
    return update


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, token: str = Query(default=""), farm_id: int | None = Query(default=None)):
    offered_protocols = [item.strip() for item in websocket.headers.get("sec-websocket-protocol", "").split(",") if item.strip()]
    protocol_token = next((item.removeprefix("bearer.") for item in offered_protocols if item.startswith("bearer.")), "")
    payload = decode_access_token(protocol_token or token)
    if not payload:
        await websocket.close(code=1008)
        return
    with SessionLocal() as db:
        membership = db.scalar(select(OrganizationMembership).where(OrganizationMembership.organization_id == int(payload["org"]), OrganizationMembership.user_id == int(payload["sub"])))
        links = db.scalars(select(OrganizationFarm).where(OrganizationFarm.organization_id == int(payload["org"])).order_by(OrganizationFarm.id)).all() if membership else []
        selected = next((item.farm_id for item in links if item.farm_id == farm_id), links[0].farm_id if links else None)
    if not selected or (farm_id is not None and selected != farm_id):
        await websocket.close(code=1008)
        return
    await websocket.accept(subprotocol="specagro" if "specagro" in offered_protocols else None)
    websocket_clients[websocket] = selected
    await websocket.send_json({"type": "connected", "message": "СпецАгроСигнал realtime online"})
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        websocket_clients.pop(websocket, None)
    except Exception:
        websocket_clients.pop(websocket, None)
