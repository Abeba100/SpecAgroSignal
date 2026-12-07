'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { Icon } from './icons';
import AuthScreen from './AuthScreen';
import FeedingPage from './FeedingPage';
import { ClimatePage, EquipmentPage, SmsPage, StaffPage, VentilationPage } from './ModulePages';
import { events as fallbackEvents, metrics as fallbackMetrics, trend as fallbackTrend, zones as fallbackZones } from '../lib/data';
import {
  ApiError, buildWebsocketProtocols, buildWebsocketUrl, changeSubscription, clearAuthSession, createInvitation,
  fetchDashboard, getAccessToken, login, saveSettings, setActiveFarmId, setAuthSession,
  updateMemberRole, updateMetricConfig, updateModule
} from '../lib/api';

const nav = [
  { label: 'Главная', icon: 'home' },
  { label: 'Кормление', icon: 'activity' },
  { label: 'Техника', icon: 'tool' },
  { label: 'Микроклимат', icon: 'thermometer', feature: 'climate_monitoring' },
  { label: 'Мониторинг', icon: 'monitor', feature: 'device_monitoring' },
  { label: 'Оборудование', icon: 'tool', feature: 'equipment_monitoring' },
  { label: 'Вентиляция', icon: 'fan', feature: 'ventilation_control' },
  { label: 'Сотрудники', icon: 'users', feature: 'staff_presence' },
  { label: 'SMS-уведомления', icon: 'message', feature: 'sms_alerts' },
  { label: 'События', icon: 'bell' },
  { label: 'Аналитика', icon: 'chart', feature: 'analytics' },
  { label: 'Модули и тариф', icon: 'layers' },
  { label: 'Команда', icon: 'users' },
  { label: 'Настройки', icon: 'settings' }
];

const fallbackDevices = Array.from({ length: 8 }).map((_, i) => ({
  id: i + 1,
  name: `${i % 2 ? 'Датчик климата' : 'Контроллер'} ${String(i + 1).padStart(2, '0')}`,
  type: i % 2 ? 'sensor' : 'controller',
  status: 92 - i * 3 < 75 ? 'Контроль' : 'Онлайн',
  tone: 92 - i * 3 < 75 ? 'warn' : 'good',
  temperature: Number((20.4 + i * 0.8).toFixed(1)),
  signal: 92 - i * 3,
  zone: fallbackZones[i % fallbackZones.length].name,
  last_seen_label: 'Только что'
}));

