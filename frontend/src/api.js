const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

export function getToken() {
  return localStorage.getItem('findit_token') || '';
}

export function setToken(token) {
  if (token) {
    localStorage.setItem('findit_token', token);
  } else {
    localStorage.removeItem('findit_token');
  }
}

export function resolveImageUrl(url) {
  if (!url) return '';
  if (url.startsWith('http://') || url.startsWith('https://')) return url;
  return `${API_BASE}${url}`;
}

async function request(path, options = {}) {
  const token = getToken();
  const headers = { ...(options.headers || {}) };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  const isFormData = options.body instanceof FormData;
  if (!isFormData && options.body && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  const text = await res.text();
  let data = {};
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { error: text || 'Unexpected server response' };
  }

  if (!res.ok) {
    const err = new Error(data.error || `Request failed (${res.status})`);
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}

export const api = {
  health: () => request('/api/health'),
  register: (payload) => request('/api/auth/register', { method: 'POST', body: JSON.stringify(payload) }),
  login: (payload) => request('/api/auth/login', { method: 'POST', body: JSON.stringify(payload) }),
  me: () => request('/api/auth/me'),

  dashboard: () => request('/api/dashboard'),
  history: () => request('/api/history'),

  analyzeImage: (formDataOrPayload) =>
    request('/api/ai/analyze', {
      method: 'POST',
      body: formDataOrPayload instanceof FormData ? formDataOrPayload : JSON.stringify(formDataOrPayload),
    }),

  listReports: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '' && v !== 'All') {
        qs.set(k, String(v));
      }
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request(`/api/reports${suffix}`);
  },
  getReport: (id) => request(`/api/reports/${id}`),
  createReport: (formDataOrPayload) =>
    request('/api/reports', {
      method: 'POST',
      body: formDataOrPayload instanceof FormData ? formDataOrPayload : JSON.stringify(formDataOrPayload),
    }),
  rescanReport: (id) => request(`/api/reports/${id}/rescan`, { method: 'POST' }),

  listMatches: () => request('/api/matches'),
  claimFoundItem: (payload) => request('/api/matches/claim', { method: 'POST', body: JSON.stringify(payload) }),
  getVerification: (matchId) => request(`/api/verifications/${matchId}`),
  submitVerification: (matchId, answers) =>
    request(`/api/verifications/${matchId}/submit`, {
      method: 'POST',
      body: JSON.stringify({ answers }),
    }),
  disputeMatch: (matchId, reason) =>
    request(`/api/matches/${matchId}/dispute`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }),

  listNotifications: () => request('/api/notifications'),
  markNotificationRead: (id) => request(`/api/notifications/${id}/read`, { method: 'PATCH' }),
  markAllNotificationsRead: () => request('/api/notifications/read-all', { method: 'POST' }),

  adminOverview: () => request('/api/admin/overview'),
  adminResolveMatch: (matchId, action, adminNotes) =>
    request(`/api/admin/matches/${matchId}/resolve`, {
      method: 'POST',
      body: JSON.stringify({ action, admin_notes: adminNotes }),
    }),
  adminUpdateReportStatus: (reportId, status) =>
    request(`/api/admin/reports/${reportId}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    }),
  adminDeleteReport: (reportId) => request(`/api/admin/reports/${reportId}`, { method: 'DELETE' }),
  adminUpdateUser: (uid, updates) =>
    request(`/api/admin/users/${uid}`, {
      method: 'PATCH',
      body: JSON.stringify(updates),
    }),
};
