"""Additive Tulip/Digi-Star module. Existing sensor tables and ingestion stay intact."""
import asyncio
import base64
from datetime import datetime, timedelta
import hashlib
import hmac
import json
import logging
import math
import os
import time
import uuid

import paho.mqtt.client as mqtt
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import Boolean, Float, Integer, String, Text, UniqueConstraint, select, func
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base, SessionLocal, get_db
from .models import (
    AppUser, Device, EquipmentTask, Farm, FarmEvent, FarmMetricConfig, FarmModuleConfig,
    FeatureEntitlement, Metric, Organization, OrganizationFarm, OrganizationMembership,
    SmsRecipient, StaffPresence, Subscription, TrendPoint, UserCredential, Zone,
)
from .security import derive_device_key, hash_password
from .seed import COMFORT, EVENTS, METRICS, PLATFORM_FEATURES, TREND, ZONES

log = logging.getLogger(__name__)
PHASES = ['empty', 'silage', 'haylage', 'concentrate', 'additives', 'mixing', 'group_a', 'group_b', 'complete']
DEFAULT_RECIPE = {'name': 'Дойное стадо · базовый TMR', 'ingredients': [
    {'name': 'Силос', 'plan': 3000}, {'name': 'Сенаж', 'plan': 1800},
    {'name': 'Комбикорм', 'plan': 900}, {'name': 'Добавки', 'plan': 100}],
    'groups': [{'name': 'Группа A', 'plan': 3000}, {'name': 'Группа B', 'plan': 2765}]}


class Mixer(Base):
    __tablename__ = 'digistar_equipment'
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, index=True)
    farm_id: Mapped[int] = mapped_column(Integer, index=True)
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    device_id: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(160))
    model: Mapped[str] = mapped_column(String(80), default='TMR3610')
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    capacity: Mapped[float] = mapped_column(Float, default=8000)
    tolerance: Mapped[float] = mapped_column(Float, default=3)
    stall_seconds: Mapped[int] = mapped_column(Integer, default=120)
    max_seconds: Mapped[int] = mapped_column(Integer, default=3600)
    last_seen: Mapped[float] = mapped_column(Float, default=0)
    last_sample: Mapped[float] = mapped_column(Float, default=0)
    last_change: Mapped[float] = mapped_column(Float, default=0)
    boot_id: Mapped[str] = mapped_column(String(80), default='')
    gateway_online: Mapped[bool] = mapped_column(Boolean, default=False)
    weight: Mapped[float | None] = mapped_column(Float, nullable=True)
    diagnostics: Mapped[str] = mapped_column(Text, default='{}')
    recipe: Mapped[str] = mapped_column(Text, default=lambda: json.dumps(DEFAULT_RECIPE, ensure_ascii=False))


class Feeding(Base):
    __tablename__ = 'digistar_feedings'
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, index=True)
    farm_id: Mapped[int] = mapped_column(Integer, index=True)
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    equipment_id: Mapped[str] = mapped_column(String(80), index=True)
    device_id: Mapped[str] = mapped_column(String(80))
    started_at: Mapped[float] = mapped_column(Float)
    updated_at: Mapped[float] = mapped_column(Float)
    completed_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    phase: Mapped[str] = mapped_column(String(40), default='empty')
    recipe: Mapped[str] = mapped_column(Text)
    baseline: Mapped[float] = mapped_column(Float, default=0)
    remainder: Mapped[float] = mapped_column(Float, default=0)


class Sample(Base):
    __tablename__ = 'digistar_samples'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_id: Mapped[str] = mapped_column(String(80), unique=True)
    equipment_id: Mapped[str] = mapped_column(String(80), index=True)
    tenant_id: Mapped[int] = mapped_column(Integer, index=True)
    farm_id: Mapped[int] = mapped_column(Integer, index=True)
    at: Mapped[float] = mapped_column(Float, index=True)
    weight: Mapped[float | None] = mapped_column(Float, nullable=True)


