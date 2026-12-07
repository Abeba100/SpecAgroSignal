'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { buildWebsocketProtocols, buildWebsocketUrl, fetchZone, getAccessToken } from '../lib/api';
import { zones } from '../lib/data';
import { Icon } from './icons';

export const metricMeta = {
  temp: { label: 'Температура', unit: '°C', icon: 'thermometer', color: '#3d8d67' },
  humidity: { label: 'Влажность', unit: '%', icon: 'droplet', color: '#3073b7' },
  co2: { label: 'CO₂', unit: 'ppm', icon: 'wind', color: '#7959a8' },
};

function demoPoints(base, amplitude) {
  return Array.from({ length: 24 }, (_, i) => ({
    time: `${String(i).padStart(2, '0')}:00`,
    value: Number((base + Math.sin(i / 3) * amplitude).toFixed(1))
  }));
}

function fallbackDetails(zoneId) {
  return {zone: {id: zoneId, name: 'Курятник', temp: 'Нет данных', humidity: 'Нет данных', co2: null, signal: null, status: 'Сервер недоступен', tone: 'warn'}, history: {temp: [], humidity: [], co2: []}, events: [], devices: []};
}

function Pill({ tone, children }) { return <span className={`pill ${tone || 'good'}`}>{children}</span>; }

export function HistoryChart({ code, points }) {
  const meta = metricMeta[code];
  const safePoints = points || [];
  const values = safePoints.map(point => Number(point.value));
  const path = useMemo(() => {
    const min = Math.min(...values); const max = Math.max(...values); const range = max - min || 1;
    return values.map((value, index) => `${(index / Math.max(values.length - 1, 1)) * 600},${150 - ((value - min) / range) * 120}`).join(' ');
  }, [values]);
  if (!safePoints.length) return <article className="panel zone-chart-card"><h3>{meta.label}</h3><p>Нет измерений</p></article>;
  const last = values[values.length - 1];
  return <article className="panel zone-chart-card">
    <div className="panel-head"><div><span className="section-kicker">ИСТОРИЯ · 24 ЧАСА</span><h3>{meta.label}</h3></div><strong style={{ color: meta.color }}>{last}{meta.unit}</strong></div>
    <svg viewBox="0 0 600 170" preserveAspectRatio="none" className="zone-chart-svg">
      {[30, 70, 110, 150].map(y => <line key={y} x1="0" x2="600" y1={y} y2={y} className="grid-line" />)}
      <polyline points={path} fill="none" stroke={meta.color} strokeWidth="3" vectorEffect="non-scaling-stroke" />
    </svg>
    <div className="chart-labels"><span>{safePoints[0].time}</span><span>06:00</span><span>12:00</span><span>18:00</span><span>{safePoints[safePoints.length - 1].time}</span></div>
  </article>;
}

