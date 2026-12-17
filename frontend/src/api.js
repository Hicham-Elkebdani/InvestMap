const API_BASE = '/api';

export const getStoredToken = () => localStorage.getItem('investmap_token');
export const setStoredToken = (token) => {
  if (token) localStorage.setItem('investmap_token', token);
  else localStorage.removeItem('investmap_token');
};

const getHeaders = (isJson = true) => {
  const token = getStoredToken();
  const headers = {};
  if (isJson) headers['Content-Type'] = 'application/json';
  if (token) headers['Authorization'] = `Bearer ${token}`;
  return headers;
};

async function handleResponse(res) {
  if (!res.ok) {
    let errorDetail = 'Une erreur est survenue';
    try {
      const data = await res.json();
      errorDetail = Array.isArray(data.detail) ? 'Vérifiez les champs du formulaire.' : data.detail || errorDetail;
    } catch (_) {}
    throw new Error(errorDetail);
  }
  return res.json();
}

let refreshing;

async function apiFetch(url, options = {}) {
  const auth = options.headers?.Authorization;
  const res = await fetch(url, options);
  if (res.status !== 401 || !auth) return res;
  const original = auth.slice(7);
  if (getStoredToken() === original) {
    refreshing ??= fetch('/api/auth/refresh', { method: 'POST' }).then(async r => {
      if (r.ok) {
        const { access_token } = await r.json();
        if (getStoredToken() === original) setStoredToken(access_token);
      } else if (r.status === 401 && getStoredToken() === original) {
        setStoredToken(null);
        window.dispatchEvent(new Event('session-ended'));
      }
    }).finally(() => { refreshing = null; });
    await refreshing;
  }
  const next = getStoredToken();
  if (!next || next === original) return res;
  // Ne jamais rejouer une écriture sous l'identité d'un autre compte.
  const subject = token => JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/'))).sub;
  if (subject(next) !== subject(original)) return res;
  return fetch(url, { ...options, headers: { ...options.headers, Authorization: 'Bearer ' + next } });
}

async function authPost(path, body) {
  return handleResponse(await fetch('/api/auth/' + path, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
  }));
}

export async function accountRequest(path, method = 'GET', data) {
  const multipart = data instanceof FormData;
  const res = await apiFetch(API_BASE + path, {
    method, headers: getHeaders(!multipart), body: multipart ? data : JSON.stringify(data)
  });
  return handleResponse(res);
}

export async function downloadProof(id, revision) {
  const res = await apiFetch('/api/profile/verification/' + id + '/' + revision, { headers: getHeaders(false) });
  if (!res.ok) return handleResponse(res);
  const link = document.createElement('a');
  link.href = URL.createObjectURL(await res.blob());
  link.download = 'justificatifs.pdf';
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
}