const fallbackState = {
  farm: {
    name: 'Ферма №1',
    region: 'Московская область',
    timezone: 'Москва (UTC+3)',
    refresh_seconds: 10,
    critical_alerts: true,
    temp_threshold: 27,
  },
  metrics: fallbackMetrics,
  zones: fallbackZones,
  events: fallbackEvents.concat([{ time: '09:42', title: 'Проверка резервного канала', description: 'Резервный LTE-канал доступен', severity: 'success' }]),
  devices: fallbackDevices,
  trend: fallbackTrend,
  comfort_trend: [51, 53, 58, 60, 62, 66, 64, 69, 73, 71, 78, 80, 79, 83, 86, 84, 87],
  analytics: {
    comfort_index: 87,
    observation: 'Температура в секции C стабильно растёт после 17:00. Рекомендуется проверить алгоритм вечерней вентиляции.'
  },
  platform: {
    configured: true,
    organization: { id: 1, name: 'СпецАгроСигнал · Демонстрация', slug: 'specagro-demo' },
    current_user: { id: 1, name: 'Алексей Смирнов', email: 'owner@specagro.local', role: 'owner' },
    farm_id: 1,
    farms: [{ id: 1, name: 'Ферма №1', region: 'Московская область', active: true }],
    subscription: { plan_code: 'enterprise', plan_name: 'Корпоративный', price: 'Индивидуально', status: 'active', period_end: null },
    plans: [
      { code: 'basic', name: 'Базовый', price: 'от 7 900 ₽/мес', features: ['climate_monitoring', 'device_monitoring'] },
      { code: 'professional', name: 'Профессиональный', price: 'от 19 900 ₽/мес', features: ['climate_monitoring', 'device_monitoring', 'analytics', 'equipment_monitoring'] },
      { code: 'enterprise', name: 'Корпоративный', price: 'от 49 900 ₽/мес', features: ['climate_monitoring', 'device_monitoring', 'analytics', 'equipment_monitoring', 'ventilation_control', 'staff_presence', 'sms_alerts'] }
    ],
    modules: [
      ['climate_monitoring', 'Микроклимат', 'Температура, влажность, CO₂', 'thermometer', true, true],
      ['device_monitoring', 'Контроль устройств', 'Связь, состояние и история оборудования', 'sensor', true, true],
      ['analytics', 'Аналитика', 'Тренды, сравнения и рекомендации', 'chart', true, true],
      ['equipment_monitoring', 'Оборудование', 'Наработка, аварии и обслуживание', 'server', true, true],
      ['ventilation_control', 'Управление вентиляцией', 'Сценарии и дистанционные команды', 'wind', true, true],
      ['staff_presence', 'Присутствие сотрудников', 'Смены, входы и нахождение на объекте', 'users', true, true],
      ['sms_alerts', 'SMS-уведомления', 'Критические сообщения без интернета', 'bell', true, true]
    ].map(([code, name, description, icon, included, enabled]) => ({ code, name, description, icon, included, enabled })),
    team: [
      { id: 1, membership_id: 1, name: 'Алексей Смирнов', email: 'owner@specagro.local', role: 'owner', active: true },
      { id: 2, membership_id: 2, name: 'Елена Волкова', email: 'manager@specagro.local', role: 'manager', active: true },
      { id: 3, membership_id: 3, name: 'Илья Петров', email: 'technician@specagro.local', role: 'technician', active: true }
    ],
    metric_configs: [
      { code: 'temp', label: 'Температура', unit: '°C', enabled: true, warning_min: -10, warning_max: 27 },
      { code: 'humidity', label: 'Влажность', unit: '%', enabled: true, warning_min: 40, warning_max: 80 },
      { code: 'co2', label: 'CO₂', unit: 'ppm', enabled: true, warning_min: 0, warning_max: 1200 },
    ],
    audit: [{ id: 1, action: 'platform_initialized', details: 'Создана конфигурация организации и подключена ферма.', actor: 'Алексей Смирнов', time: 'Сегодня' }],
    invitations: [],
    module_data: {
      equipment: { online: 7, tasks: [] },
      ventilation: { mode: 'automatic', fan_speed: '65', commands: [] },
      staff: { present: [], events: [] },
      sms: { provider_connected: false, recipients: [], queued: 0 }
    }
  }
};

Object.assign(fallbackState, {
 farm: {...fallbackState.farm, name: 'Курятник · пилот'},
 metrics: fallbackState.metrics.map(m => ({...m, value:'—', status:'Нет данных', tone:'warn', delta:'Сервер недоступен'})),
 zones: [], devices: [], events: [], trend: [], comfort_trend: [],
 analytics: {comfort_index:null, observation:'Подключите сервер и реальный датчик'}
});

function StatusPill({ tone = 'good', children }) {
  return <span className={`pill ${tone}`}>{children}</span>;
}

function LineChart({ values = fallbackTrend }) {
  const safeValues = values?.length > 1 ? values : [];
  const points = useMemo(() => {
    const w = 700;
    const h = 220;
    const min = Math.min(...safeValues) - 5;
    const max = Math.max(...safeValues) + 5;
    return safeValues.map((v, i) => `${(i / (safeValues.length - 1)) * w},${h - ((v - min) / (max - min)) * h}`).join(' ');
  }, [safeValues]);

  if (safeValues.length < 2) return <p className="empty-state">Недостаточно реальных измерений для графика</p>;
  return (
    <div className="chart-wrap">
      <svg className="chart-svg" viewBox="0 0 700 220" preserveAspectRatio="none">
        {[0, 1, 2, 3].map(i => <line key={i} x1="0" x2="700" y1={20 + i * 55} y2={20 + i * 55} className="grid-line" />)}
        <polyline points={`0,220 ${points} 700,220`} className="area" />
        <polyline points={points} className="line" />
      </svg>
      <div className="chart-labels"><span>00:00</span><span>06:00</span><span>12:00</span><span>18:00</span><span>Сейчас</span></div>
    </div>
  );
}

