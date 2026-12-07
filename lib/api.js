export const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || '';

const TOKEN_KEY = 'specagro_access_token';
const FARM_KEY = 'specagro_active_farm';

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

function storage() {
  return typeof window === 'undefined' ? null : window.localStorage;
}

export function getAccessToken() {
  return storage()?.getItem(TOKEN_KEY) || '';
}

export function getActiveFarmId() {
  const value = storage()?.getItem(FARM_KEY);
  return value ? Number(value) : null;
}

export function setActiveFarmId(farmId) {
  if (farmId) storage()?.setItem(FARM_KEY, String(farmId));
  else storage()?.removeItem(FARM_KEY);
}

export function setAuthSession(accessToken, platform) {
  storage()?.setItem(TOKEN_KEY, accessToken);
  if (platform?.farm_id) setActiveFarmId(platform.farm_id);
}

export function clearAuthSession() {
  storage()?.removeItem(TOKEN_KEY);
  storage()?.removeItem(FARM_KEY);
}

export function buildWebsocketUrl() {
  const base = process.env.NEXT_PUBLIC_WS_URL || `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/ws`;
  const url = new URL(base);
  const farmId = getActiveFarmId();
  if (farmId) url.searchParams.set('farm_id', String(farmId));
  return url.toString();
}

export function buildWebsocketProtocols() {
  const token = getAccessToken();
  return token ? ['specagro', `bearer.${token}`] : ['specagro'];
}

export async function apiRequest(path, options = {}) {
  const { publicRequest = false, ...fetchOptions } = options;
  const token = getAccessToken();
  const farmId = getActiveFarmId();
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...fetchOptions,
    headers: {
      'Content-Type': 'application/json',
      ...(!publicRequest && token ? { Authorization: `Bearer ${token}` } : {}),
      ...(!publicRequest && farmId ? { 'X-Farm-Id': String(farmId) } : {}),
      ...(fetchOptions.headers || {})
    },
    cache: 'no-store'
  });

  if (!response.ok) {
    let message = `Ошибка сервера ${response.status}`;
    try {
      const payload = await response.json();
      message = payload.detail || payload.message || message;
    } catch {
      message = (await response.text()) || message;
    }
    if (response.status === 401 && typeof window !== 'undefined') {
      window.dispatchEvent(new CustomEvent('specagro:unauthorized'));
    }
    throw new ApiError(message, response.status);
  }

  return response.status === 204 ? null : response.json();
}

export function login(email, password) {
  return apiRequest('/api/v1/auth/login', {
    method: 'POST', publicRequest: true, body: JSON.stringify({ email, password })
  });
}

export function fetchCurrentUser() {
  return apiRequest('/api/v1/auth/me');
}

export function acceptInvitation(payload) {
  return apiRequest('/api/v1/auth/accept-invitation', {
    method: 'POST', publicRequest: true, body: JSON.stringify(payload)
  });
}

export function fetchDashboard() { return apiRequest('/api/v1/dashboard'); }
export function fetchZone(zoneId) { return apiRequest(`/api/v1/zones/${zoneId}`); }
export function fetchDevice(deviceId) { return apiRequest(`/api/v1/devices/${deviceId}`); }
export function fetchPlatformContext() { return apiRequest('/api/v1/platform/context'); }

export function updateModule(featureCode, enabled) {
  return apiRequest(`/api/v1/platform/modules/${featureCode}`, { method: 'PUT', body: JSON.stringify({ enabled }) });
}

export function changeSubscription(planCode) {
  return apiRequest('/api/v1/platform/subscription', { method: 'PUT', body: JSON.stringify({ plan_code: planCode }) });
}

export function createInvitation(email, role) {
  return apiRequest('/api/v1/platform/invitations', { method: 'POST', body: JSON.stringify({ email, role }) });
}

export function updateMemberRole(membershipId, role) {
  return apiRequest(`/api/v1/platform/members/${membershipId}/role`, { method: 'PUT', body: JSON.stringify({ role }) });
}

export function updateMetricConfig(code, payload) {
  return apiRequest(`/api/v1/platform/metrics/${code}`, { method: 'PUT', body: JSON.stringify(payload) });
}

export function createModuleAction(moduleCode, action, value = '') {
  return apiRequest(`/api/v1/modules/${moduleCode}/actions`, { method: 'POST', body: JSON.stringify({ action, value: String(value) }) });
}

export function updateEquipmentTask(taskId, status) {
  return apiRequest(`/api/v1/modules/equipment/tasks/${taskId}`, { method: 'PUT', body: JSON.stringify({ status }) });
}

export function provisionDevice(deviceId, hardwareId, rotateKey = false) {
  return apiRequest(`/api/v1/platform/devices/${deviceId}/provision`, {
    method: 'POST', body: JSON.stringify({ hardware_id: hardwareId, rotate_key: rotateKey })
  });
}

export function updateDeviceChannel(channelId, payload) {
  return apiRequest(`/api/v1/platform/device-channels/${channelId}`, { method: 'PUT', body: JSON.stringify(payload) });
}

export function createPresenceEvent(payload) {
  return apiRequest('/api/v1/modules/staff/presence', { method: 'POST', body: JSON.stringify(payload) });
}

export function createSmsRecipient(payload) {
  return apiRequest('/api/v1/modules/sms/recipients', { method: 'POST', body: JSON.stringify(payload) });
}

export function saveSettings(payload) {
  return apiRequest('/api/v1/settings', { method: 'PUT', body: JSON.stringify(payload) });
}
