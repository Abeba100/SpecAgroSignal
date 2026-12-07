'use client';

import { useMemo, useState } from 'react';
import { Icon } from './icons';

const demoMedia = {
  configured: false,
  storage_root: 'D:\\SmartFarmMedia',
  retention_days: 7,
  storage_limit_gb: 100,
  cameras: [{
    id: 'yard-01',
    name: 'Камера 01',
    zone: 'Основной коровник',
    status: 'Ожидает установки',
    tone: 'warn',
    recording_mode: 'По событию',
  }],
  items: [],
};

function MediaEmptyState({ type }) {
  const isPhoto = type === 'photo';
  return <div className="media-empty">
    <span><Icon name={isPhoto ? 'image' : 'video'} size={28} /></span>
    <strong>{isPhoto ? 'Снимков пока нет' : 'Видеофрагментов пока нет'}</strong>
    <p>{isPhoto
      ? 'После установки камеры здесь появятся снимки по тревогам и ручные кадры.'
      : 'Система будет сохранять короткие клипы до и после события, а не бесконечный архив на диске C.'}</p>
  </div>;
}

function MediaCard({ item }) {
  return <article className="media-card">
    <div className={`media-preview ${item.type}`}>
      <Icon name={item.type === 'photo' ? 'image' : 'video'} size={28} />
      {item.duration && <span>{item.duration}</span>}
    </div>
    <div className="media-card-copy">
      <strong>{item.title}</strong>
      <p>{item.camera_name} · {item.zone}</p>
      <time>{item.time}</time>
    </div>
  </article>;
}

export default function MediaPage({ media = demoMedia }) {
  const value = { ...demoMedia, ...(media || {}) };
  const [tab, setTab] = useState('photo');
  const cameras = value.cameras?.length ? value.cameras : demoMedia.cameras;
  const items = value.items || [];
  const filtered = useMemo(() => items.filter(item => item.type === tab), [items, tab]);
  const photos = items.filter(item => item.type === 'photo').length;
  const videos = items.filter(item => item.type === 'video').length;
  const camera = cameras[0];

  return <section className="content-stack media-module">
    <div className="section-intro media-intro">
      <div>
        <span className="section-kicker">ВИДЕОНАБЛЮДЕНИЕ</span>
        <h2>Фото и видео</h2>
        <p>Отдельный модуль для визуальной проверки событий, животных и оборудования.</p>
      </div>
      <span className={`pill ${value.configured ? 'good' : 'warn'}`}>{value.configured ? 'Камера подключена' : 'Ожидает установку'}</span>
    </div>

    <div className="media-summary-grid">
      <article className="summary-card"><span>Камеры</span><strong>{cameras.length}</strong><small>{value.configured ? 'доступно в системе' : 'запланирована к покупке'}</small></article>
      <article className="summary-card"><span>Медиасобытия</span><strong>{items.length}</strong><small>{photos} фото · {videos} видео</small></article>
      <article className="summary-card"><span>Хранение</span><strong>{value.retention_days} дней</strong><small>лимит {value.storage_limit_gb} ГБ · диск D</small></article>
    </div>

    <div className="media-layout">
      <article className="panel camera-panel">
        <div className="panel-head">
          <div><span className="section-kicker">КАМЕРА</span><h3>{camera.name}</h3></div>
          <span className={`pill ${camera.tone || 'warn'}`}>{camera.status}</span>
        </div>
        <div className="camera-placeholder">
          <span className="camera-placeholder-icon"><Icon name="camera" size={38} /></span>
          <strong>{value.configured ? 'Канал настроен' : 'Камера ещё не подключена'}</strong>
          <p>{value.configured ? 'Предпросмотр появится после запуска видеошлюза.' : 'После покупки подключим её одним сетевым кабелем к PoE-коммутатору.'}</p>
        </div>
        <div className="camera-meta">
          <span><small>Зона</small><b>{camera.zone}</b></span>
          <span><small>Запись</small><b>{camera.recording_mode}</b></span>
          <span><small>Архив</small><b>{value.storage_root}</b></span>
        </div>
      </article>

      <article className="panel media-feed-panel">
        <div className="media-tabs" role="tablist" aria-label="Тип медиаматериалов">
          <button className={tab === 'photo' ? 'active' : ''} onClick={() => setTab('photo')}><Icon name="image" size={16} /> Фото <b>{photos}</b></button>
          <button className={tab === 'video' ? 'active' : ''} onClick={() => setTab('video')}><Icon name="video" size={16} /> Видео <b>{videos}</b></button>
        </div>
        <div className="media-feed">
          {filtered.length ? filtered.map(item => <MediaCard item={item} key={item.id} />) : <MediaEmptyState type={tab} />}
        </div>
      </article>
    </div>

    <article className="panel media-flow-panel">
      <div className="panel-head"><div><span className="section-kicker">КАК БУДЕТ РАБОТАТЬ</span><h3>Путь медиасобытия</h3></div><span className="muted">Без постоянной записи на системный диск</span></div>
      <div className="media-flow">
        <span><b>1</b><strong>Камера</strong><small>видит зону</small></span>
        <i>→</i>
        <span><b>2</b><strong>Событие</strong><small>датчик или оператор</small></span>
        <i>→</i>
        <span><b>3</b><strong>Кадр и клип</strong><small>до и после тревоги</small></span>
        <i>→</i>
        <span><b>4</b><strong>Карточка</strong><small>в этом разделе</small></span>
      </div>
    </article>
  </section>;
}
