'use client';

import { useCallback, useEffect, useState } from 'react';
import { buildWebsocketProtocols, buildWebsocketUrl, fetchDevice, getAccessToken } from '../lib/api';
import { Icon } from './icons';
import { HistoryChart, metricMeta } from './ZoneDetail';

function demoHistory(base, amplitude) {
  return Array.from({ length: 24 }, (_, i) => ({ time: `${String(i).padStart(2, '0')}:00`, value: Number((base + Math.sin(i / 3) * amplitude).toFixed(1)) }));
}

function fallbackData(deviceId) {
 return {device: {id: deviceId, name: 'Датчик', zone: 'Курятник', zone_id: 1, status: 'Сервер недоступен', tone: 'warn', signal: null, last_seen_label: 'Нет данных'}, current: {temp:null, humidity:null, co2:null}, history: {temp:[], humidity:[], co2:[]}, events:[]};
}

function Pill({ tone, children }) { return <span className={`pill ${tone || 'good'}`}>{children}</span>; }

export default function DeviceDetail({ deviceId }) {
  const [data, setData] = useState(() => fallbackData(deviceId));
  const [online, setOnline] = useState(false);
  const [live, setLive] = useState(false);
  const load = useCallback(async () => { try { setData(await fetchDevice(deviceId)); setOnline(true); } catch { setOnline(false); } }, [deviceId]);
  useEffect(() => { if (!getAccessToken()) { window.location.href = '/'; return undefined; } load(); const timer = setInterval(load, 10000); return () => clearInterval(timer); }, [load]);
  useEffect(() => {
    if (!getAccessToken()) return undefined;
    const socket = new WebSocket(buildWebsocketUrl(), buildWebsocketProtocols()); let refresh;
    socket.onopen = () => setLive(true); socket.onclose = () => setLive(false); socket.onerror = () => setLive(false);
    socket.onmessage = event => { try { if (JSON.parse(event.data).type === 'telemetry') { clearTimeout(refresh); refresh = setTimeout(load, 180); } } catch {} };
    return () => { clearTimeout(refresh); socket.close(); };
  }, [load]);

  const { device, current, history, events } = data;
  return <div className="zone-page">
    <header className="zone-topbar"><a href="/" className="back-link"><Icon name="chevron" size={18} /> Мониторинг</a><div className={`connection ${online ? '' : 'offline'}`}><span className="pulse" />{live ? 'MQTT · данные в реальном времени' : online ? 'Сервер в сети' : 'Демонстрационный режим'}</div></header>
    <main className="zone-content">
      <section className="zone-title"><div><p className="eyebrow">УСТРОЙСТВО · {device.type === 'sensor' ? 'ДАТЧИК' : 'КОНТРОЛЛЕР'}</p><div className="zone-title-row"><h1>{device.name}</h1><Pill tone={device.tone}>{device.status}</Pill></div><p><a className="inline-zone-link" href={`/zones/${device.zone_id}`}>{device.zone}</a></p></div><div className="device-signal-summary"><span>Последний сигнал</span><strong>{device.last_seen_label}</strong><small>Качество связи {device.signal}%</small></div></section>
      <section className="zone-metrics device-current-grid">{Object.entries(metricMeta).map(([code, meta]) => <article className="metric-card" key={code}><div className="metric-head"><span className="metric-icon good"><Icon name={meta.icon} /></span><span className="metric-caption">Сейчас</span></div><p>{meta.label}</p><div className="metric-value">{current[code] == null ? '—' : Number(current[code]).toFixed(code === 'co2' ? 0 : 1)}<small>{meta.unit}</small></div></article>)}<article className="metric-card"><div className="metric-head"><span className={`metric-icon ${device.tone}`}><Icon name="wifi" /></span><Pill tone={device.tone}>{device.status}</Pill></div><p>Качество связи</p><div className="metric-value">{device.signal}<small>%</small></div></article></section>
      <section className="zone-charts">{Object.keys(metricMeta).map(code => <HistoryChart key={code} code={code} points={history[code]} />)}</section>
      <article className="panel device-events"><div className="panel-head"><div><span className="section-kicker">ЖУРНАЛ УСТРОЙСТВА</span><h3>Потеря и восстановление связи</h3></div></div><div className="event-list">{events.length ? events.map(event => <div className="event-row" key={event.id}><span className={`event-icon ${event.severity}`}><Icon name={event.severity === 'warning' ? 'alert' : event.severity === 'success' ? 'check' : 'activity'} size={17} /></span><div><strong>{event.title}</strong><p>{event.description}</p></div><time>{event.time}</time></div>) : <p className="empty-state">Событий этого устройства пока нет.</p>}</div></article>
    </main>
  </div>;
}

