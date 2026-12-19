const API_BASE = import.meta.env.VITE_API_BASE || '/api';
const TOKEN_KEY = 'codetrack_token';

export function getAuthToken() {
  try {
    return localStorage.getItem(TOKEN_KEY) || '';
  } catch {
    return '';
  }
}

export function setAuthToken(token) {
  try {
    if (token) {
      localStorage.setItem(TOKEN_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_KEY);
    }
  } catch {
    // ignore storage failures
  }
}

function authHeaders(extra = {}) {
  const token = getAuthToken();
  return token ? { Authorization: `Bearer ${token}`, ...extra } : { ...extra };
}

function notifyUnauthorized() {
  setAuthToken('');
  try {
    window.dispatchEvent(new CustomEvent('codetrack:unauthorized'));
  } catch {
    // ignore outside browser
  }
}

async function parseErrorDetail(res, fallback) {
  let detail = fallback;
  try {
    const data = await res.json();
    if (typeof data?.detail === 'string') {
      detail = data.detail;
    } else if (Array.isArray(data?.detail)) {
      detail = data.detail.map((e) => e.msg || JSON.stringify(e)).join('; ');
    }
  } catch {
    // ignore json parse failure
  }
  return detail;
}

async function request(path, options = {}) {
  const { skipAuth = false, ...fetchOptions } = options;
  const res = await fetch(`${API_BASE}${path}`, {
    ...fetchOptions,
    headers: {
      'Content-Type': 'application/json',
      ...(skipAuth ? (fetchOptions.headers || {}) : authHeaders(fetchOptions.headers || {})),
    },
  });

  if (res.status === 401 && !skipAuth && getAuthToken()) {
    notifyUnauthorized();
  }

  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, `Request failed (${res.status})`));
  }

  return res.json();
}

export const api = {
  health: () => request('/health'),

  // Auth & Role Management
  getTeachers: () => request('/auth/teachers', { skipAuth: true }),
  createTeacher: (payload) =>
    request('/auth/teachers', { method: 'POST', body: JSON.stringify(payload) }),
  deleteTeacher: (teacherId) =>
    request(`/auth/teachers/${teacherId}`, { method: 'DELETE' }),
  login: (payload) =>
    request('/auth/login', { method: 'POST', body: JSON.stringify(payload), skipAuth: true }),
  register: (payload) =>
    request('/auth/register', { method: 'POST', body: JSON.stringify(payload), skipAuth: true }),
  getMe: () => request('/auth/me'),
  deleteUser: (userId) =>
    request(`/auth/users/${userId}`, { method: 'DELETE' }),
  getAllUsers: (role = '') => {
    const q = role ? `?role=${encodeURIComponent(role)}` : '';
    return request(`/auth/users${q}`);
  },
  assignTeacher: (userId, teacherId) =>
    request(`/auth/users/${userId}/assign-teacher`, {
      method: 'PUT',
      body: JSON.stringify({ teacher_id: teacherId }),
    }),

  // Students
  getStudents: (search = '') => {
    const q = search ? `?search=${encodeURIComponent(search)}` : '';
    return request(`/students${q}`);
  },
  importStudents: async (file) => {
    const formData = new FormData();
    formData.append('file', file);
    const res = await fetch(`${API_BASE}/students/import`, {
      method: 'POST',
      headers: authHeaders(),
      body: formData,
    });
    if (res.status === 401 && getAuthToken()) {
      notifyUnauthorized();
    }
    if (!res.ok) {
      throw new Error(await parseErrorDetail(res, `Import failed (${res.status})`));
    }
    return res.json();
  },
  createStudent: (payload) =>
    request('/students', { method: 'POST', body: JSON.stringify(payload) }),
  updateStudent: (id, payload) =>
    request(`/students/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),
  deleteStudent: (id) =>
    request(`/students/${id}`, { method: 'DELETE' }),

  // Statistics
  getStats: (studentIds = null) => {
    const q = studentIds?.length ? `?student_ids=${studentIds.join(',')}` : '';
    return request(`/stats${q}`);
  },
  updateStats: (studentId, payload) =>
    request(`/stats/${studentId}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  fetchStats: (studentIds, forceRefresh = false) =>
    request('/stats/fetch', {
      method: 'POST',
      body: JSON.stringify({ student_ids: studentIds, force_refresh: forceRefresh }),
    }),

  // Targets
  getTargets: (params = {}) => {
    const sp = new URLSearchParams();
    if (params.student_id) sp.set('student_id', params.student_id);
    if (params.platform) sp.set('platform', params.platform);
    const q = sp.toString() ? `?${sp.toString()}` : '';
    return request(`/targets${q}`);
  },
  upsertTarget: (payload) =>
    request('/targets', { method: 'POST', body: JSON.stringify(payload) }),
  bulkUpsertTargets: (payload) =>
    request('/targets/bulk', { method: 'POST', body: JSON.stringify(payload) }),
  updateTarget: (id, target_count) =>
    request(`/targets/${id}`, {
      method: 'PUT',
      body: JSON.stringify({ target_count }),
    }),
  deleteTarget: (id) =>
    request(`/targets/${id}`, { method: 'DELETE' }),

  // Analytics
  getAnalyticsOverview: (platform = '') => {
    const q = platform ? `?platform=${encodeURIComponent(platform)}` : '';
    return request(`/analytics/overview${q}`);
  },
  getLeaderboard: (platform = '') => {
    const q = platform ? `?platform=${encodeURIComponent(platform)}` : '';
    return request(`/analytics/leaderboard${q}`);
  },
  getRatingHistory: (params = {}) => {
    const sp = new URLSearchParams();
    if (params.student_id) sp.set('student_id', params.student_id);
    if (params.platform) sp.set('platform', params.platform);
    const q = sp.toString() ? `?${sp.toString()}` : '';
    return request(`/analytics/rating-history${q}`);
  },

  // Export
  exportExcel: async (payload) => {
    const res = await fetch(`${API_BASE}/export/excel`, {
      method: 'POST',
      headers: authHeaders({ 'Content-Type': 'application/json' }),
      body: JSON.stringify(payload),
    });
    if (res.status === 401 && getAuthToken()) {
      notifyUnauthorized();
    }
    if (!res.ok) {
      throw new Error(await parseErrorDetail(res, `Export failed (${res.status})`));
    }
    const disposition = res.headers.get('Content-Disposition') || '';
    const match = disposition.match(/filename="?([^"]+)"?/i);
    const filename = match ? match[1] : 'codetrack_export.xlsx';
    const blob = await res.blob();
    return { blob, filename };
  },
};