class FeedingAlarm(Base):
    __tablename__ = 'digistar_alarms'
    __table_args__ = (UniqueConstraint('equipment_id', 'code', 'session_id', name='uq_digistar_alarm'),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, index=True)
    farm_id: Mapped[int] = mapped_column(Integer, index=True)
    equipment_id: Mapped[str] = mapped_column(String(80), index=True)
    session_id: Mapped[str] = mapped_column(String(80), default='connection')
    code: Mapped[str] = mapped_column(String(80))
    message: Mapped[str] = mapped_column(String(250))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    acknowledged_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[float] = mapped_column(Float, default=time.time)


def key_for(mixer):
    if mixer.is_demo:
        return os.environ['DIGISTAR_DEMO_KEY']
    return derive_device_key('digistar-' + mixer.device_id, 1)


def seed_demo(db):
    if os.getenv('DIGISTAR_DEMO_ENABLED', 'false').lower() != 'true':
        return
    org = db.get(Organization, 3610)
    farm = db.get(Farm, 3610)
    if not org:
        org = Organization(id=3610, name='СпецАгроСигнал', slug='specagrosignal-demo')
        farm = Farm(id=3610, name='Демонстрационная ферма · СпецАгроСигнал', region='Московская область')
        db.add(org)
        db.add(farm)
        db.flush()
        db.add(OrganizationFarm(organization_id=3610, farm_id=3610))
        db.add(Subscription(organization_id=3610, plan_code='enterprise', status='active'))
    else:
        org.name, org.slug = 'СпецАгроСигнал', 'specagrosignal-demo'
        farm.name, farm.region = 'Демонстрационная ферма · СпецАгроСигнал', 'Московская область'
    existing_membership = db.scalar(select(OrganizationMembership).where(OrganizationMembership.organization_id == 3610).order_by(OrganizationMembership.id).limit(1))
    user = db.get(AppUser, existing_membership.user_id) if existing_membership else db.scalar(select(AppUser).where(AppUser.email == 'demo@specagrosignal.local'))
    if not user:
        user = AppUser(email='demo@specagrosignal.local', full_name='СпецАгроСигнал')
        db.add(user)
        db.flush()
        db.add(UserCredential(user_id=user.id, password_hash=hash_password(os.environ['DIGISTAR_DEMO_PASSWORD']), must_change_password=False))
        db.add(OrganizationMembership(organization_id=3610, user_id=user.id, role='owner'))
    else:
        user.email, user.full_name = 'demo@specagrosignal.local', 'СпецАгроСигнал'
        membership = db.scalar(select(OrganizationMembership).where(OrganizationMembership.organization_id == 3610, OrganizationMembership.user_id == user.id))
        if membership:
            membership.role = 'owner'
        else:
            db.add(OrganizationMembership(organization_id=3610, user_id=user.id, role='owner'))

    for code in PLATFORM_FEATURES:
        entitlement = db.scalar(select(FeatureEntitlement).where(FeatureEntitlement.organization_id == 3610, FeatureEntitlement.feature_code == code))
        if entitlement:
            entitlement.enabled = True
        else:
            db.add(FeatureEntitlement(organization_id=3610, feature_code=code, enabled=True, source='plan'))
        module = db.scalar(select(FarmModuleConfig).where(FarmModuleConfig.farm_id == 3610, FarmModuleConfig.feature_code == code))
        if module:
            module.enabled = True
        else:
            db.add(FarmModuleConfig(farm_id=3610, feature_code=code, enabled=True))

    if not db.scalar(select(Metric.id).where(Metric.farm_id == 3610).limit(1)):
        db.add_all([Metric(farm_id=3610, **item) for item in METRICS])
    zones = db.scalars(select(Zone).where(Zone.farm_id == 3610).order_by(Zone.id)).all()
    if not zones:
        zones = [Zone(farm_id=3610, **item) for item in ZONES]
        db.add_all(zones)
        db.flush()
    if not db.scalar(select(Device.id).where(Device.farm_id == 3610).limit(1)):
        db.add_all([Device(farm_id=3610, zone_id=zones[i % len(zones)].id,
                    name=f"{'Датчик климата' if i % 2 else 'Контроллер'} {i + 1:02d}",
                    device_type='sensor' if i % 2 else 'controller', status='Контроль' if i == 5 else 'Онлайн',
                    tone='warn' if i == 5 else 'good', temperature=round(20.4 + i * .8, 1), signal=92 - i * 3) for i in range(8)])
    if not db.scalar(select(FarmEvent.id).where(FarmEvent.farm_id == 3610).limit(1)):
        now = datetime.now().replace(second=0, microsecond=0)
        events = []
        for time_label, title, description, severity in EVENTS:
            hour, minute = map(int, time_label.split(':'))
            created = now.replace(hour=hour, minute=minute)
            if created > now:
                created -= timedelta(days=1)
            events.append(FarmEvent(farm_id=3610, title=title, description=description, severity=severity, created_at=created))
        db.add_all(events)
    if not db.scalar(select(TrendPoint.id).where(TrendPoint.farm_id == 3610).limit(1)):
        db.add_all([TrendPoint(farm_id=3610, series='temperature', position=i, value=v) for i, v in enumerate(TREND)])
        db.add_all([TrendPoint(farm_id=3610, series='comfort', position=i, value=v) for i, v in enumerate(COMFORT)])
    for code, label, unit, minimum, maximum in [('temp','Температура','°C',-10,farm.temp_threshold),('humidity','Влажность','%',40,80),('co2','CO₂','ppm',0,1200)]:
        if not db.scalar(select(FarmMetricConfig).where(FarmMetricConfig.farm_id == 3610, FarmMetricConfig.code == code)):
            db.add(FarmMetricConfig(farm_id=3610, code=code, label=label, unit=unit, enabled=True, warning_min=minimum, warning_max=maximum))
    devices = db.scalars(select(Device).where(Device.farm_id == 3610).order_by(Device.id)).all()
    if not db.scalar(select(EquipmentTask.id).where(EquipmentTask.farm_id == 3610).limit(1)):
        db.add_all([EquipmentTask(farm_id=3610, device_id=devices[0].id if devices else None, title='Проверка силового шкафа', status='planned', due_at=datetime.utcnow()+timedelta(days=3), assigned_to='Техник'), EquipmentTask(farm_id=3610, device_id=devices[2].id if len(devices)>2 else None, title='Очистка вентилятора V-03', status='in_progress', due_at=datetime.utcnow()+timedelta(days=1), assigned_to='Техник')])
    if not db.scalar(select(StaffPresence.id).where(StaffPresence.farm_id == 3610).limit(1)):
        db.add_all([StaffPresence(farm_id=3610, employee_name='Оператор', badge_id='СОТ-001', event_type='check_in', location='Главный вход', created_at=datetime.utcnow()-timedelta(hours=3)), StaffPresence(farm_id=3610, employee_name='Техник', badge_id='СОТ-002', event_type='check_in', location='Техническая зона', created_at=datetime.utcnow()-timedelta(hours=2))])
    if not db.scalar(select(SmsRecipient.id).where(SmsRecipient.organization_id == 3610).limit(1)):
        db.add(SmsRecipient(organization_id=3610, name='Ответственный специалист', phone='+7 900 000-00-01', enabled=True, minimum_severity='warning'))
    if not db.get(Mixer, 'demo-tulip-01'):
        db.add(Mixer(id='demo-tulip-01', device_id='demo-tulip-01', tenant_id=3610, farm_id=3610,
                     user_id=user.id, name='Tulip · демонстрационный 01', is_demo=True))
    else:
        db.get(Mixer, 'demo-tulip-01').name = 'Tulip · демонстрационный 01'
    db.commit()


