const API_BASE =
  import.meta.env.VITE_API_BASE_URL ||
  (typeof window !== 'undefined' && window.location.protocol === 'file:'
    ? 'http://127.0.0.1:8000'
    : '');

async function request(path, options = {}) {
  const isFormData = options.body instanceof FormData;
  const headers = isFormData
    ? { ...(options.headers || {}) }
    : { 'Content-Type': 'application/json', ...(options.headers || {}) };

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (options.responseType === 'blob') {
    if (!response.ok) {
      const errText = await response.text().catch(() => 'Download failed');
      throw new Error(errText || `HTTP ${response.status}`);
    }
    return response.blob();
  }

  const contentType = response.headers.get('content-type') || '';
  const data = contentType.includes('application/json')
    ? await response.json().catch(() => null)
    : await response.text().catch(() => null);

  if (!response.ok) {
    const message =
      (data && (data.detail || data.message || data.error)) ||
      (typeof data === 'string' && data) ||
      `Request failed (${response.status})`;
    throw new Error(message);
  }
  return data;
}

export const api = {
  // Dashboard & health
  getHealth: () => request('/api/health'),
  getDashboard: () => request('/api/dashboard'),

  // Contacts
  listContacts: (search = '') =>
    request(`/api/contacts${search ? `?search=${encodeURIComponent(search)}` : ''}`),
  getContact: (id) => request(`/api/contacts/${id}`),
  createContact: (payload) =>
    request('/api/contacts', { method: 'POST', body: JSON.stringify(payload) }),
  updateContact: (id, payload) =>
    request(`/api/contacts/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),
  deleteContact: (id) => request(`/api/contacts/${id}`, { method: 'DELETE' }),

  // Meetings
  listMeetings: (contactId) =>
    request(`/api/meetings${contactId ? `?contact_id=${contactId}` : ''}`),
  getMeeting: (id) => request(`/api/meetings/${id}`),
  createMeeting: (payload) =>
    request('/api/meetings', { method: 'POST', body: JSON.stringify(payload) }),
  uploadMeeting: (formData) =>
    request('/api/meetings/upload', { method: 'POST', body: formData }),
  processMeeting: (id) => request(`/api/meetings/${id}/process`, { method: 'POST' }),
  deleteMeeting: (id) => request(`/api/meetings/${id}`, { method: 'DELETE' }),

  // Upcoming meetings
  listUpcoming: () => request('/api/meetings/upcoming/list'),
  createUpcoming: (payload) =>
    request('/api/meetings/upcoming', { method: 'POST', body: JSON.stringify(payload) }),
  deleteUpcoming: (id) => request(`/api/meetings/upcoming/${id}`, { method: 'DELETE' }),

  // Commitments / Promise Tracker
  listCommitments: (params = {}) => {
    const qs = new URLSearchParams();
    if (params.status) qs.set('status', params.status);
    if (params.contact_id) qs.set('contact_id', String(params.contact_id));
    if (params.owner_type) qs.set('owner_type', params.owner_type);
    const s = qs.toString();
    return request(`/api/commitments${s ? `?${s}` : ''}`);
  },
  createCommitment: (payload) =>
    request('/api/commitments', { method: 'POST', body: JSON.stringify(payload) }),
  updateCommitment: (id, payload) =>
    request(`/api/commitments/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  deleteCommitment: (id) => request(`/api/commitments/${id}`, { method: 'DELETE' }),

  // Hindsight Memory Explorer
  getMemoryOverview: (contactId) =>
    request(`/api/memories/overview${contactId ? `?contact_id=${contactId}` : ''}`),
  retainMemory: (payload) =>
    request('/api/memories/retain', { method: 'POST', body: JSON.stringify(payload) }),
  recallMemories: (payload) =>
    request('/api/memories/recall', { method: 'POST', body: JSON.stringify(payload) }),
  askMemoryQuestion: (payload) =>
    request('/api/memories/ask', { method: 'POST', body: JSON.stringify(payload) }),
  syncPendingMemories: (contactId) =>
    request('/api/memories/sync-pending', {
      method: 'POST',
      body: JSON.stringify({ contact_id: contactId || null }),
    }),

  // Meeting Preparation
  prepareMeeting: (payload) =>
    request('/api/prepare', { method: 'POST', body: JSON.stringify(payload) }),
  listBriefs: (contactId) =>
    request(`/api/prepare/history${contactId ? `?contact_id=${contactId}` : ''}`),
  exportBriefPdf: (briefId) =>
    request(`/api/prepare/${briefId}/pdf`, { responseType: 'blob' }),

  // Follow-up email
  generateFollowUpEmail: (payload) =>
    request('/api/emails/follow-up', { method: 'POST', body: JSON.stringify(payload) }),

  // Preferences
  getPreferences: () => request('/api/preferences'),
  updatePreferences: (payload) =>
    request('/api/preferences', { method: 'PUT', body: JSON.stringify(payload) }),
  learnPreferenceFeedback: (feedback) =>
    request('/api/preferences/feedback', {
      method: 'POST',
      body: JSON.stringify({ feedback }),
    }),

  // Settings
  getSettingsStatus: () => request('/api/settings/status'),
  updateSettings: (payload) =>
    request('/api/settings/configure', { method: 'POST', body: JSON.stringify(payload) }),
  resetDemoData: () => request('/api/settings/reset-demo', { method: 'POST' }),
};