function Header({ page, onMenu, farm, apiOnline, realtimeOnline, platform, onFarmChange, onLogout }) {
  return (
    <header className="topbar">
      <div className="heading-row">
        <button className="icon-btn menu-btn" onClick={onMenu} aria-label="Меню"><Icon name="menu" /></button>
        <div>
          <p className="eyebrow">{farm.name} · {farm.region}</p>
          <h1>{page}</h1>
        </div>
      </div>
      <div className="top-actions">
        {(platform?.farms || []).length > 0 && <select className="farm-switcher" value={platform.farm_id || ''} onChange={event => onFarmChange(Number(event.target.value))} aria-label="Выбор фермы">{platform.farms.map(item => <option value={item.id} key={item.id}>{item.name}</option>)}</select>}
        <div className={`connection ${apiOnline ? '' : 'offline'}`}>
          <span className="pulse" />
          <span>{apiOnline ? (realtimeOnline ? 'MQTT · данные в реальном времени' : 'Сервер и база данных в сети') : 'Демонстрационный режим'}</span>
        </div>
        <button className="icon-btn notification" aria-label="Уведомления"><Icon name="bell" /><span className="badge">1</span></button>
        <button className="avatar avatar-button" onClick={onLogout} title="Выйти из системы">{(platform?.current_user?.name || 'АС').split(' ').map(part => part[0]).slice(0, 2).join('')}</button>
      </div>
    </header>
  );
}

function Sidebar({ active, onChange, open, onClose, apiOnline, realtimeOnline, platform }) {
  const activeFeatures = new Set((platform?.modules || []).filter(item => item.enabled).map(item => item.code));
  const availableNav = nav.filter(item => !item.feature || activeFeatures.has(item.feature));
  return (
    <>
      <aside className={`sidebar ${open ? 'open' : ''}`}>
        <div className="brand"><div className="brand-mark">С</div><div><strong>СпецАгроСигнал</strong><span>ИНТЕЛЛЕКТУАЛЬНАЯ ФЕРМА</span></div></div>
        <button className="icon-btn close-mobile" onClick={onClose} aria-label="Закрыть"><Icon name="close" /></button>
        <nav>
          {availableNav.map(({ label, icon }) => (
            <button key={label} onClick={() => { onChange(label); onClose(); }} className={active === label ? 'active' : ''}>
              <Icon name={icon} /><span>{label}</span>{label === 'События' && <b>1</b>}
            </button>
          ))}
        </nav>
        <div className="sidebar-card">
          <span className="sidebar-card-icon"><Icon name="sensor" /></span>
          <strong>{platform?.subscription?.plan_name || 'Тариф не определён'}</strong>
          <span>{platform?.organization?.name || (realtimeOnline ? 'Телеметрия MQTT в реальном времени' : apiOnline ? 'Сервер и база данных подключены' : 'Локальный режим')}</span>
        </div>
        <div className="sidebar-user"><span className="member-avatar">{(platform?.current_user?.name || 'АС').split(' ').map(part => part[0]).slice(0, 2).join('')}</span><div><strong>{platform?.current_user?.name || 'Демо-пользователь'}</strong><small>{roleLabels[platform?.current_user?.role] || platform?.current_user?.role || 'Нет роли'}</small></div></div>
        <div className="sidebar-footer"><span className={`status-dot ${apiOnline ? '' : 'offline-dot'}`} /><div><strong>Шлюз ФЕРМА-01</strong><small>{realtimeOnline ? 'MQTT подключён · данные поступают' : apiOnline ? 'Сервер доступен: сейчас' : 'Сервер не запущен'}</small></div></div>
      </aside>
      {open && <button className="backdrop" onClick={onClose} aria-label="Закрыть меню" />}
    </>
  );
}

