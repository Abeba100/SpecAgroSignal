'use client';

import { useEffect, useState } from 'react';
import { Icon } from './icons';
import {
  createModuleAction, createPresenceEvent, createSmsRecipient,
  provisionDevice, updateDeviceChannel, updateEquipmentTask
} from '../lib/api';

function Pill({ tone = 'good', children }) {
  return <span className={`pill ${tone}`}>{children}</span>;
}

function Notice({ tone = 'info', children }) {
  return <div className={`module-notice ${tone}`}><Icon name={tone === 'warn' ? 'alert' : 'activity'} size={18} /><span>{children}</span></div>;
}

export function ClimatePage({ data }) {
  return <section className="content-stack">
    <div className="section-intro"><h2>Микроклимат</h2><p>Единые показания в реальном времени: те же данные используются на главной, в таблице зон и в карточках датчиков.</p></div>
    <div className="metrics-grid">{(data.metrics || []).map(item => <article className="metric-card" key={item.id}><div className="metric-head"><span className={`metric-icon ${item.tone}`}><Icon name={item.icon} /></span><Pill tone={item.tone}>{item.status}</Pill></div><p>{item.label}</p><div className="metric-value">{item.value}<small>{item.unit}</small></div><span className="metric-delta">{item.delta}</span></article>)}</div>
    <article className="panel zones-panel"><div className="panel-head"><div><span className="section-kicker">ПОМЕЩЕНИЯ</span><h3>Контроль по зонам</h3></div><span className="muted">Расчёт по актуальным источникам</span></div><div className="module-zone-grid">{(data.zones || []).map(zone => <a href={`/zones/${zone.id}`} className="module-zone-card" key={zone.id}><div><strong>{zone.name}</strong><span>{zone.sensor_count || 0} устройств</span></div><b>{zone.temp}</b><Pill tone={zone.tone}>{zone.status}</Pill></a>)}</div></article>
  </section>;
}

const taskLabels = { planned: 'Запланировано', in_progress: 'В работе', completed: 'Готово' };