export default function ZoneDetail({ zoneId }) {
  const [data, setData] = useState(() => fallbackDetails(zoneId));
  const [apiOnline, setApiOnline] = useState(false);
  const [live, setLive] = useState(false);

  const load = useCallback(async () => {
    try { setData(await fetchZone(zoneId)); setApiOnline(true); }
    catch { setApiOnline(false); }
  }, [zoneId]);

  useEffect(() => { if (!getAccessToken()) { window.location.href = '/'; return undefined; } load(); const timer = setInterval(load, 10000); return () => clearInterval(timer); }, [load]);
  useEffect(() => {
    if (!getAccessToken()) return undefined;
    const socket = new WebSocket(buildWebsocketUrl(), buildWebsocketProtocols());
    let refresh;
    socket.onopen = () => setLive(true);
    socket.onmessage = event => { try { if (JSON.parse(event.data).type === 'telemetry') { clearTimeout(refresh); refresh = setTimeout(load, 180); } } catch {} };
    socket.onclose = () => setLive(false); socket.onerror = () => setLive(false);
    return () => { clearTimeout(refresh); socket.close(); };
  }, [load]);

  const { zone, history, events, devices } = data;
  const metrics = [
    ['temp', zone.temp], ['humidity', zone.humidity], ['co2', zone.co2 == null ? 'Нет данных' : `${zone.co2} ppm`]
  ];
  return <div className="zone-page">
    <header className="zone-topbar"><a href="/" className="back-link"><Icon name="chevron" size={18} /> Главная</a><div className={`connection ${apiOnline ? '' : 'offline'}`}><span className="pulse" />{live ? 'MQTT · данные в реальном времени' : apiOnline ? 'Сервер в сети' : 'Демонстрационный режим'}</div></header>
    <main className="zone-content">
      <section className="zone-title"><div><p className="eyebrow">ФЕРМА №1 · ДЕТАЛЬНЫЙ МОНИТОРИНГ</p><div className="zone-title-row"><h1>{zone.name}</h1><Pill tone={zone.tone}>{zone.status}</Pill></div><p>Показания, оборудование и события выбранного помещения.</p></div><div className="updated"><span className="status-dot" /> Обновляется автоматически</div></section>
      <section className="zone-metrics">
        {metrics.map(([code, value]) => <article className="metric-card" key={code}><div className="metric-head"><span className={`metric-icon ${zone.tone}`}><Icon name={metricMeta[code].icon} /></span><span className="metric-caption">{code === 'temp' && zone.sensor_count > 1 ? `Медиана · ${zone.sensor_count} устройства` : 'Сейчас'}</span></div><p>{metricMeta[code].label}</p><div className="metric-value">{value}</div>{code === 'temp' && zone.sensor_count > 1 && <span className="metric-delta">Диапазон {Number(zone.temp_min).toFixed(1)}–{Number(zone.temp_max).toFixed(1)}°C</span>}</article>)}
        <article className="metric-card"><div className="metric-head"><span className="metric-icon good"><Icon name="sensor" /></span><Pill tone={zone.signal >= 75 ? 'good' : 'warn'}>{zone.signal == null ? 'USB / нет оценки Wi-Fi' : zone.signal >= 75 ? 'Стабильно' : 'Контроль'}</Pill></div><p>Качество связи</p><div className="metric-value">{zone.signal ?? '—'}<small>%</small></div></article>
      </section>
      <section className="zone-charts">{Object.keys(metricMeta).map(code => <HistoryChart key={code} code={code} points={history[code]} />)}</section>
      <section className="zone-lower">
        <article className="panel"><div className="panel-head"><div><span className="section-kicker">ОБОРУДОВАНИЕ</span><h3>Датчики и контроллеры</h3></div><span className="muted">{devices.length} устройств</span></div><div className="zone-device-list">{devices.map(device => <a href={`/devices/${device.id}`} className="zone-device" key={device.id}><span className="device-icon"><Icon name={device.type === 'sensor' ? 'sensor' : 'server'} /></span><div><strong>{device.name}</strong><p>{device.type === 'sensor' ? 'Датчик' : 'Контроллер'} · связь {device.signal == null ? 'USB' : `${device.signal}%`} · {device.last_seen_label || 'нет данных'}</p></div><Pill tone={device.tone}>{device.status}</Pill></a>)}</div></article>
        <article className="panel"><div className="panel-head"><div><span className="section-kicker">ЖУРНАЛ ЗОНЫ</span><h3>История событий</h3></div></div><div className="event-list">{events.length ? events.map(event => <div className="event-row" key={event.id}><span className={`event-icon ${event.severity}`}><Icon name={event.severity === 'warning' ? 'alert' : event.severity === 'success' ? 'check' : 'activity'} size={17} /></span><div><strong>{event.title}</strong><p>{event.description}</p></div><time>{event.time}</time></div>) : <p className="empty-state">Событий в этой зоне пока нет.</p>}</div></article>
      </section>
    </main>
  </div>;
}