function Overview({ data, onOpenEvents }) {
  const { metrics, trend, zones, events } = data;
  const temp = metrics.find(m => m.id === 'temp');
  const tempZone = zones.find(z => z.tone === 'warn');

  return (
    <>
      <section className="hero-card">
        <div>
          <div className="hero-status"><span className="status-orb"><Icon name="check" size={18} /></span><span>Общее состояние</span></div>
          <h2>{tempZone ? 'Требуется внимание' : 'Ферма работает штатно'}</h2>
          <p>{tempZone ? `Зафиксировано внимание: ${tempZone.name}, температура ${tempZone.temp}.` : 'Все основные показатели находятся в норме.'}</p>
        </div>
        <button className="secondary-btn" onClick={onOpenEvents}>Открыть событие <Icon name="chevron" size={17} /></button>
      </section>

      <section className="metrics-grid">
        {metrics.map(m => <article className="metric-card" key={m.id}>
          <div className="metric-head"><span className={`metric-icon ${m.tone}`}><Icon name={m.icon} /></span><StatusPill tone={m.tone}>{m.status}</StatusPill></div>
          <p>{m.label}</p><div className="metric-value">{m.value}<small>{m.unit}</small></div><span className="metric-delta">{m.delta}</span>
        </article>)}
      </section>

      <section className="two-col">
        <article className="panel chart-panel">
          <div className="panel-head"><div><span className="section-kicker">МИКРОКЛИМАТ</span><h3>Температура за 24 часа</h3></div><select defaultValue="all"><option value="all">Вся ферма</option><option>Секция A</option><option>Секция B</option><option>Секция C</option></select></div>
          <LineChart values={trend} />
          <div className="chart-stats"><span><b>{temp ? `${temp.value}${temp.unit}` : '—'}</b> сейчас</span><span><b>19.8°C</b> минимум</span><span><b>27.9°C</b> максимум</span></div>
        </article>
        <article className="panel event-panel">
          <div className="panel-head"><div><span className="section-kicker">СОБЫТИЯ</span><h3>Последние уведомления</h3></div><button className="text-btn" onClick={onOpenEvents}>Все события</button></div>
          <div className="event-list">{events.slice(0, 3).map(e => <div className="event-row" key={e.id || e.time + e.title}><span className={`event-icon ${e.severity}`}><Icon name={e.severity === 'warning' ? 'alert' : e.severity === 'success' ? 'check' : 'activity'} size={17} /></span><div><strong>{e.title}</strong><p>{e.description}</p></div><time>{e.time}</time></div>)}</div>
        </article>
      </section>

      <article className="panel zones-panel">
        <div className="panel-head"><div><span className="section-kicker">ЗОНЫ</span><h3>Состояние помещений</h3></div><span className="muted">Данные обновляются автоматически</span></div>
        <div className="table-wrap"><table><thead><tr><th>Помещение</th><th>Температура</th><th>Влажность</th><th>Качество воздуха</th><th>Источники</th><th>Статус</th><th /></tr></thead><tbody>{zones.map(z => <tr className="zone-row" key={z.id || z.name} onClick={() => { window.location.href = `/zones/${z.id}`; }}><td><a className="zone-link" href={`/zones/${z.id}`}><span className="zone-dot" />{z.name}</a></td><td><strong>{z.temp}</strong>{z.sensor_count > 1 && <small className={`range-note ${z.temp_spread >= 2 ? 'range-warning' : ''}`}>{Number(z.temp_min).toFixed(1)}–{Number(z.temp_max).toFixed(1)}°C</small>}</td><td>{z.humidity}</td><td>{z.air}</td><td>{z.sensor_count || '—'} уст.</td><td><StatusPill tone={z.tone}>{z.status}</StatusPill></td><td className="zone-arrow"><Icon name="chevron" size={17} /></td></tr>)}</tbody></table></div>
      </article>
    </>
  );
}

function Monitoring({ devices }) {
  return <section className="content-stack"><div className="section-intro"><h2>Мониторинг в реальном времени</h2><p>Статусы рассчитываются автоматически по времени последнего сигнала и качеству связи.</p></div><div className="device-grid">{devices.map(device => <a className="device-card-link" href={`/devices/${device.id}`} key={device.id}><article className="panel device-card"><div className="device-top"><span className="device-icon"><Icon name={device.type === 'sensor' ? 'sensor' : 'server'} /></span><StatusPill tone={device.tone}>{device.status}</StatusPill></div><h3>{device.name}</h3><p>{device.zone}</p><div className="device-metrics"><span>Температура <b>{device.temperature == null ? 'Нет данных' : `${Number(device.temperature).toFixed(1)}°C`}</b></span><span>Качество связи <b>{device.signal == null ? 'USB' : `${device.signal}%`}</b></span><span>Последний сигнал <b>{device.last_seen_label || 'Нет данных'}</b></span></div></article></a>)}</div></section>;
}

function EventsPage({ events }) {
  return <section className="content-stack"><div className="section-intro"><h2>Журнал событий</h2><p>Предупреждения, изменения состояния оборудования и системные сообщения из PostgreSQL.</p></div><article className="panel full-event-list">{events.map((e, i) => <div className="event-row large" key={e.id || i}><span className={`event-icon ${e.severity}`}><Icon name={e.severity === 'warning' ? 'alert' : e.severity === 'success' ? 'check' : 'activity'} size={18} /></span><div><strong>{e.title}</strong><p>{e.description}</p></div><time>{e.time}</time></div>)}</article></section>;
}

function Analytics({ comfortTrend, analytics }) {
  return <section className="content-stack"><div className="section-intro"><h2>Аналитика</h2><p>Сводные показатели и тренды, полученные с сервера.</p></div><div className="analytics-grid"><article className="panel wide"><div className="panel-head"><div><span className="section-kicker">ИНДЕКС КОМФОРТА</span><h3>Динамика за неделю</h3></div><StatusPill tone="good">{analytics.comfort_index} / 100</StatusPill></div><LineChart values={comfortTrend} /></article><article className="panel"><span className="section-kicker">ИИ-ВЫВОД</span><h3>Основное наблюдение</h3><p className="insight">{analytics.observation}</p><button className="primary-btn">Подробнее</button></article></div></section>;
}