export const api = {
  // Auth
  register: async (userData) => {
    const res = await apiFetch(`${API_BASE}/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(userData)
    });
    const data = await handleResponse(res);
    if (data.access_token) setStoredToken(data.access_token);
    return data;
  },

  login: async (email, password = "") => {
    const res = await apiFetch(`${API_BASE}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password })
    });
    const data = await handleResponse(res);
    if (data.access_token) setStoredToken(data.access_token);
    return data;
  },

  recover: email => authPost('recover', { email }),
  resetPassword: (code, password) => authPost('reset-password', { code, password }),
  logout: async () => {
    await handleResponse(await apiFetch('/api/auth/logout', { method: 'POST', headers: getHeaders() }));
    setStoredToken(null);
  },

  switchDemoUser: async (email) => {
    const res = await apiFetch(`${API_BASE}/auth/switch-demo-user`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email })
    });
    const data = await handleResponse(res);
    if (data.access_token) setStoredToken(data.access_token);
    return data;
  },

  getMe: async () => {
    const res = await apiFetch(`${API_BASE}/auth/me`, {
      headers: getHeaders()
    });
    return handleResponse(res);
  },

  getDemoProfiles: async () => {
    const res = await apiFetch(`${API_BASE}/auth/demo-profiles`);
    return handleResponse(res);
  },

  resetDemo: async () => {
    const res = await apiFetch(`${API_BASE}/demo/reset`, { method: 'POST' });
    return handleResponse(res);
  },

  // Projects
  getProjects: async (filters = {}) => {
    const query = new URLSearchParams();
    if (filters.region) query.append('region', filters.region);
    if (filters.sector) query.append('sector', filters.sector);
    if (filters.mine) query.set('mine', 'true');
    if (filters.stage) query.append('stage', filters.stage);
    if (filters.min_amount) query.append('min_amount', filters.min_amount);
    if (filters.max_amount) query.append('max_amount', filters.max_amount);

    const res = await apiFetch(`${API_BASE}/projects?${query.toString()}`, {
      headers: getHeaders()
    });
    return handleResponse(res);
  },

  getProject: async (id) => {
    const res = await apiFetch(`${API_BASE}/projects/${id}`, {
      headers: getHeaders()
    });
    return handleResponse(res);
  },

  createProject: async (projectData) => {
    const res = await apiFetch(`${API_BASE}/projects`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(projectData)
    });
    return handleResponse(res);
  },

  updateProjectVersion: async (id, versionData) => {
    const res = await apiFetch(`${API_BASE}/projects/${id}/version`, {
      method: 'PUT',
      headers: getHeaders(),
      body: JSON.stringify(versionData)
    });
    return handleResponse(res);
  },

  submitProject: async (id) => {
    const res = await apiFetch(`${API_BASE}/projects/${id}/submit`, {
      method: 'POST',
      headers: getHeaders()
    });
    return handleResponse(res);
  },

  // Documents
  documentLink: async (docId) => {
    const res = await apiFetch(`${API_BASE}/documents/${docId}/signed-link`, { headers: getHeaders(false) });
    return (await handleResponse(res)).download_url;
  },

  uploadDocument: async (projectId, file, replaceId) => {
    const formData = new FormData();
    formData.append('project_id', projectId);
    if (replaceId) formData.append('replace_id', replaceId);
    formData.append('file', file);

    const res = await apiFetch(`${API_BASE}/documents/upload`, {
      method: 'POST',
      headers: getHeaders(false),
      body: formData
    });
    return handleResponse(res);
  },

  reprocessDocument: async (docId) => {
    const res = await apiFetch(`${API_BASE}/documents/${docId}/reprocess?prepare_draft=true`, {
      method: 'POST',
      headers: getHeaders()
    });
    return handleResponse(res);
  },

  // Reels
  getReelsFeed: async (filters = {}) => {
    const query = new URLSearchParams();
    if (filters.region) query.append('region', filters.region);
    if (filters.sector) query.append('sector', filters.sector);

    const res = await apiFetch(`${API_BASE}/reels/feed?${query.toString()}`);
    return handleResponse(res);
  },

  uploadReel: async (formData) => {
    const res = await apiFetch(`${API_BASE}/reels/upload`, {
      method: 'POST',
      headers: getHeaders(false),
      body: formData
    });
    return handleResponse(res);
  },

  submitReel: async (id) => {
    const res = await apiFetch(`${API_BASE}/reels/${id}/submit`, {
      method: 'POST',
      headers: getHeaders()
    });
    return handleResponse(res);
  },

  withdrawReel: async (id) => {
    const res = await apiFetch(`${API_BASE}/reels/${id}/withdraw`, {
      method: 'POST',
      headers: getHeaders()
    });
    return handleResponse(res);
  },

  // Assistant
  assistantHistory: async (projectId, conversationId = '') => {
    const path = conversationId ? '/' + encodeURIComponent(conversationId) : '';
    return handleResponse(await apiFetch(API_BASE + '/assistant/conversations/' + encodeURIComponent(projectId) + path, {
      headers: getHeaders(), cache: 'no-store'
    }));
  },

  askPublic: async (question, previous) => {
    const res = await fetch(API_BASE + '/assistant/public', {
      method: 'POST', credentials: 'omit', cache: 'no-store',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, previous })
    });
    return handleResponse(res);
  },

  askAssistant: async (projectId, question, conversationId) => {
    const res = await apiFetch(`${API_BASE}/assistant/ask`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ project_id: projectId, question, conversation_id: conversationId || null })
    });
    return handleResponse(res);
  },

  getSampleQuestions: async (projectId) => {
    const res = await apiFetch(`${API_BASE}/assistant/sample-questions/${projectId}`);
    return handleResponse(res);
  },

  // Contact requests
  createContactRequest: async (projectId, message) => {
    const res = await apiFetch(`${API_BASE}/contact-requests`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ project_id: projectId, message })
    });
    return handleResponse(res);
  },

  getMyContactRequests: async () => {
    const res = await apiFetch(`${API_BASE}/contact-requests/my`, {
      headers: getHeaders()
    });
    return handleResponse(res);
  },

  respondContactRequest: async (requestId, status, response_message) => {
    const res = await apiFetch(`${API_BASE}/contact-requests/${requestId}/respond`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ status, response_message })
    });
    return handleResponse(res);
  },

  // Admin
  getAdminPendingProjects: async () => {
    const res = await apiFetch(`${API_BASE}/admin/pending-projects`, {
      headers: getHeaders()
    });
    return handleResponse(res);
  },

  reviewAdminProject: async (projectId, decision, admin_notes, submission_id) => {
    const res = await apiFetch(`${API_BASE}/admin/projects/${projectId}/review`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ decision, admin_notes, submission_id })
    });
    return handleResponse(res);
  },

  previewReel: async (id, signal) => {
    const res = await apiFetch('/api/reels/' + id + '/preview', { headers: getHeaders(false), signal });
    if (!res.ok) return handleResponse(res);
    return res.blob();
  },

  getAdminPendingReels: async () => {
    const res = await apiFetch(`${API_BASE}/admin/pending-reels?include_published=true`, {
      headers: getHeaders()
    });
    return handleResponse(res);
  },

  reviewAdminReel: async (reelId, decision, admin_notes) => {
    const res = await apiFetch(`${API_BASE}/admin/reels/${reelId}/review`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ decision, admin_notes })
    });
    return handleResponse(res);
  },

  getAdminInvestors: async () => {
    const res = await apiFetch(`${API_BASE}/admin/investors`, {
      headers: getHeaders()
    });
    return handleResponse(res);
  },

  validateAdminInvestor: async (investorId, status, notes, revision) => {
    const res = await apiFetch(`${API_BASE}/admin/investors/${investorId}/validate`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ status, notes, revision })
    });
    return handleResponse(res);
  },

  manageAdminAuthorization: async (investorId, projectId, action, notes) => {
    const res = await apiFetch(`${API_BASE}/admin/authorizations`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ investor_id: investorId, project_id: projectId, action, notes })
    });
    return handleResponse(res);
  },

  getAdminAuditLogs: async () => {
    const res = await apiFetch(`${API_BASE}/admin/audit-logs`, {
      headers: getHeaders()
    });
    return handleResponse(res);
  }
};