def alarm(db, mixer, code, message, active=True, session='connection'):
    db.flush()
    row = db.scalar(select(FeedingAlarm).where(FeedingAlarm.equipment_id == mixer.id,
                    FeedingAlarm.code == code, FeedingAlarm.session_id == session))
    if row:
        row.message = message
        if active and not row.active:
            row.created_at = time.time()
            row.acknowledged_by = None
        row.active = active
    elif active:
        db.add(FeedingAlarm(tenant_id=mixer.tenant_id, farm_id=mixer.farm_id, equipment_id=mixer.id,
                           code=code, message=message, session_id=session))


def latest_feeding(db, mixer):
    return db.scalar(select(Feeding).where(Feeding.equipment_id == mixer.id).order_by(Feeding.started_at.desc()).limit(1))


def evaluate(db, mixer, feeding=None):
    now = time.time()
    gateway_ok = mixer.gateway_online and now - mixer.last_seen < 20
    terminal_ok = gateway_ok and now - mixer.last_sample < 15
    alarm(db, mixer, 'gateway_offline', 'Шлюз не в сети: нет контрольного сигнала более 20 секунд', not gateway_ok)
    alarm(db, mixer, 'digistar_offline', 'Digi-Star не в сети: нет подтверждённого веса более 15 секунд', not terminal_ok)
    alarm(db, mixer, 'overload', f'Перегруз: вместимость {mixer.capacity:g} кг', terminal_ok and mixer.weight is not None and mixer.weight > mixer.capacity)
    feeding = feeding or latest_feeding(db, mixer)
    if feeding:
        active = feeding.completed_at is None
        moving = feeding.phase not in ('empty', 'mixing', 'complete')
        alarm(db, mixer, 'weight_stalled', 'Нет изменения веса на текущем этапе', active and moving and terminal_ok and now - mixer.last_change > mixer.stall_seconds, feeding.id)
        alarm(db, mixer, 'feeding_long', 'Превышена допустимая длительность кормления', active and now - feeding.started_at > mixer.max_seconds, feeding.id)
        if feeding.completed_at:
            recipe = json.loads(feeding.recipe)
            total_plan = sum(x['plan'] for x in recipe['ingredients'])
            total_actual = sum(x.get('actual', 0) for x in recipe['ingredients'])
            alarm(db, mixer, 'underload', 'Недогруз: итог ниже рецепта с учётом допуска', total_actual < total_plan * (1 - mixer.tolerance / 100), feeding.id)
            deviations = any(abs(x.get('actual', 0) - x['plan']) > x['plan'] * mixer.tolerance / 100 for x in recipe['ingredients'])
            alarm(db, mixer, 'ingredient_deviation', 'Отклонение ингредиентов превышает допуск', deviations, feeding.id)
            alarm(db, mixer, 'feeding_complete', 'Кормление завершено', True, feeding.id)