function MetricConfigCard({ item, onChanged, apiOnline }) {
  const [form, setForm] = useState(item);
  const [saving, setSaving] = useState(false);
  useEffect(() => setForm(item), [item]);
  async function save() {
    if (!apiOnline) return;
    setSaving(true);
    try { onChanged(await updateMetricConfig(item.code, { enabled: form.enabled, warning_min: Number(form.warning_min), warning_max: Number(form.warning_max) })); }
    finally { setSaving(false); }
  }
  return <article className="metric-config-card"><div><strong>{item.label}</strong><span>{item.code}</span></div><label>Мин.<input type="number" value={form.warning_min ?? ''} onChange={e => setForm(current => ({ ...current, warning_min: e.target.value }))} /></label><label>Макс.<input type="number" value={form.warning_max ?? ''} onChange={e => setForm(current => ({ ...current, warning_max: e.target.value }))} /></label><span className="config-unit">{item.unit}</span><button className="compact-btn" disabled={saving || !apiOnline} onClick={save}>{saving ? '…' : 'Сохранить'}</button></article>;
}

function ModulesPage({ platform, onChanged, apiOnline }) {
  const [busy, setBusy] = useState('');
  const [message, setMessage] = useState('');
  async function toggle(item) {
    if (!item.included || !apiOnline) return;
    setBusy(item.code); setMessage('');
    try { onChanged(await updateModule(item.code, !item.enabled)); }
    catch { setMessage('Не удалось изменить модуль. Проверьте подписку и сервер.'); }
    finally { setBusy(''); }
  }
  async function selectPlan(plan) {
    if (!apiOnline || plan.code === platform.subscription?.plan_code) return;
    setBusy(`plan-${plan.code}`); setMessage('');
    try { onChanged(await changeSubscription(plan.code)); setMessage(`Тариф «${plan.name}» выбран в демонстрационном режиме, без оплаты.`); }
    catch (error) { setMessage(error.message); }
    finally { setBusy(''); }
  }
  const subscription = platform.subscription || {};
  return <section className="content-stack"><div className="section-intro"><h2>Модули и подписка</h2><p>Каждая ферма использует только подключённые услуги, доступные в её тарифе.</p></div>
    <article className="plan-hero"><div><span className="section-kicker">ТЕКУЩИЙ ТАРИФ</span><h3>{subscription.plan_name}</h3><p>{subscription.price} · статус: {subscription.status === 'active' ? 'активен' : subscription.status}</p></div><StatusPill tone="good">{(platform.modules || []).filter(item => item.included).length} функций включено</StatusPill></article>
    <div className="module-grid">{(platform.modules || []).map(item => <article className={`panel module-card ${!item.included ? 'locked' : ''}`} key={item.code}><div className="module-top"><span className="device-icon"><Icon name={item.included ? item.icon : 'lock'} /></span>{item.included ? <StatusPill tone={item.enabled ? 'good' : 'info'}>{item.enabled ? 'Активен' : 'Доступен'}</StatusPill> : <StatusPill tone="warn">Другой тариф</StatusPill>}</div><h3>{item.name}</h3><p>{item.description}</p><button className={`module-toggle ${item.enabled ? 'enabled' : ''}`} disabled={!item.included || busy === item.code || !apiOnline} onClick={() => toggle(item)}>{!item.included ? 'Недоступно' : item.enabled ? 'Отключить для фермы' : 'Подключить к ферме'}</button></article>)}</div>{message && <p className="settings-message">{message}</p>}
    <article className="panel"><div className="panel-head"><div><span className="section-kicker">ИНДИВИДУАЛЬНЫЕ ПОРОГИ</span><h3>Профиль мониторинга этой фермы</h3></div><span className="muted">Изменения записываются в аудит</span></div><div className="metric-config-list">{(platform.metric_configs || []).map(item => <MetricConfigCard key={item.code} item={item} onChanged={onChanged} apiOnline={apiOnline} />)}</div></article>
    <div className="plan-grid">{(platform.plans || []).map(plan => <article className={`panel plan-card ${plan.code === subscription.plan_code ? 'current' : ''}`} key={plan.code}><span className="section-kicker">{plan.code === subscription.plan_code ? 'ТЕКУЩИЙ' : 'ТАРИФ'}</span><h3>{plan.name}</h3><strong>{plan.price}</strong><p>{plan.features.length} доступных модулей</p><button className="plan-select" disabled={!apiOnline || busy === `plan-${plan.code}` || plan.code === subscription.plan_code} onClick={() => selectPlan(plan)}>{plan.code === subscription.plan_code ? 'Выбран' : 'Выбрать для демо'}</button></article>)}</div>
  </section>;
}