export function EquipmentPage({ platform, devices, onChanged, apiOnline }) {
  const moduleData = platform.module_data?.equipment || { online: 0, provisioned: 0, registry: [], tasks: [] };
  const [busy, setBusy] = useState('');
  const [message, setMessage] = useState('');
  const [provisioning, setProvisioning] = useState(null);

  async function changeTask(taskId, status) {
    setBusy(`task-${taskId}`); setMessage('');
    try { onChanged(await updateEquipmentTask(taskId, status)); setMessage('Статус обслуживания обновлён.'); }
    catch (error) { setMessage(error.message); }
    finally { setBusy(''); }
  }

  async function diagnostics() {
    setBusy('diagnostics'); setMessage('');
    try { onChanged(await createModuleAction('equipment_monitoring', 'diagnostics', 'all_devices')); setMessage('Тестовая диагностика зарегистрирована в журнале.'); }
    catch (error) { setMessage(error.message); }
    finally { setBusy(''); }
  }

  async function prepareNode(node, rotateKey = false) {
    setBusy(`node-${node.id}`); setMessage('');
    try {
      const result = await provisionDevice(node.device_id, node.hardware_id, rotateKey);
      setProvisioning(result);
      onChanged(result.platform);
      setMessage(rotateKey ? 'Новый ключ выпущен. Старый ключ больше не принимается.' : 'Конфигурация ESP32 подготовлена.');
    } catch (error) { setMessage(error.message); }
    finally { setBusy(''); }
  }

  async function toggleChannel(channel) {
    setBusy(`channel-${channel.id}`); setMessage('');
    try { onChanged(await updateDeviceChannel(channel.id, { enabled: !channel.enabled })); setMessage(`Канал ${channel.code} ${channel.enabled ? 'отключён' : 'включён'}.`); }
    catch (error) { setMessage(error.message); }
    finally { setBusy(''); }
  }

  async function copyConfig() {
    if (!provisioning) return;
    const text = `#define DEVICE_ID "${provisioning.hardware_id}"\n#define DEVICE_KEY "${provisioning.device_key}"\n#define MQTT_HOST "${provisioning.mqtt_host}"\n#define MQTT_PORT ${provisioning.mqtt_port}\n#define MQTT_TOPIC "${provisioning.mqtt_topic}"`;
    await navigator.clipboard.writeText(text);
    setMessage('Настройки скопированы. Вставьте их в файл secrets.h прошивки ESP32.');
  }

  return <section className="content-stack">
    <div className="section-intro"><h2>Оборудование</h2><p>Состояние устройств, обслуживание, неисправности и ответственные сотрудники.</p></div>
    <div className="module-summary-grid"><article className="summary-card"><span>Онлайн сейчас</span><strong>{moduleData.online} / {devices.length}</strong><small>по последнему сигналу</small></article><article className="summary-card"><span>ESP32 зарегистрировано</span><strong>{moduleData.provisioned || 0}</strong><small>с индивидуальными ключами</small></article><article className="summary-card"><span>Средний сигнал</span><strong>{devices.length ? Math.round(devices.reduce((sum, item) => sum + Number(item.signal || 0), 0) / devices.length) : 0}%</strong><small>по всем устройствам</small></article></div>
    <div className="module-toolbar"><Notice>Диагностика пока программная: физическая проверка появится после подключения контроллеров.</Notice><button className="primary-action" disabled={!apiOnline || busy === 'diagnostics'} onClick={diagnostics}>{busy === 'diagnostics' ? 'Проверяем…' : 'Запустить диагностику'}</button></div>
    <article className="panel esp32-panel"><div className="panel-head"><div><span className="section-kicker">ESP32 · ПРОТОКОЛ V1</span><h3>Физические узлы и каналы</h3><p className="muted">Подписанные пакеты, защита от повторов и привязка к конкретной ферме.</p></div><Pill tone="good">Готово к прошивке</Pill></div><div className="node-registry">{moduleData.registry?.map(node => <section className="node-card" key={node.id}><div className="node-head"><span className="device-icon"><Icon name="sensor" size={19} /></span><div><strong>{node.hardware_id}</strong><p>{node.device_name} · {node.zone}</p></div><Pill tone={node.tone}>{node.status}</Pill></div><div className="node-meta"><span>Прошивка <b>{node.firmware}</b></span><span>Последний пакет <b>{node.last_seen}</b></span><span>Wi-Fi <b>{node.rssi == null ? '—' : `${node.rssi} dBm`}</b></span></div><div className="channel-list">{node.channels.map(channel => <button type="button" className={channel.enabled ? 'channel-chip enabled' : 'channel-chip'} disabled={!apiOnline || busy === `channel-${channel.id}`} onClick={() => toggleChannel(channel)} key={channel.id}><span>{channel.sensor_model}</span><strong>{channel.code}</strong><small>{channel.last_value == null ? `ждёт данные · ${channel.unit}` : `${Number(channel.last_value).toFixed(1)} ${channel.unit}`}</small></button>)}</div><div className="node-actions"><button className="compact-btn" disabled={!apiOnline || busy === `node-${node.id}`} onClick={() => prepareNode(node, false)}>Получить настройки</button><button className="text-btn danger-text" disabled={!apiOnline || busy === `node-${node.id}`} onClick={() => prepareNode(node, true)}>Сменить ключ</button></div></section>)}</div></article>
    <div className="operations-layout"><article className="panel"><div className="panel-head"><div><span className="section-kicker">ОБСЛУЖИВАНИЕ</span><h3>Задачи техников</h3></div></div><div className="task-list">{moduleData.tasks.map(task => <div className="task-row" key={task.id}><span className={`task-mark ${task.status}`}><Icon name={task.status === 'completed' ? 'check' : 'tool'} size={17} /></span><div><strong>{task.title}</strong><p>{task.assigned_to || 'Ответственный не назначен'} · до {task.due_at ? new Date(task.due_at).toLocaleDateString('ru-RU') : '—'}</p></div><select disabled={!apiOnline || busy === `task-${task.id}`} value={task.status} onChange={event => changeTask(task.id, event.target.value)}>{Object.entries(taskLabels).map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select></div>)}</div></article><article className="panel"><div className="panel-head"><div><span className="section-kicker">УСТРОЙСТВА</span><h3>Последние статусы</h3></div></div><div className="compact-device-list">{devices.slice(0, 6).map(device => <a href={`/devices/${device.id}`} key={device.id}><span className="device-icon"><Icon name={device.type === 'sensor' ? 'sensor' : 'server'} size={18} /></span><div><strong>{device.name}</strong><p>{device.zone} · сигнал {device.signal}%</p></div><Pill tone={device.tone}>{device.status}</Pill></a>)}</div></article></div>
    {provisioning && <div className="provision-backdrop" role="presentation" onClick={() => setProvisioning(null)}><article className="provision-dialog" role="dialog" aria-modal="true" onClick={event => event.stopPropagation()}><div className="panel-head"><div><span className="section-kicker">ОДНОРАЗОВАЯ НАСТРОЙКА</span><h3>{provisioning.hardware_id}</h3></div><button className="icon-btn" onClick={() => setProvisioning(null)} aria-label="Закрыть"><Icon name="close" /></button></div><p>{provisioning.warning}</p><div className="provision-values"><label>MQTT-топик<code>{provisioning.mqtt_topic}</code></label><label>Ключ устройства<code>{provisioning.device_key}</code></label></div><button className="primary-action" onClick={copyConfig}>Скопировать для secrets.h</button></article></div>}
    {message && <p className="settings-message">{message}</p>}
  </section>;
}

const modeLabels = { automatic: 'Автоматический', manual: 'Ручной', night: 'Ночной', emergency_stop: 'Аварийная остановка' };

export function VentilationPage({ platform, onChanged, apiOnline }) {
  const ventilation = platform.module_data?.ventilation || { mode: 'automatic', fan_speed: '65', commands: [] };
  const [speed, setSpeed] = useState(Number(ventilation.fan_speed || 65));
  const [busy, setBusy] = useState('');
  const [message, setMessage] = useState('');
  useEffect(() => setSpeed(Number(ventilation.fan_speed || 65)), [ventilation.fan_speed]);

  async function command(action, value) {
    setBusy(action); setMessage('');
    try { onChanged(await createModuleAction('ventilation_control', action, value)); setMessage('Команда сохранена как тестовая. Для выполнения на ферме потребуется шлюз управления.'); }
    catch (error) { setMessage(error.message); }
    finally { setBusy(''); }
  }

  return <section className="content-stack">
    <div className="section-intro"><h2>Управление вентиляцией</h2><p>Режимы, скорость вентиляторов и журнал управляющих команд.</p></div>
    <Notice tone="warn">Без подключённого промышленного шлюза команды не отправляются на физическое оборудование. Интерфейс и контроль доступа уже готовы.</Notice>
    <div className="ventilation-layout"><article className="panel control-panel"><div className="panel-head"><div><span className="section-kicker">ТЕКУЩИЙ РЕЖИМ</span><h3>{modeLabels[ventilation.mode] || ventilation.mode}</h3></div><span className="fan-visual"><Icon name="fan" size={31} /></span></div><div className="mode-grid">{['automatic', 'manual', 'night'].map(mode => <button key={mode} className={ventilation.mode === mode ? 'selected' : ''} disabled={!apiOnline || busy === 'set_mode'} onClick={() => command('set_mode', mode)}>{modeLabels[mode]}</button>)}</div><label className="speed-control"><span>Скорость вентиляторов <b>{speed}%</b></span><input type="range" min="0" max="100" value={speed} onChange={event => setSpeed(Number(event.target.value))} /></label><div className="control-actions"><button className="primary-action" disabled={!apiOnline || busy === 'fan_speed'} onClick={() => command('fan_speed', speed)}>Применить скорость</button><button className="danger-action" disabled={!apiOnline || busy === 'emergency_stop'} onClick={() => command('emergency_stop', 'all')}>Аварийная остановка</button></div></article><article className="panel"><div className="panel-head"><div><span className="section-kicker">КОМАНДЫ</span><h3>Последние действия</h3></div></div><div className="command-list">{ventilation.commands.length ? ventilation.commands.map(item => <div key={item.id}><span className="event-icon info"><Icon name="wind" size={16} /></span><div><strong>{item.action === 'set_mode' ? `Режим: ${modeLabels[item.value] || item.value}` : item.action === 'fan_speed' ? `Скорость: ${item.value}%` : 'Аварийная остановка'}</strong><p>{item.status === 'simulated' ? 'Тестовая команда' : item.status}</p></div><time>{item.time}</time></div>) : <p className="empty-state">Управляющих команд пока нет.</p>}</div></article></div>
    {message && <p className="settings-message">{message}</p>}
  </section>;
}

export function StaffPage({ platform, onChanged, apiOnline }) {
  const staff = platform.module_data?.staff || { present: [], events: [] };
  const [form, setForm] = useState({ employee_name: '', badge_id: '', event_type: 'check_in', location: 'Главный вход' });
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');

  async function submit(event) {
    event.preventDefault(); setBusy(true); setMessage('');
    try { onChanged(await createPresenceEvent(form)); setMessage('Событие присутствия зарегистрировано.'); setForm(current => ({ ...current, employee_name: '', badge_id: '' })); }
    catch (error) { setMessage(error.message); }
    finally { setBusy(false); }
  }

  return <section className="content-stack">
    <div className="section-intro"><h2>Присутствие сотрудников</h2><p>Кто находится на объекте, где выполнен вход и история перемещений по контрольным точкам.</p></div>
    <div className="staff-present-grid">{staff.present.length ? staff.present.map(item => <article className="present-card" key={item.badge_id}><div className="member-avatar">{item.name.split(' ').map(part => part[0]).slice(0, 2).join('')}</div><div><strong>{item.name}</strong><p>{item.location}</p></div><span>с {item.since}</span></article>) : <p className="empty-state">На объекте никого не зарегистрировано.</p>}</div>
    <div className="operations-layout"><article className="panel"><div className="panel-head"><div><span className="section-kicker">РУЧНАЯ РЕГИСТРАЦИЯ</span><h3>Добавить вход или выход</h3></div></div><form className="module-form" onSubmit={submit}><label>Сотрудник<input required minLength="2" value={form.employee_name} onChange={event => setForm(current => ({ ...current, employee_name: event.target.value }))} placeholder="Имя и фамилия" /></label><label>Пропуск<input required minLength="2" value={form.badge_id} onChange={event => setForm(current => ({ ...current, badge_id: event.target.value }))} placeholder="EMP-004" /></label><label>Событие<select value={form.event_type} onChange={event => setForm(current => ({ ...current, event_type: event.target.value }))}><option value="check_in">Вход</option><option value="check_out">Выход</option></select></label><label>Точка контроля<input value={form.location} onChange={event => setForm(current => ({ ...current, location: event.target.value }))} /></label><button className="primary-action" disabled={!apiOnline || busy}>{busy ? 'Сохраняем…' : 'Зарегистрировать'}</button></form></article><article className="panel"><div className="panel-head"><div><span className="section-kicker">ИСТОРИЯ</span><h3>Последние события</h3></div></div><div className="presence-list">{staff.events.map(item => <div key={item.id}><span className={`presence-direction ${item.event_type}`}><Icon name={item.event_type === 'check_in' ? 'login' : 'logout'} size={17} /></span><div><strong>{item.name}</strong><p>{item.event_type === 'check_in' ? 'Вход' : 'Выход'} · {item.location}</p></div><time>{item.time}</time></div>)}</div></article></div>
    {message && <p className="settings-message">{message}</p>}
  </section>;
}

export function SmsPage({ platform, onChanged, apiOnline }) {
  const sms = platform.module_data?.sms || { provider_connected: false, recipients: [], queued: 0 };
  const [form, setForm] = useState({ name: '', phone: '', minimum_severity: 'warning' });
  const [busy, setBusy] = useState('');
  const [message, setMessage] = useState('');

  async function addRecipient(event) {
    event.preventDefault(); setBusy('recipient'); setMessage('');
    try { onChanged(await createSmsRecipient(form)); setForm({ name: '', phone: '', minimum_severity: 'warning' }); setMessage('Получатель добавлен.'); }
    catch (error) { setMessage(error.message); }
    finally { setBusy(''); }
  }

  async function sendTest() {
    setBusy('test'); setMessage('');
    try { onChanged(await createModuleAction('sms_alerts', 'send_test', 'Проверка связи СпецАгроСигнал')); setMessage('Тестовое сообщение добавлено в очередь. Отправка начнётся после подключения SMS-провайдера.'); }
    catch (error) { setMessage(error.message); }
    finally { setBusy(''); }
  }

  return <section className="content-stack">
    <div className="section-intro"><h2>SMS-уведомления</h2><p>Критические сообщения для сотрудников даже при отсутствии мобильного интернета.</p></div>
    <Notice tone={sms.provider_connected ? 'info' : 'warn'}>{sms.provider_connected ? 'SMS-провайдер подключён.' : 'Провайдер пока не подключён: сообщения безопасно сохраняются в тестовой очереди и не списывают деньги.'}</Notice>
    <div className="module-summary-grid"><article className="summary-card"><span>Получатели</span><strong>{sms.recipients.length}</strong><small>активных контактов</small></article><article className="summary-card"><span>В очереди</span><strong>{sms.queued}</strong><small>тестовых сообщений</small></article><article className="summary-card"><span>Канал</span><strong>{sms.provider_connected ? 'Готов' : 'Тест'}</strong><small>{sms.provider_connected ? 'провайдер подключён' : 'без реальной отправки'}</small></article></div>
    <div className="operations-layout"><article className="panel"><div className="panel-head"><div><span className="section-kicker">ПОЛУЧАТЕЛИ</span><h3>Список оповещения</h3></div><button className="compact-btn" disabled={!apiOnline || busy === 'test'} onClick={sendTest}>Тест очереди</button></div><div className="recipient-list">{sms.recipients.map(item => <div key={item.id}><span className="event-icon info"><Icon name="message" size={17} /></span><div><strong>{item.name}</strong><p>{item.phone}</p></div><Pill tone="good">{item.minimum_severity === 'critical' ? 'Критические' : item.minimum_severity === 'warning' ? 'Предупреждения' : 'Все'}</Pill></div>)}</div></article><article className="panel"><div className="panel-head"><div><span className="section-kicker">НОВЫЙ КОНТАКТ</span><h3>Добавить получателя</h3></div></div><form className="module-form" onSubmit={addRecipient}><label>Имя<input required minLength="2" value={form.name} onChange={event => setForm(current => ({ ...current, name: event.target.value }))} /></label><label>Телефон<input required minLength="7" type="tel" value={form.phone} onChange={event => setForm(current => ({ ...current, phone: event.target.value }))} placeholder="+7 900 000-00-00" /></label><label>Получать<select value={form.minimum_severity} onChange={event => setForm(current => ({ ...current, minimum_severity: event.target.value }))}><option value="critical">Только критические</option><option value="warning">Предупреждения и критические</option><option value="info">Все события</option></select></label><button className="primary-action" disabled={!apiOnline || busy === 'recipient'}>{busy === 'recipient' ? 'Добавляем…' : 'Добавить контакт'}</button></form></article></div>
    {message && <p className="settings-message">{message}</p>}
  </section>;
}