def ingest(topic, envelope, db):
    parts = topic.split('/')
    if len(parts) != 7 or parts[:3] != ['specagro', 'digistar', 'v1']:
        raise ValueError('Invalid topic')
    tenant, farm, device, kind = parts[3:]
    if kind not in ('telemetry', 'status', 'feeding', 'alarm'):
        raise ValueError('Invalid topic kind')
    mixer = db.scalar(select(Mixer).where(Mixer.device_id == device).with_for_update())
    if not mixer or str(mixer.tenant_id) != tenant or str(mixer.farm_id) != farm:
        raise ValueError('Unknown equipment or tenant')
    encoded = envelope.get('body', '')
    if not isinstance(encoded, str) or len(encoded) > 64000:
        raise ValueError('Invalid payload size')
    expected = hmac.new(key_for(mixer).encode(), encoded.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, str(envelope.get('signature', ''))):
        raise ValueError('Invalid signature')
    body = json.loads(base64.b64decode(encoded, validate=True))
    if any(body.get(k) != v for k, v in dict(tenant_id=mixer.tenant_id, farm_id=mixer.farm_id, device_id=device, kind=kind).items()):
        raise ValueError('Identity mismatch')
    sent = float(body['sent_at'])
    now = time.time()
    if not math.isfinite(sent) or sent > now + 60 or sent < now - 30 * 86400:
        raise ValueError('Invalid event timestamp (buffer retention: 30 days)')
    if kind == 'status':
        # Old retained/offline status must not take a new boot offline.
        if body.get('will'):
            if body.get('boot_id') == mixer.boot_id:
                mixer.gateway_online = False
        elif sent >= mixer.last_seen:
            mixer.last_seen = sent
            mixer.boot_id = str(body.get('boot_id', ''))[:80]
            mixer.gateway_online = bool(body.get('online'))
            if 'diagnostics' in body:
                mixer.diagnostics = json.dumps(body['diagnostics'])
    elif kind == 'telemetry':
        event_id = str(uuid.UUID(body['event_id']))
        if db.scalar(select(Sample.id).where(Sample.event_id == event_id)):
            return {'farm_id': mixer.farm_id, 'equipment_id': mixer.id, 'duplicate': True}
        weight = body.get('weight_kg')
        if weight is not None:
            weight = float(weight)
            if not math.isfinite(weight) or abs(weight) > 1000000:
                raise ValueError('Invalid weight')
        db.add(Sample(event_id=event_id, equipment_id=mixer.id, tenant_id=mixer.tenant_id, farm_id=mixer.farm_id, at=sent, weight=weight))
        fresh = sent > mixer.last_sample
        if fresh:
            if weight is not None:
                if mixer.weight is None or abs(weight - mixer.weight) > 3:
                    mixer.last_change = sent
                mixer.weight = weight
                mixer.last_sample = sent
            if sent >= mixer.last_seen:
                mixer.last_seen = sent
                mixer.boot_id = str(body.get('boot_id', ''))[:80]
                mixer.gateway_online = True
                mixer.diagnostics = json.dumps(body.get('diagnostics', {}))
        demo = body.get('demo')
        if demo:
            if not mixer.is_demo:
                raise ValueError('Demo payload is forbidden for real equipment')
            session_id = str(uuid.UUID(demo['session_id']))
            feeding = db.get(Feeding, session_id)
            if feeding and feeding.equipment_id != mixer.id:
                raise ValueError('Session belongs to different equipment')
            if demo['phase'] not in PHASES:
                raise ValueError('Unknown phase')
            if not feeding:
                feeding = Feeding(id=session_id, tenant_id=mixer.tenant_id, farm_id=mixer.farm_id,
                                  equipment_id=mixer.id, device_id=device, user_id=mixer.user_id,
                                  started_at=sent, updated_at=0, recipe='{}')
                db.add(feeding)
            if sent >= feeding.updated_at:
                feeding.phase, feeding.updated_at = demo['phase'], sent
                feeding.recipe = json.dumps({'name': demo['recipe'], 'ingredients': demo['ingredients'], 'groups': demo['groups']})
                feeding.remainder = weight or 0
                if feeding.phase == 'complete' and feeding.completed_at is None:
                    feeding.completed_at = sent
                evaluate(db, mixer, feeding)
        elif fresh:
            feeding = latest_feeding(db, mixer)
            if feeding and not feeding.completed_at and weight is not None:
                recipe = json.loads(feeding.recipe)
                index = PHASES.index(feeding.phase)
                if 1 <= index <= 4:
                    recipe['ingredients'][index - 1]['actual'] = round(max(0, weight - feeding.baseline), 1)
                elif index in (6, 7):
                    recipe['groups'][index - 6]['actual'] = round(max(0, feeding.baseline - weight), 1)
                feeding.recipe, feeding.remainder, feeding.updated_at = json.dumps(recipe), weight, sent
    # Feeding/alarm topics carry signed lifecycle notifications. Alarm truth is computed here from weights.
    evaluate(db, mixer)
    db.commit()
    return {'farm_id': mixer.farm_id, 'equipment_id': mixer.id}


