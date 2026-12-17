const API_BASE = import.meta.env.VITE_API_BASE || '/api';

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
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
    throw new Error(detail);
  }

  return res.json();
}

export const api = {
  health: () => request('/health'),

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
      body: formData,
    });
    if (!res.ok) {
      let detail = `Import failed (${res.status})`;
      try {
        const data = await res.json();
        if (typeof data?.detail === 'string') detail = data.detail;
      } catch {}
      throw new Error(detail);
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
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      throw new Error(`Export failed (${res.status})`);
    }
    const disposition = res.headers.get('Content-Disposition') || '';
    const match = disposition.match(/filename="?([^"]+)"?/i);
    const filename = match ? match[1] : 'codetrack_export.xlsx';
    const blob = await res.blob();
    return { blob, filename };
  },
};