const roleLabels = { owner: 'Владелец', manager: 'Управляющий', technician: 'Техник', employee: 'Сотрудник', viewer: 'Наблюдатель' };

function TeamPage({ platform, onChanged, apiOnline }) {
  const [busy, setBusy] = useState(0);
  const [invite, setInvite] = useState({ email: '', role: 'viewer' });
  const [inviteToken, setInviteToken] = useState('');
  const [message, setMessage] = useState('');
  async function changeRole(member, role) {
    setBusy(member.membership_id);
    try { onChanged(await updateMemberRole(member.membership_id, role)); setMessage('Роль сотрудника обновлена.'); }
    catch (error) { setMessage(error.message); }
    finally { setBusy(0); }
  }
  async function inviteMember(event) {
    event.preventDefault(); setBusy(-1); setMessage(''); setInviteToken('');
    try {
      const result = await createInvitation(invite.email, invite.role);
      onChanged(result.platform); setInviteToken(result.activation_token); setInvite({ email: '', role: 'viewer' });
      setMessage('Приглашение создано. Передайте сотруднику код активации по защищённому каналу.');
    } catch (error) { setMessage(error.message); }
    finally { setBusy(0); }
  }
  return <section className="content-stack"><div className="section-intro"><h2>Команда и роли</h2><p>Доступ сотрудников управляется на уровне организации и фиксируется в журнале действий.</p></div><div className="team-layout"><article className="panel"><div className="panel-head"><div><span className="section-kicker">{platform.organization?.name}</span><h3>Пользователи организации</h3></div><span className="muted">{platform.team?.length || 0} человека</span></div><div className="team-list">{(platform.team || []).map(member => <div className="team-row" key={member.membership_id}><div className="member-avatar">{member.name.split(' ').map(part => part[0]).slice(0, 2).join('')}</div><div><strong>{member.name}</strong><p>{member.email}</p></div><select disabled={!apiOnline || busy === member.membership_id || member.role === 'owner'} value={member.role} onChange={e => changeRole(member, e.target.value)}>{Object.entries(roleLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></div>)}</div></article><article className="panel"><div className="panel-head"><div><span className="section-kicker">ПРИГЛАШЕНИЕ</span><h3>Добавить сотрудника</h3></div></div><form className="module-form" onSubmit={inviteMember}><label>Электронная почта<input required type="email" value={invite.email} onChange={event => setInvite(current => ({ ...current, email: event.target.value }))} placeholder="employee@farm.ru" /></label><label>Роль<select value={invite.role} onChange={event => setInvite(current => ({ ...current, role: event.target.value }))}>{Object.entries(roleLabels).filter(([value]) => value !== 'owner').map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select></label><button className="primary-action" disabled={!apiOnline || busy === -1}>{busy === -1 ? 'Создаём…' : 'Создать приглашение'}</button></form>{inviteToken && <div className="activation-token"><strong>Код активации</strong><code>{inviteToken}</code><small>Действует 7 дней и показывается только сейчас.</small></div>}<div className="pending-invites">{(platform.invitations || []).map(item => <div key={item.id}><span>{item.email}</span><small>{roleLabels[item.role]} · до {new Date(item.expires_at).toLocaleDateString('ru-RU')}</small></div>)}</div></article></div><article className="panel"><div className="panel-head"><div><span className="section-kicker">АУДИТ</span><h3>Последние действия</h3></div></div><div className="audit-list">{(platform.audit || []).map(item => <div className="audit-row" key={item.id}><span className="event-icon info"><Icon name="activity" size={16} /></span><div><strong>{item.details}</strong><p>{item.actor}</p></div><time>{item.time}</time></div>)}</div></article>{message && <p className="settings-message">{message}</p>}</section>;
}

function Settings({ settings, onSaved, apiOnline }) {
  const [form, setForm] = useState(settings);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState('');

  useEffect(() => setForm(settings), [settings]);

  function patch(key, value) {
    setForm(current => ({ ...current, [key]: value }));
  }

  async function submit() {
    if (!apiOnline) {
      setMessage('Сначала запустите сервер и базу данных.');
      return;
    }
    setSaving(true);
    setMessage('');
    try {
      const saved = await saveSettings({
        name: form.name,
        timezone: form.timezone,
        refresh_seconds: Number(form.refresh_seconds),
        critical_alerts: Boolean(form.critical_alerts),
        temp_threshold: Number(form.temp_threshold),
      });
      onSaved(saved);
      setMessage('Настройки сохранены в PostgreSQL.');
    } catch (error) {
      setMessage('Не удалось сохранить настройки. Проверьте сервер.');
    } finally {
      setSaving(false);
    }
  }

  return <section className="content-stack"><div className="section-intro"><h2>Настройки системы</h2><p>Параметры фермы теперь сохраняются через FastAPI в PostgreSQL.</p></div><div className="settings-grid"><article className="panel settings-card"><h3>Основные параметры</h3><label>Название объекта<input value={form.name || ''} onChange={e => patch('name', e.target.value)} /></label><label>Часовой пояс<select value={form.timezone || 'Москва (UTC+3)'} onChange={e => patch('timezone', e.target.value)}><option>Москва (UTC+3)</option></select></label><label>Период обновления<select value={String(form.refresh_seconds || 10)} onChange={e => patch('refresh_seconds', Number(e.target.value))}><option value="10">10 секунд</option><option value="30">30 секунд</option><option value="60">60 секунд</option></select></label></article><article className="panel settings-card"><h3>Уведомления</h3><div className="toggle-row"><div><strong>Критические события</strong><p>Показывать предупреждения в интерфейсе</p></div><button className={`toggle ${form.critical_alerts ? 'on' : ''}`} onClick={() => patch('critical_alerts', !form.critical_alerts)} aria-label="Критические события"><span /></button></div><label>Порог температуры<input type="number" step="0.1" value={form.temp_threshold ?? 27} onChange={e => patch('temp_threshold', e.target.value)} /></label><button className="save-btn" onClick={submit} disabled={saving}>{saving ? 'Сохранение…' : 'Сохранить в PostgreSQL'}</button>{message && <p className="settings-message">{message}</p>}</article></div></section>;
}

export default function Dashboard() {
  const [page, setPage] = useState('Главная');
  const [menu, setMenu] = useState(false);
  const [data, setData] = useState(fallbackState);
  const [apiOnline, setApiOnline] = useState(false);
  const [realtimeOnline, setRealtimeOnline] = useState(false);
  const [authenticated, setAuthenticated] = useState(false);
  const [authReady, setAuthReady] = useState(false);
  const [authLoading, setAuthLoading] = useState(false);
  const [authMessage, setAuthMessage] = useState('');
  const [sessionVersion, setSessionVersion] = useState(0);

  const loadData = useCallback(async () => {
    if (!getAccessToken()) return;
    try {
      const response = await fetchDashboard();
      setData(response);
      setApiOnline(true);
      setAuthenticated(true);
    } catch (error) {
      setApiOnline(false);
      if (error instanceof ApiError && error.status === 401) {
        clearAuthSession();
        setAuthenticated(false);
        setAuthMessage('Сессия завершена. Войдите снова.');
      }
    }
  }, [sessionVersion]);

  useEffect(() => {
    if (getAccessToken()) {
      setAuthenticated(true);
      loadData().finally(() => setAuthReady(true));
    } else {
      setAuthReady(true);
    }
  }, [loadData]);

  useEffect(() => {
    const unauthorized = () => {
      clearAuthSession(); setAuthenticated(false); setApiOnline(false); setRealtimeOnline(false);
      setAuthMessage('Сессия завершена. Войдите снова.');
    };
    window.addEventListener('specagro:unauthorized', unauthorized);
    return () => window.removeEventListener('specagro:unauthorized', unauthorized);
  }, []);

  useEffect(() => {
    if (!authenticated || !getAccessToken()) return undefined;
    let socket;
    let reconnectTimer;
    let refreshTimer;
    let closedByEffect = false;

    const connect = () => {
      socket = new WebSocket(buildWebsocketUrl(), buildWebsocketProtocols());
      socket.onopen = () => setRealtimeOnline(true);
      socket.onmessage = event => {
        try {
          const message = JSON.parse(event.data);
          if (message.type === 'telemetry') { clearTimeout(refreshTimer); refreshTimer = setTimeout(loadData, 180); }
        } catch (error) {
          // Ignore malformed realtime messages and keep the connection alive.
        }
      };
      socket.onerror = () => setRealtimeOnline(false);
      socket.onclose = () => {
        setRealtimeOnline(false);
        if (!closedByEffect) reconnectTimer = setTimeout(connect, 3000);
      };
    };

    connect();
    return () => {
      closedByEffect = true;
      clearTimeout(reconnectTimer);
      clearTimeout(refreshTimer);
      if (socket) socket.close();
    };
  }, [authenticated, loadData, sessionVersion]);

  useEffect(() => {
    if (!authenticated) return undefined;
    const seconds = Number(data.farm?.refresh_seconds || 10);
    const timer = setInterval(loadData, Math.max(seconds, 5) * 1000);
    return () => clearInterval(timer);
  }, [authenticated, data.farm?.refresh_seconds, loadData]);

  async function handleLogin(email, password) {
    setAuthLoading(true); setAuthMessage('');
    try {
      const response = await login(email, password);
      setAuthSession(response.access_token, response.platform);
      setAuthenticated(true); setApiOnline(true);
      if (response.platform) setData(current => ({ ...current, platform: response.platform }));
      setSessionVersion(value => value + 1);
    } catch (error) {
      setAuthenticated(false);
      setAuthMessage(error.message === 'Failed to fetch' ? 'Сервер не отвечает. Запустите полную систему и повторите вход.' : error.message);
    } finally { setAuthLoading(false); setAuthReady(true); }
  }

  function handleLogout() {
    clearAuthSession(); setAuthenticated(false); setApiOnline(false); setRealtimeOnline(false);
    setData(fallbackState); setPage('Главная'); setAuthMessage('Вы вышли из системы.');
  }

  function handleFarmChange(farmId) {
    setActiveFarmId(farmId); setRealtimeOnline(false); setSessionVersion(value => value + 1);
  }

  function onSettingsSaved(settings) {
    setData(current => ({ ...current, farm: { ...current.farm, ...settings } }));
  }

  function onPlatformChanged(platform) {
    setData(current => ({ ...current, platform }));
  }

  if (!authReady) return <div className="auth-loading"><span className="pulse" /> Загружаем систему…</div>;
  if (!authenticated) return <AuthScreen onLogin={handleLogin} serverMessage={authMessage} loading={authLoading} />;

  const platform = data.platform || fallbackState.platform;
  const devices = data.devices || fallbackDevices;

  const content = page === 'Главная'
    ? <Overview data={data} onOpenEvents={() => setPage('События')} />
    : (page === 'Кормление' || page === 'Техника') ? <FeedingPage key={`${platform.farm_id}-${page}`} equipmentView={page === 'Техника'} platform={platform} />
    : page === 'Микроклимат' ? <ClimatePage data={data} />
      : page === 'Мониторинг' ? <Monitoring devices={devices} />
        : page === 'Оборудование' ? <EquipmentPage platform={platform} devices={devices} onChanged={onPlatformChanged} apiOnline={apiOnline} />
          : page === 'Вентиляция' ? <VentilationPage platform={platform} onChanged={onPlatformChanged} apiOnline={apiOnline} />
            : page === 'Сотрудники' ? <StaffPage platform={platform} onChanged={onPlatformChanged} apiOnline={apiOnline} />
              : page === 'SMS-уведомления' ? <SmsPage platform={platform} onChanged={onPlatformChanged} apiOnline={apiOnline} />
                : page === 'События' ? <EventsPage events={data.events || fallbackEvents} />
                  : page === 'Аналитика' ? <Analytics comfortTrend={data.comfort_trend || fallbackState.comfort_trend} analytics={data.analytics || fallbackState.analytics} />
                    : page === 'Модули и тариф' ? <ModulesPage platform={platform} onChanged={onPlatformChanged} apiOnline={apiOnline} />
                      : page === 'Команда' ? <TeamPage platform={platform} onChanged={onPlatformChanged} apiOnline={apiOnline} />
                        : <Settings settings={data.farm || fallbackState.farm} onSaved={onSettingsSaved} apiOnline={apiOnline} />;

  return <div className="app-shell"><Sidebar active={page} onChange={setPage} open={menu} onClose={() => setMenu(false)} apiOnline={apiOnline} realtimeOnline={realtimeOnline} platform={platform} /><main className="main"><Header page={page} onMenu={() => setMenu(true)} farm={data.farm || fallbackState.farm} apiOnline={apiOnline} realtimeOnline={realtimeOnline} platform={platform} onFarmChange={handleFarmChange} onLogout={handleLogout} /><div className="content">{content}</div></main></div>;
}