class Item(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    plan: float = Field(gt=0, le=100000)


class RecipeInput(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    ingredients: list[Item] = Field(min_length=4, max_length=4)
    groups: list[Item] = Field(min_length=2, max_length=2)


class EquipmentInput(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    capacity: float = Field(gt=0, le=100000)
    tolerance: float = Field(default=3, ge=0, le=30)
    stall_seconds: int = Field(default=120, ge=10, le=3600)
    max_seconds: int = Field(default=3600, ge=60, le=86400)


def serialize_feeding(row):
    if not row:
        return None
    return {k: getattr(row, k) for k in ['id', 'equipment_id', 'device_id', 'tenant_id', 'farm_id', 'user_id', 'started_at', 'updated_at', 'completed_at', 'phase', 'remainder']} | {'recipe': json.loads(row.recipe)}


def install(app, auth, roles):
    router = APIRouter(prefix='/api/v1/feeding', tags=['Tulip / Digi-Star'])

    def equipment(db, ctx, equipment_id):
        mixer = db.scalar(select(Mixer).where(Mixer.id == equipment_id, Mixer.tenant_id == ctx['organization_id'], Mixer.farm_id == ctx['farm'].id).with_for_update())
        if not mixer:
            raise HTTPException(404, 'Кормораздатчик не найден')
        return mixer

    @router.get('')
    def overview(from_at: float | None = None, to_at: float | None = None, ctx=Depends(auth), db=Depends(get_db)):
        if from_at is not None and to_at is not None and from_at > to_at:
            raise HTTPException(400, 'Начальная дата не может быть позже конечной')
        items = db.scalars(select(Mixer).where(Mixer.tenant_id == ctx['organization_id'], Mixer.farm_id == ctx['farm'].id)).all()
        return {'equipment': [snapshot(db, item, from_at, to_at) for item in items], 'backend_status': 'online', 'mqtt_status': 'online' if getattr(app.state, 'feeding_mqtt_online', False) else 'offline'}

    @router.post('/equipment', status_code=201)
    def register(payload: EquipmentInput, ctx=Depends(roles('owner', 'manager', 'technician')), db=Depends(get_db)):
        identifier = str(uuid.uuid4())
        mixer = Mixer(id=identifier, device_id=identifier, tenant_id=ctx['organization_id'], farm_id=ctx['farm'].id,
                      user_id=ctx['user'].id, **payload.model_dump())
        db.add(mixer)
        db.commit()
        return {'equipment_id': mixer.id, 'device_id': mixer.device_id, 'tenant_id': mixer.tenant_id, 'farm_id': mixer.farm_id,
                'device_key': key_for(mixer), 'topic_root': f'specagro/digistar/v1/{mixer.tenant_id}/{mixer.farm_id}/{mixer.device_id}'}

    @router.put('/equipment/{equipment_id}')
    def configure(equipment_id: str, payload: EquipmentInput, ctx=Depends(roles('owner', 'manager', 'technician')), db=Depends(get_db)):
        mixer = equipment(db, ctx, equipment_id)
        for name, value in payload.model_dump().items():
            setattr(mixer, name, value)
        db.commit()
        return snapshot(db, mixer)

    @router.put('/equipment/{equipment_id}/recipe')
    def recipe(equipment_id: str, payload: RecipeInput, ctx=Depends(roles('owner', 'manager')), db=Depends(get_db)):
        mixer = equipment(db, ctx, equipment_id)
        if mixer.is_demo:
            raise HTTPException(409, 'Рецепт автоматической демонстрации задаётся эмулятором')
        mixer.recipe = json.dumps(payload.model_dump())
        db.commit()
        return snapshot(db, mixer)

    @router.post('/equipment/{equipment_id}/session/{action}')
    def session(equipment_id: str, action: str, ctx=Depends(roles('owner', 'manager', 'technician')), db=Depends(get_db)):
        mixer = equipment(db, ctx, equipment_id)
        if mixer.is_demo:
            raise HTTPException(409, 'Демонстрационный сценарий выполняется эмулятором')
        if action not in ('start', 'next', 'finish'):
            raise HTTPException(400, 'Неизвестное действие')
        if not mixer.gateway_online or time.time() - mixer.last_sample > 15 or mixer.weight is None:
            raise HTTPException(409, 'Нужен свежий подтверждённый вес Digi-Star')
        feeding = latest_feeding(db, mixer)
        if action == 'start':
            if feeding and not feeding.completed_at:
                raise HTTPException(409, 'Кормление уже выполняется')
            feeding = Feeding(id=str(uuid.uuid4()), tenant_id=mixer.tenant_id, farm_id=mixer.farm_id, user_id=ctx['user'].id,
                              equipment_id=mixer.id, device_id=mixer.device_id, started_at=time.time(), updated_at=time.time(),
                              recipe=mixer.recipe, phase='silage', baseline=mixer.weight)
            db.add(feeding)
        else:
            if not feeding or feeding.completed_at:
                raise HTTPException(409, 'Нет активного кормления')
            feeding.phase = 'complete' if action == 'finish' else PHASES[min(PHASES.index(feeding.phase) + 1, 8)]
            feeding.baseline, feeding.updated_at = mixer.weight, time.time()
            if feeding.phase == 'complete':
                feeding.completed_at, feeding.remainder = time.time(), mixer.weight
                evaluate(db, mixer, feeding)
        db.commit()
        return serialize_feeding(feeding)

    @router.get('/equipment/{equipment_id}/history')
    def history(equipment_id: str, limit: int = Query(50, ge=1, le=500), before: float | None = None,
                from_at: float | None = None, to_at: float | None = None, ctx=Depends(auth), db=Depends(get_db)):
        mixer = equipment(db, ctx, equipment_id)
        if from_at is not None and to_at is not None and from_at > to_at:
            raise HTTPException(400, 'Начальная дата не может быть позже конечной')
        query = select(Feeding).where(Feeding.equipment_id == mixer.id)
        if before is not None:
            query = query.where(Feeding.started_at < before)
        if from_at is not None:
            query = query.where(Feeding.started_at >= from_at)
        if to_at is not None:
            query = query.where(Feeding.started_at <= to_at)
        rows = db.scalars(query.order_by(Feeding.started_at.desc()).limit(limit)).all()
        return {'items': [serialize_feeding(row) for row in rows], 'next_before': rows[-1].started_at if len(rows) == limit else None}

    @router.post('/alarms/{alarm_id}/ack')
    def acknowledge(alarm_id: int, ctx=Depends(roles('owner', 'manager', 'technician')), db=Depends(get_db)):
        row = db.scalar(select(FeedingAlarm).where(FeedingAlarm.id == alarm_id, FeedingAlarm.tenant_id == ctx['organization_id'], FeedingAlarm.farm_id == ctx['farm'].id))
        if not row:
            raise HTTPException(404, 'Предупреждение не найдено')
        row.acknowledged_by = ctx['user'].id
        db.commit()
        return {'acknowledged': True}

    app.include_router(router)


def snapshot(db, mixer, from_at=None, to_at=None):
    now = time.time()
    gateway = mixer.gateway_online and now - mixer.last_seen < 20
    terminal = gateway and now - mixer.last_sample < 15
    samples = db.scalars(select(Sample).where(Sample.equipment_id == mixer.id).order_by(Sample.at.desc()).limit(180)).all()
    alarm_query = select(FeedingAlarm).where(FeedingAlarm.equipment_id == mixer.id)
    completed_query = select(Feeding).where(Feeding.equipment_id == mixer.id, Feeding.completed_at.is_not(None))
    if from_at is not None:
        alarm_query = alarm_query.where(FeedingAlarm.created_at >= from_at)
        completed_query = completed_query.where(Feeding.started_at >= from_at)
    if to_at is not None:
        alarm_query = alarm_query.where(FeedingAlarm.created_at <= to_at)
        completed_query = completed_query.where(Feeding.started_at <= to_at)
    alarms = db.scalars(alarm_query.order_by(FeedingAlarm.created_at.desc()).limit(40)).all()
    completed = db.scalars(completed_query.order_by(Feeding.completed_at.desc()).limit(500)).all()
    recipes = [json.loads(row.recipe) for row in completed]
    planned = sum(x['plan'] for r in recipes for x in r['ingredients'])
    actual = sum(x.get('actual', 0) for r in recipes for x in r['ingredients'])
    return {k: getattr(mixer, k) for k in ['id', 'tenant_id', 'farm_id', 'device_id', 'name', 'model', 'is_demo', 'capacity', 'tolerance', 'stall_seconds', 'max_seconds']} | {
        'weight_kg': mixer.weight, 'last_sample': mixer.last_sample, 'gateway_status': 'online' if gateway else 'offline',
        'digistar_status': 'online' if terminal else 'offline', 'diagnostics': json.loads(mixer.diagnostics),
        'recipe': json.loads(mixer.recipe), 'feeding': serialize_feeding(latest_feeding(db, mixer)),
        'samples': [{'at': row.at, 'weight': row.weight} for row in reversed(samples)],
        'alarms': [{k: getattr(row, k) for k in ['id', 'code', 'message', 'active', 'acknowledged_by', 'created_at']} for row in alarms],
        'analytics': {'completed': len(completed), 'plan_kg': round(planned, 1), 'actual_kg': round(actual, 1),
                      'deviation_pct': round((actual - planned) / planned * 100, 2) if planned else 0,
                      'average_minutes': round(sum(row.completed_at - row.started_at for row in completed) / len(completed) / 60, 1) if completed else 0,
                      'scope': 'Выбранный период' if from_at is not None or to_at is not None else 'Последние 500 завершённых кормлений'}}


def start(app, loop, broadcast):
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id='specagro-digistar-backend', clean_session=False)
    client.reconnect_delay_set(1, 30)
    if os.getenv('DIGISTAR_MQTT_USERNAME'):
        client.username_pw_set(os.environ['DIGISTAR_MQTT_USERNAME'], os.environ['DIGISTAR_MQTT_PASSWORD'])
    tls = os.getenv('DIGISTAR_MQTT_TLS', 'false').lower() == 'true'
    if tls:
        client.tls_set(ca_certs=os.getenv('DIGISTAR_MQTT_CA') or None)
    if os.getenv('APP_ENV') == 'production' and not tls:
        raise RuntimeError('Digi-Star MQTT TLS is required in production')

    def connected(c, userdata, flags, reason, props):
        app.state.feeding_mqtt_online = reason == 0
        if reason == 0:
            c.subscribe([(f'specagro/digistar/v1/+/+/+/{kind}', 1) for kind in ('telemetry', 'status', 'feeding', 'alarm')])

    def disconnected(*_):
        app.state.feeding_mqtt_online = False

    def message(c, userdata, msg):
        try:
            if len(msg.payload) > 66000:
                raise ValueError('Packet exceeds limit')
            with SessionLocal() as db:
                update = ingest(msg.topic, json.loads(msg.payload), db)
            c.publish(msg.topic.rsplit('/', 1)[0] + '/ack', json.dumps({'received_at': time.time()}), qos=1)
            asyncio.run_coroutine_threadsafe(broadcast({'type': 'feeding', **update}), loop)
        except Exception as exc:
            log.warning('Rejected Digi-Star packet: %s', type(exc).__name__)

    client.on_connect, client.on_disconnect, client.on_message = connected, disconnected, message
    client.connect_async(os.getenv('DIGISTAR_MQTT_HOST', 'mqtt'), int(os.getenv('DIGISTAR_MQTT_PORT', '8883' if tls else '1883')), 20)
    client.loop_start()
    return client


async def watchdog():
    while True:
        await asyncio.sleep(5)
        try:
            with SessionLocal() as db:
                for mixer in db.scalars(select(Mixer).with_for_update()).all():
                    evaluate(db, mixer)
                db.commit()
        except Exception:
            log.exception('Feeding watchdog failed')
