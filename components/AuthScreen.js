'use client';

import { useState } from 'react';
import { Icon } from './icons';

export default function AuthScreen({ onLogin, serverMessage = '', loading = false }) {
  const demo = process.env.NEXT_PUBLIC_DEMO_ENABLED === 'true';
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);

  async function submit(event) {
    event.preventDefault();
    await onLogin(email.trim(), password);
  }

  return <main className="auth-shell">
    <section className="auth-story">
      <div className="auth-brand"><span>С</span><div><strong>СпецАгроСигнал</strong><small>Интеллектуальная ферма</small></div></div>
      <div className="auth-copy"><p className="section-kicker">ЕДИНАЯ ПЛАТФОРМА</p><h1>Ферма под контролем.<br />В любом масштабе.</h1><p>Микроклимат, оборудование, вентиляция, сотрудники и критические уведомления в одном защищённом пространстве.</p><div className="auth-features"><span><Icon name="sensor" /> Телеметрия в реальном времени</span><span><Icon name="shield" /> Роли и права доступа</span><span><Icon name="layers" /> Модули по подписке</span></div></div>
      <small className="auth-version">Версия 15 · ESP32 / Tulip / Digi-Star</small>
    </section>
    <section className="auth-panel">
      <form className="auth-card" onSubmit={submit}>
        <span className="auth-icon"><Icon name="lock" size={24} /></span>
        <h2>Вход в систему</h2><p>Используйте учётную запись вашей организации.</p>
        <label>Электронная почта<input autoComplete="username" type="email" required value={email} onChange={event => setEmail(event.target.value)} /></label>
        <label>Пароль<div className="password-field"><input autoComplete="current-password" type={showPassword ? 'text' : 'password'} required minLength="8" value={password} onChange={event => setPassword(event.target.value)} /><button type="button" onClick={() => setShowPassword(value => !value)}>{showPassword ? 'Скрыть' : 'Показать'}</button></div></label>
        <button className="auth-submit" disabled={loading}>{loading ? 'Проверяем…' : 'Войти'}</button>
        {serverMessage && <div className="auth-error"><Icon name="alert" size={17} />{serverMessage}</div>}
        {demo && <div className="demo-access"><strong>Демонстрационная ферма · СпецАгроСигнал</strong><button type="button" className="secondary-btn" onClick={()=>{setEmail('demo@specagrosignal.local');setPassword('DemoTulip2026!');}}>Заполнить демонстрационный доступ</button><small>Полная система с работающими прежними модулями и реалистичным кормлением Tulip / Digi-Star без оборудования.</small></div>}
      </form>
    </section>
  </main>;
}
