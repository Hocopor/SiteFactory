const API_URL = process.env.EXPO_PUBLIC_API_URL || 'http://localhost:8000';
let accessToken = process.env.EXPO_PUBLIC_API_TOKEN || '';

export function setAccessToken(token: string) {
  accessToken = token;
}

export function clearAccessToken() {
  accessToken = '';
}

export function hasAccessToken() {
  return !!accessToken;
}

function headers(extra?: Record<string, string>) {
  return {
    ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
    ...extra,
  };
}

async function unwrap(res: Response, message: string) {
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || message);
  }
  return res.json();
}

export async function login(username: string, password: string) {
  const res = await fetch(`${API_URL}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  });
  const data = await unwrap(res, 'Не удалось войти');
  setAccessToken(data.access_token || '');
  return data;
}

export async function logout() {
  try {
    await fetch(`${API_URL}/auth/logout`, { method: 'POST', headers: headers() });
  } finally {
    clearAccessToken();
  }
}

export async function getProjects() {
  const res = await fetch(`${API_URL}/projects`, { headers: headers() });
  return unwrap(res, 'Не удалось загрузить проекты');
}

export async function createProject(payload: { title: string; slug: string; description?: string; provider_default?: string; style_preset?: string }) {
  const res = await fetch(`${API_URL}/projects`, {
    method: 'POST',
    headers: headers({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(payload),
  });
  return unwrap(res, 'Не удалось создать проект');
}

export async function getProject(id: string | number) {
  const res = await fetch(`${API_URL}/projects/${id}`, { headers: headers() });
  return unwrap(res, 'Не удалось загрузить проект');
}

export async function getProjectOverview(id: string | number) {
  const res = await fetch(`${API_URL}/projects/${id}/overview`, { headers: headers() });
  return unwrap(res, 'Не удалось загрузить overview');
}

export async function getProjectSummary(id: string | number) {
  const res = await fetch(`${API_URL}/projects/${id}/site-summary`, { headers: headers() });
  return unwrap(res, 'Не удалось загрузить summary');
}

export async function getMessages(id: string | number) {
  const res = await fetch(`${API_URL}/projects/${id}/messages`, { headers: headers() });
  return unwrap(res, 'Не удалось загрузить сообщения');
}

export async function getRuns(id: string | number) {
  const res = await fetch(`${API_URL}/projects/${id}/runs`, { headers: headers() });
  return unwrap(res, 'Не удалось загрузить run-ы');
}

export async function getAssets(id: string | number) {
  const res = await fetch(`${API_URL}/projects/${id}/assets`, { headers: headers() });
  return unwrap(res, 'Не удалось загрузить ассеты');
}

export async function getAssetSlots(id: string | number) {
  const res = await fetch(`${API_URL}/projects/${id}/asset-slots`, { headers: headers() });
  return unwrap(res, 'Не удалось загрузить слоты');
}

export async function getRunEvents(runId: string | number) {
  const res = await fetch(`${API_URL}/runs/${runId}/events`, { headers: headers() });
  return unwrap(res, 'Не удалось загрузить события run-а');
}

export async function createRun(id: string | number, payload: { prompt: string; provider?: string; channel?: string; type?: string; requires_approval?: boolean; asset_ids?: number[] }) {
  const res = await fetch(`${API_URL}/projects/${id}/runs/edit`, {
    method: 'POST',
    headers: headers({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ channel: 'mobile', type: 'edit', ...payload }),
  });
  return unwrap(res, 'Не удалось создать run');
}

export async function approveRun(id: string | number) {
  const res = await fetch(`${API_URL}/runs/${id}/approve`, { method: 'POST', headers: headers() });
  return unwrap(res, 'Не удалось утвердить run');
}

export async function retryRun(id: string | number) {
  const res = await fetch(`${API_URL}/runs/${id}/retry`, { method: 'POST', headers: headers() });
  return unwrap(res, 'Не удалось перезапустить run');
}

export async function rollbackProject(id: string | number) {
  const res = await fetch(`${API_URL}/projects/${id}/rollback`, { method: 'POST', headers: headers() });
  return unwrap(res, 'Не удалось откатить проект');
}

export async function uploadAsset(projectId: string | number, asset: { uri: string; name: string; mimeType?: string; slotName?: string; description?: string }) {
  const form = new FormData();
  form.append('file', {
    uri: asset.uri,
    name: asset.name,
    type: asset.mimeType || 'application/octet-stream',
  } as any);
  if (asset.slotName) form.append('slot_name', asset.slotName);
  if (asset.description) form.append('description', asset.description);
  form.append('source_channel', 'mobile');
  const res = await fetch(`${API_URL}/projects/${projectId}/assets`, {
    method: 'POST',
    headers: headers(),
    body: form,
  });
  return unwrap(res, 'Не удалось загрузить файл');
}
