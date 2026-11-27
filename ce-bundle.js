/**
 * ChainExtend — Enterprise Document Intelligence
 * Frontend SPA · v2.4.1
 *
 * © 2024 ChainExtend Inc. All rights reserved.
 * Unauthorized access is prohibited and monitored.
 */

'use strict';

/* ============================================================
   TODO: Remove before production - internal profile sync endpoint
   Used by admin scripts only: PATCH /api/internal/users/{userId}/profile
   async function syncInternalProfile(userId, data) {
     return await api.patch(`/api/internal/users/${userId}/profile`, data);
   }
   ============================================================ */

// ── Global Application State ──────────────────────────────
const state = {
  currentUser:      null,
  currentWorkspace: null,
  authToken:        null,
  documents:        [],
  workspaces:       [],
  adminUsers:       [],
  selectedDoc:      null,
};

// ── API Base Configuration ────────────────────────────────
const BASE_URL = (typeof window.API_BASE !== 'undefined' && window.API_BASE !== '')
  ? window.API_BASE
  : '/api';

// ── API Client ────────────────────────────────────────────
const api = {
  _headers() {
    const h = { 'Content-Type': 'application/json' };
    if (state.authToken) h['Authorization'] = `Bearer ${state.authToken}`;
    return h;
  },

  async _request(method, path, body = null, isFormData = false) {
    const opts = {
      method,
      headers: state.authToken ? { 'Authorization': `Bearer ${state.authToken}` } : {},
    };
    if (body !== null) {
      if (isFormData) {
        opts.body = body; // FormData — let browser set Content-Type
      } else {
        opts.headers['Content-Type'] = 'application/json';
        opts.body = JSON.stringify(body);
      }
    }
    const url = path.startsWith('http') ? path : `${BASE_URL}${path}`;
    const res = await fetch(url, opts);
    let data;
    try { data = await res.json(); } catch { data = {}; }
    if (!res.ok) {
      const msg = data.detail || data.message || data.error || `HTTP ${res.status}`;
      throw new ApiError(msg, res.status, data);
    }
    return data;
  },

  get:    (path)        => api._request('GET',    path),
  post:   (path, body)  => api._request('POST',   path, body),
  put:    (path, body)  => api._request('PUT',    path, body),
  patch:  (path, body)  => api._request('PATCH',  path, body),
  delete: (path)        => api._request('DELETE', path),
  upload: (path, form)  => api._request('POST',   path, form, true),
};

class ApiError extends Error {
  constructor(message, status, data) {
    super(message);
    this.status = status;
    this.data   = data;
  }
}

// ── JWT Utilities ─────────────────────────────────────────
function decodeJwt(token) {
  try {
    const payload = token.split('.')[1];
    // Pad base64 if necessary
    const padded  = payload.replace(/-/g, '+').replace(/_/g, '/');
    const jsonStr  = decodeURIComponent(
      atob(padded).split('').map(c =>
        '%' + ('00' + c.charCodeAt(0).toString(16)).slice(-2)
      ).join('')
    );
    return JSON.parse(jsonStr);
  } catch {
    return null;
  }
}

function isTokenExpired(token) {
  const payload = decodeJwt(token);
  if (!payload || !payload.exp) return true;
  return payload.exp * 1000 < Date.now();
}

// ── Token Persistence ─────────────────────────────────────
const TOKEN_KEY = 'vs_token';

function saveToken(token) {
  localStorage.setItem(TOKEN_KEY, token);
  state.authToken = token;
}

function loadToken() {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token && !isTokenExpired(token)) {
    state.authToken = token;
    return token;
  }
  localStorage.removeItem(TOKEN_KEY);
  return null;
}

function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
  state.authToken   = null;
  state.currentUser = null;
}

// ── Hash-based Router ─────────────────────────────────────
const ROUTES = ['login', 'register', 'dashboard', 'workspaces', 'documents', 'profile', 'admin', 'audit'];
const PUBLIC_ROUTES = new Set(['login', 'register']);

function getRoute() {
  const hash = window.location.hash.replace('#', '').toLowerCase();
  return ROUTES.includes(hash) ? hash : 'dashboard';
}

function navigate(route) {
  if (window.location.hash === '#' + route) {
    handleRoute();
  } else {
    window.location.hash = '#' + route;
  }
}

function handleRoute() {
  const route = getRoute();
  const isAuth = !!state.authToken;

  if (!isAuth && !PUBLIC_ROUTES.has(route)) {
    renderAuthLayout();
    navigate('login');
    return;
  }

  if (isAuth && PUBLIC_ROUTES.has(route)) {
    navigate('dashboard');
    return;
  }

  if (isAuth) {
    // Role guard
    if (route === 'admin' && state.currentUser?.role !== 'admin') {
      showToast('Access Denied', 'You do not have permission to view the Admin Panel.', 'error');
      navigate('dashboard');
      return;
    }
    if (route === 'audit' && !['admin', 'auditor'].includes(state.currentUser?.role)) {
      showToast('Access Denied', 'Audit reports are only available to auditors.', 'error');
      navigate('dashboard');
      return;
    }
    renderAppLayout();
    showPage(route);
    loadPageData(route);
    updateSidebarActive(route);
  } else {
    renderAuthLayout();
    showPage(route);
  }
}

function showPage(route) {
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  const page = document.getElementById(`page-${route}`);
  if (page) page.classList.add('active');
}

function updateSidebarActive(route) {
  document.querySelectorAll('.sidebar-item').forEach(item => {
    item.classList.toggle('active', item.dataset.route === route);
  });
}

// ── Layout Switching ──────────────────────────────────────
function renderAuthLayout() {
  document.getElementById('topbar').classList.add('hidden');
  document.getElementById('sidebar').classList.add('hidden');
  document.getElementById('main-content').classList.remove('hidden');
  document.getElementById('main-content').style.marginLeft = '0';
  document.getElementById('main-content').style.marginTop  = '0';
  document.getElementById('main-content').style.padding    = '0';
}

function renderAppLayout() {
  document.getElementById('topbar').classList.remove('hidden');
  document.getElementById('sidebar').classList.remove('hidden');
  document.getElementById('main-content').classList.remove('hidden');
  document.getElementById('main-content').style.marginLeft = '';
  document.getElementById('main-content').style.marginTop  = '';
  document.getElementById('main-content').style.padding    = '';
  updateNavVisibility();
  updateTopbarUser();
}

// ── Navigation Role Visibility ────────────────────────────
function updateNavVisibility() {
  const role = state.currentUser?.role || 'user';
  const navAudit = document.getElementById('nav-audit');
  const navAdmin = document.getElementById('nav-admin');
  navAudit.classList.toggle('hidden', !['admin', 'auditor'].includes(role));
  navAdmin.classList.toggle('hidden', role !== 'admin');
}

function updateTopbarUser() {
  const user = state.currentUser;
  if (!user) return;
  const initials = (user.name || user.email || 'U')
    .split(' ').map(w => w[0]).join('').slice(0, 2).toUpperCase();
  document.getElementById('topbar-avatar').textContent   = initials;
  document.getElementById('topbar-username').textContent = user.name || user.email || 'User';
  document.getElementById('menu-user-name').textContent  = user.name  || '—';
  document.getElementById('menu-user-email').textContent = user.email || '';
}

// ── Page Data Loaders ─────────────────────────────────────
async function loadPageData(route) {
  switch (route) {
    case 'dashboard':   await loadDashboard();   break;
    case 'workspaces':  await loadWorkspaces();  break;
    case 'documents':   await loadDocuments();   break;
    case 'profile':     renderProfile();         break;
    case 'admin':       await loadAdminUsers();  break;
    case 'audit':       /* static */             break;
  }
}

// ── AUTH HANDLERS ─────────────────────────────────────────
async function handleLogin(event) {
  if (event) {
    event.preventDefault();
    event.stopPropagation();
  }
  const email    = document.getElementById('login-email').value.trim();
  const password = document.getElementById('login-password').value;
  const errEl    = document.getElementById('login-error');
  const btn      = document.getElementById('login-btn');
  const spinner  = document.getElementById('login-spinner');
  const btnText  = document.getElementById('login-btn-text');

  errEl.classList.add('hidden');
  btn.disabled = true;
  spinner.classList.remove('hidden');
  btnText.textContent = 'Signing in…';

  try {
    const res = await api.post('/auth/login', { email, password });
    const token = res.access_token || res.token;
    if (!token) throw new Error('Invalid server response — no token received');
    saveToken(token);
    const payload = decodeJwt(token);
    state.currentUser = {
      id:    payload?.sub   || payload?.user_id || res.user?.id || null,
      name:  payload?.name  || res.user?.name || res.name || email.split('@')[0],
      email: payload?.email || res.user?.email || email,
      role:  payload?.role  || res.user?.role || 'user',
    };
    showToast('INGRESS AUTHORIZED', `Operator session active: ${state.currentUser.email}`, 'success');
    navigate('dashboard');
  } catch (err) {
    errEl.textContent = err.message || 'Authentication failed. Please check your credentials.';
    errEl.classList.remove('hidden');
  } finally {
    btn.disabled = false;
    spinner.classList.add('hidden');
    btnText.textContent = '☠️ AUTHORIZE INGRESS ☠️';
  }
}

async function handleRegister(event) {
  if (event) {
    event.preventDefault();
    event.stopPropagation();
  }
  const name     = document.getElementById('reg-name').value.trim();
  const email    = document.getElementById('reg-email').value.trim();
  const password = document.getElementById('reg-password').value;
  const errEl    = document.getElementById('register-error');
  const btn      = document.getElementById('register-btn');
  const spinner  = document.getElementById('register-spinner');
  const btnText  = document.getElementById('register-btn-text');

  errEl.classList.add('hidden');
  btn.disabled = true;
  spinner.classList.remove('hidden');
  btnText.textContent = 'Creating account…';

  try {
    await api.post('/auth/register', { name, email, password });
    showToast('Account created!', 'You can now sign in with your credentials.', 'success');
    navigate('login');
  } catch (err) {
    errEl.textContent = err.message || 'Registration failed. Please try again.';
    errEl.classList.remove('hidden');
  } finally {
    btn.disabled = false;
    spinner.classList.add('hidden');
    btnText.textContent = 'Create Account';
  }
}

function logout() {
  closeUserMenu();
  clearToken();
  state.documents   = [];
  state.workspaces  = [];
  state.adminUsers  = [];
  state.selectedDoc = null;
  showToast('Signed out', 'You have been successfully signed out.', 'info');
  navigate('login');
}

// ── DASHBOARD ─────────────────────────────────────────────
async function loadDashboard() {
  const hour = new Date().getHours();
  const greeting = hour < 12 ? 'LETHAL CONTAINMENT ACTIVE' : hour < 18 ? 'HOSTILE BREACH PROTOCOL' : 'CRITICAL DEFCON-1 THREAT';
  document.getElementById('dashboard-welcome').textContent =
    `⚠️ ${greeting}: Operator ${state.currentUser?.name?.split(' ')[0] || 'Unknown'} ☠️`;

  try {
    const [docsRes, wsRes] = await Promise.allSettled([
      api.get('/documents'),
      api.get('/workspaces'),
    ]);
    const docs = docsRes.status === 'fulfilled' ? (docsRes.value.documents || docsRes.value || []) : MOCK_DOCUMENTS;
    const wss  = wsRes.status  === 'fulfilled' ? (wsRes.value.workspaces  || wsRes.value  || []) : MOCK_WORKSPACES;

    state.documents  = docs;
    state.workspaces = wss;

    document.getElementById('stat-docs').textContent = docs.length;
    document.getElementById('stat-ws').textContent   = wss.length;

    renderDashboardRecentDocs(docs.slice(0, 5));
  } catch {
    document.getElementById('stat-docs').textContent = MOCK_DOCUMENTS.length;
    document.getElementById('stat-ws').textContent   = MOCK_WORKSPACES.length;
    renderDashboardRecentDocs(MOCK_DOCUMENTS.slice(0, 5));
  }
}

function renderDashboardRecentDocs(docs) {
  const container = document.getElementById('dashboard-recent-docs');
  if (!docs.length) {
    container.innerHTML = `<div class="table-empty"><div class="table-empty-icon">📂</div><div class="table-empty-title">No documents yet</div><div>Upload your first document to get started.</div></div>`;
    return;
  }
  container.innerHTML = `
    <table>
      <thead>
        <tr>
          <th>Name</th>
          <th>Workspace</th>
          <th>Size</th>
          <th>Uploaded</th>
          <th>Status</th>
        </tr>
      </thead>
      <tbody>
        ${docs.map(doc => `
          <tr style="cursor:pointer" onclick="navigate('documents')">
            <td>
              <div style="display:flex;align-items:center;gap:0.5rem">
                <span>${docTypeEmoji(doc.filename || doc.name || '')}</span>
                <span style="font-weight:500">${escHtml(doc.title || doc.name || doc.filename || 'Untitled')}</span>
              </div>
            </td>
            <td><span class="badge badge-neutral">${escHtml(doc.workspace_name || doc.workspace || 'Default')}</span></td>
            <td>${formatBytes(doc.size || 0)}</td>
            <td>${formatDate(doc.created_at || doc.uploaded_at || null)}</td>
            <td><span class="badge badge-success">● Indexed</span></td>
          </tr>
        `).join('')}
      </tbody>
    </table>
  `;
}

// ── WORKSPACES ────────────────────────────────────────────
async function loadWorkspaces() {
  const container = document.getElementById('workspaces-container');
  container.innerHTML = `<div class="loading-overlay"><div class="spinner"></div><span>Loading workspaces…</span></div>`;
  try {
    const res = await api.get('/workspaces');
    state.workspaces = res.workspaces || res || MOCK_WORKSPACES;
  } catch {
    state.workspaces = MOCK_WORKSPACES;
  }
  renderWorkspaces(state.workspaces);
}

function renderWorkspaces(wss) {
  const container = document.getElementById('workspaces-container');
  if (!wss.length) {
    container.innerHTML = `
      <div class="empty-state">
        <div class="empty-state-icon">📁</div>
        <div class="empty-state-title">No workspaces yet</div>
        <div class="empty-state-desc">Create your first workspace to start organizing documents by team or project.</div>
        <button class="btn btn-primary" onclick="showCreateWorkspaceModal()">Create Workspace</button>
      </div>`;
    return;
  }
  const WS_COLORS = [
    { color: '#2563eb', faint: '#eff6ff' },
    { color: '#16a34a', faint: '#f0fdf4' },
    { color: '#d97706', faint: '#fffbeb' },
    { color: '#0284c7', faint: '#f0f9ff' },
    { color: '#7c3aed', faint: '#f5f3ff' },
    { color: '#dc2626', faint: '#fef2f2' },
  ];
  container.innerHTML = `<div class="workspace-grid">${wss.map((ws, i) => {
    const palette = WS_COLORS[i % WS_COLORS.length];
    return `
      <div class="workspace-card" style="--ws-color:${palette.color};--ws-color-faint:${palette.faint}"
           onclick="selectWorkspace(${JSON.stringify(ws).replace(/"/g, '&quot;')})">
        <div class="workspace-card-icon">🗂️</div>
        <div class="workspace-card-name">${escHtml(ws.name)}</div>
        <div class="workspace-card-desc">${escHtml(ws.description || 'No description provided')}</div>
        <div class="workspace-card-stats">
          <div class="workspace-stat">
            <div class="workspace-stat-val">${ws.document_count ?? ws.doc_count ?? '—'}</div>
            <div class="workspace-stat-label">Docs</div>
          </div>
          <div class="workspace-stat">
            <div class="workspace-stat-val">${ws.member_count ?? ws.members ?? '—'}</div>
            <div class="workspace-stat-label">Members</div>
          </div>
          <div class="workspace-stat">
            <div class="workspace-stat-val">${formatBytes(ws.storage_used || 0, true)}</div>
            <div class="workspace-stat-label">Storage</div>
          </div>
        </div>
      </div>`;
  }).join('')}</div>`;
}

function selectWorkspace(ws) {
  state.currentWorkspace = ws;
  document.getElementById('sidebar-ws-name').textContent = ws.name || 'Workspace';
  showToast('Workspace selected', `Now browsing "${ws.name}"`, 'info');
  navigate('documents');
}

async function handleCreateWorkspace(event) {
  event.preventDefault();
  const name = document.getElementById('ws-name').value.trim();
  const desc = document.getElementById('ws-desc').value.trim();
  try {
    const res = await api.post('/workspaces', { name, description: desc });
    closeModal('workspace-modal');
    showToast('Workspace created', `"${name}" is ready to use.`, 'success');
    await loadWorkspaces();
  } catch (err) {
    showToast('Error', err.message || 'Failed to create workspace', 'error');
  }
}

function showCreateWorkspaceModal() {
  document.getElementById('ws-name').value = '';
  document.getElementById('ws-desc').value = '';
  openModal('workspace-modal');
}

// ── DOCUMENTS ─────────────────────────────────────────────
async function loadDocuments() {
  const container = document.getElementById('doc-list-container');
  container.innerHTML = `<div class="loading-overlay"><div class="spinner"></div><span>Loading documents…</span></div>`;
  try {
    const params = state.currentWorkspace ? `?workspace_id=${state.currentWorkspace.id}` : '';
    const res = await api.get(`/documents${params}`);
    state.documents = res.documents || res || [];
  } catch {
    state.documents = MOCK_DOCUMENTS;
  }
  renderDocumentList(state.documents);
}

function renderDocumentList(docs) {
  const container = document.getElementById('doc-list-container');
  if (!docs.length) {
    container.innerHTML = `
      <div class="upload-zone" onclick="document.getElementById('file-input').click()">
        <div class="upload-zone-icon">☁️</div>
        <div class="upload-zone-title">Drop files here or click to upload</div>
        <div class="upload-zone-subtitle">PDF, DOCX, XLSX, PPTX, TXT · Max 50MB per file</div>
      </div>`;
    return;
  }
  container.innerHTML = `<div class="doc-list">${docs.map(doc => {
    const name = doc.title || doc.name || doc.filename || 'Untitled Document';
    const emoji = docTypeEmoji(doc.filename || name);
    const iconClass = docIconClass(doc.filename || name);
    return `
      <div class="doc-item" id="doc-${doc.id}" onclick="selectDoc(${JSON.stringify(doc).replace(/"/g, '&quot;')}, this)">
        <div class="doc-icon ${iconClass}">${emoji}</div>
        <div class="doc-info">
          <div class="doc-name">${escHtml(name)}</div>
          <div class="doc-meta">${formatBytes(doc.size || 0)} · ${formatDate(doc.created_at || null)} · ${escHtml(doc.workspace_name || doc.workspace || 'Default')}</div>
        </div>
        <div class="doc-actions">
          <button class="btn btn-ghost btn-icon btn-sm" title="Download" onclick="event.stopPropagation();downloadDoc('${doc.id}')">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
          </button>
          <button class="btn btn-ghost btn-icon btn-sm" title="Delete" onclick="event.stopPropagation();deleteDoc('${doc.id}', '${escHtml(name).replace(/'/g, "\\'")}')">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/></svg>
          </button>
        </div>
      </div>`;
  }).join('')}</div>`;
}

function selectDoc(doc, el) {
  document.querySelectorAll('.doc-item').forEach(d => d.classList.remove('selected'));
  el.classList.add('selected');
  state.selectedDoc = doc;
  renderDocPreview(doc);
}

function renderDocPreview(doc) {
  const name = doc.title || doc.name || doc.filename || 'Untitled';
  document.getElementById('doc-preview-body').innerHTML = `
    <div style="text-align:center;padding:1.5rem 0 1rem;margin-bottom:1rem;border-bottom:1px solid var(--color-border)">
      <div style="font-size:3rem;margin-bottom:0.75rem">${docTypeEmoji(doc.filename || name)}</div>
      <div style="font-weight:600;color:var(--color-text);word-break:break-word">${escHtml(name)}</div>
    </div>
    <div>
      ${docDetailRow('Document ID', `<code style="font-size:0.7rem;background:var(--color-surface-alt);padding:2px 6px;border-radius:4px">${escHtml(doc.id || '—')}</code>`)}
      ${docDetailRow('File Size',   formatBytes(doc.size || 0))}
      ${docDetailRow('Type',        (doc.content_type || doc.mime_type || 'Unknown').replace('application/', ''))}
      ${docDetailRow('Workspace',   escHtml(doc.workspace_name || doc.workspace || 'Default'))}
      ${docDetailRow('Uploaded',    formatDate(doc.created_at || null))}
      ${docDetailRow('Owner',       escHtml(doc.owner_name || doc.owner || state.currentUser?.name || '—'))}
      ${docDetailRow('Status',      '<span class="badge badge-success">● Indexed</span>')}
    </div>
    <div style="margin-top:1.5rem;display:flex;gap:0.5rem">
      <button class="btn btn-primary btn-sm" style="flex:1;justify-content:center" onclick="downloadDoc('${doc.id}')">
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
        Download
      </button>
      <button class="btn btn-secondary btn-sm" onclick="deleteDoc('${doc.id}', '${escHtml(name).replace(/'/g, "\\'")}')">
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/></svg>
        Delete
      </button>
    </div>`;
}

function docDetailRow(key, val) {
  return `<div class="doc-detail-row"><span class="doc-detail-key">${key}</span><span class="doc-detail-val">${val}</span></div>`;
}

async function handleFileUpload(event) {
  const files = Array.from(event.target.files);
  if (!files.length) return;
  event.target.value = '';

  for (const file of files) {
    await uploadSingleFile(file);
  }
  await loadDocuments();
}

async function uploadSingleFile(file) {
  document.getElementById('upload-modal-filename').textContent = file.name;
  document.getElementById('upload-progress-bar').style.width = '0%';
  openModal('upload-modal');

  const progress = simulateProgress('upload-progress-bar');
  const form = new FormData();
  form.append('file', file);
  if (state.currentWorkspace) form.append('workspace_id', state.currentWorkspace.id);

  try {
    await api.upload('/documents', form);
    clearInterval(progress);
    document.getElementById('upload-progress-bar').style.width = '100%';
    await sleep(400);
    showToast('Upload successful', `"${file.name}" has been securely stored.`, 'success');
  } catch (err) {
    clearInterval(progress);
    showToast('Upload failed', err.message || 'Could not upload file', 'error');
  } finally {
    closeModal('upload-modal');
  }
}

async function downloadDoc(docId) {
  showToast('Preparing download', 'Your document will download shortly…', 'info');
  try {
    window.open(`${BASE_URL}/documents/${docId}/download`, '_blank');
  } catch {
    showToast('Error', 'Could not initiate download', 'error');
  }
}

async function deleteDoc(docId, docName) {
  if (!confirm(`Delete "${docName}"?\n\nThis action cannot be undone.`)) return;
  try {
    await api.delete(`/documents/${docId}`);
    state.documents = state.documents.filter(d => d.id !== docId);
    showToast('Document deleted', `"${docName}" has been removed.`, 'success');
    document.getElementById('doc-preview-body').innerHTML = `
      <div class="doc-preview-placeholder">
        <div class="doc-preview-placeholder-icon">📄</div>
        <div style="font-weight:500;color:#64748b;margin-bottom:0.5rem">No document selected</div>
        <div style="font-size:0.75rem;color:#94a3b8">Click a document from the list to preview its details</div>
      </div>`;
    renderDocumentList(state.documents);
  } catch (err) {
    showToast('Error', err.message || 'Failed to delete document', 'error');
  }
}

// ── PROFILE ───────────────────────────────────────────────
function renderProfile() {
  const user = state.currentUser;
  if (!user) return;

  const initials = (user.name || user.email || 'U')
    .split(' ').map(w => w[0]).join('').slice(0, 2).toUpperCase();

  document.getElementById('profile-avatar-lg').textContent  = initials;
  document.getElementById('profile-name-display').textContent  = user.name  || '—';
  document.getElementById('profile-email-display').textContent = user.email || '—';
  document.getElementById('profile-name-input').value          = user.name  || '';
  document.getElementById('profile-email-input').value         = user.email || '';

  const roleLabel = { admin: 'Administrator', auditor: 'Auditor', user: 'Member' };
  const roleBadge = { admin: 'badge-danger', auditor: 'badge-info', user: 'badge-neutral' };
  const role = user.role || 'user';
  document.getElementById('profile-role-display').innerHTML =
    `<span class="badge ${roleBadge[role] || 'badge-neutral'}">${roleLabel[role] || role}</span>`;

  document.getElementById('profile-since-display').textContent =
    user.created_at ? formatDate(user.created_at) : 'Oct 2024';
}

async function handleProfileUpdate(event) {
  event.preventDefault();
  const name  = document.getElementById('profile-name-input').value.trim();
  const email = document.getElementById('profile-email-input').value.trim();
  const btn   = document.getElementById('profile-save-btn');

  btn.disabled = true;
  btn.innerHTML = '<span class="spinner spinner-sm"></span> Saving…';

  try {
    const res = await api.patch(`/users/${state.currentUser.id}/profile`, { name, email });
    state.currentUser.name  = name;
    state.currentUser.email = email;
    renderProfile();
    updateTopbarUser();
    showToast('Profile updated', 'Your information has been saved.', 'success');
  } catch (err) {
    showToast('Error', err.message || 'Failed to update profile', 'error');
  } finally {
    btn.disabled = false;
    btn.innerHTML = `
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/><polyline points="17 21 17 13 7 13"/><polyline points="7 3 7 8 15 8"/></svg>
      Save Changes`;
  }
}

// ── ADMIN PANEL ───────────────────────────────────────────
async function loadAdminUsers() {
  const wrapper = document.getElementById('admin-users-table-wrapper');
  wrapper.innerHTML = `<div class="loading-overlay"><div class="spinner"></div><span>Loading users…</span></div>`;
  try {
    const res = await api.get('/users');
    state.adminUsers = res.users || res || [];
  } catch {
    state.adminUsers = MOCK_USERS;
  }
  renderAdminUsersTable(state.adminUsers);
}

function renderAdminUsersTable(users) {
  const wrapper = document.getElementById('admin-users-table-wrapper');
  if (!users.length) {
    wrapper.innerHTML = `<div class="table-empty"><div class="table-empty-icon">👥</div><div class="table-empty-title">No users found</div></div>`;
    return;
  }
  const roleClass = { admin: 'badge-danger', auditor: 'badge-info', user: 'badge-neutral' };
  wrapper.innerHTML = `
    <table>
      <thead>
        <tr>
          <th>User</th>
          <th>Email</th>
          <th>Role</th>
          <th>Joined</th>
          <th>Status</th>
          <th>Actions</th>
        </tr>
      </thead>
      <tbody>
        ${users.map(u => `
          <tr>
            <td>
              <div style="display:flex;align-items:center;gap:0.5rem">
                <div class="user-avatar" style="width:28px;height:28px;font-size:0.7rem">${(u.name || u.email || 'U').split(' ').map(w=>w[0]).join('').slice(0,2).toUpperCase()}</div>
                <span style="font-weight:500">${escHtml(u.name || '—')}</span>
              </div>
            </td>
            <td>${escHtml(u.email || '—')}</td>
            <td><span class="badge ${roleClass[u.role] || 'badge-neutral'}">${escHtml(u.role || 'user')}</span></td>
            <td>${formatDate(u.created_at || null)}</td>
            <td><span class="badge ${u.is_active !== false ? 'badge-success' : 'badge-neutral'}">${u.is_active !== false ? '● Active' : '○ Inactive'}</span></td>
            <td>
              <div style="display:flex;gap:0.5rem">
                <button class="btn btn-secondary btn-sm">Edit</button>
                ${u.id !== state.currentUser?.id
                  ? `<button class="btn btn-danger btn-sm" onclick="adminDeleteUser('${u.id}')">Disable</button>`
                  : `<span class="badge badge-neutral">You</span>`}
              </div>
            </td>
          </tr>
        `).join('')}
      </tbody>
    </table>`;
}

function filterAdminUsers(query) {
  const q = query.toLowerCase();
  const filtered = state.adminUsers.filter(u =>
    (u.name  || '').toLowerCase().includes(q) ||
    (u.email || '').toLowerCase().includes(q) ||
    (u.role  || '').toLowerCase().includes(q)
  );
  renderAdminUsersTable(filtered);
}

async function adminDeleteUser(userId) {
  if (!confirm('Disable this user account?')) return;
  try {
    await api.delete(`/users/${userId}`);
    state.adminUsers = state.adminUsers.filter(u => u.id !== userId);
    renderAdminUsersTable(state.adminUsers);
    showToast('User disabled', 'The account has been deactivated.', 'success');
  } catch (err) {
    showToast('Error', err.message || 'Failed to disable user', 'error');
  }
}

// ── AUDIT REPORT ──────────────────────────────────────────
async function handleAuditReport(event) {
  event.preventDefault();
  const docId    = document.getElementById('audit-doc-id').value.trim();
  const template = document.getElementById('audit-template').value;
  const format   = document.getElementById('audit-format').value;
  const btn      = document.getElementById('audit-submit-btn');
  const spinner  = document.getElementById('audit-spinner');
  const btnText  = document.getElementById('audit-btn-text');

  btn.disabled = true;
  spinner.classList.remove('hidden');
  btnText.textContent = 'Generating…';

  try {
    const res = await api.post('/audit/report', {
      document_id:     docId,
      template:        template,
      output_format:   format,
    });
    const output = res.rendered || res.output || res.result || '(No output returned)';
    document.getElementById('audit-empty-state').classList.add('hidden');
    const pre = document.getElementById('audit-output-pre');
    pre.classList.remove('hidden');
    pre.textContent = output;
    document.getElementById('audit-output-meta').textContent =
      `Rendered at ${new Date().toLocaleTimeString()} · Document: ${docId}`;
    document.getElementById('audit-copy-btn').style.display = '';
    showToast('Report generated', 'Your audit report is ready.', 'success');
  } catch (err) {
    showToast('Report Error', err.message || 'Failed to generate report', 'error');
  } finally {
    btn.disabled = false;
    spinner.classList.add('hidden');
    btnText.textContent = 'Render Report';
  }
}

function clearAuditForm() {
  document.getElementById('audit-doc-id').value   = '';
  document.getElementById('audit-template').value = '';
  document.getElementById('audit-empty-state').classList.remove('hidden');
  document.getElementById('audit-output-pre').classList.add('hidden');
  document.getElementById('audit-copy-btn').style.display = 'none';
  document.getElementById('audit-output-meta').textContent = 'No report generated yet';
}

function copyAuditOutput() {
  const text = document.getElementById('audit-output-pre').textContent;
  navigator.clipboard.writeText(text).then(() => {
    showToast('Copied', 'Report output copied to clipboard.', 'success');
  });
}

// ── TOAST NOTIFICATIONS ───────────────────────────────────
const TOAST_ICONS = {
  success: `<svg class="toast-icon" viewBox="0 0 24 24" fill="none" stroke="#16a34a" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="9 12 11 14 15 10"/></svg>`,
  error:   `<svg class="toast-icon" viewBox="0 0 24 24" fill="none" stroke="#dc2626" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>`,
  warning: `<svg class="toast-icon" viewBox="0 0 24 24" fill="none" stroke="#d97706" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>`,
  info:    `<svg class="toast-icon" viewBox="0 0 24 24" fill="none" stroke="#0284c7" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>`,
};

function showToast(title, message, type = 'info', duration = 4500) {
  const container = document.getElementById('toast-container');
  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  toast.innerHTML = `
    ${TOAST_ICONS[type] || TOAST_ICONS.info}
    <div class="toast-body">
      <div class="toast-title">${escHtml(title)}</div>
      ${message ? `<div class="toast-message">${escHtml(message)}</div>` : ''}
    </div>
    <button class="toast-close" onclick="dismissToast(this.parentElement)">
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
    </button>`;
  container.appendChild(toast);
  setTimeout(() => dismissToast(toast), duration);
}

function dismissToast(el) {
  if (!el || el._dismissing) return;
  el._dismissing = true;
  el.classList.add('removing');
  setTimeout(() => el.remove(), 310);
}

// ── MODALS ────────────────────────────────────────────────
function openModal(id)  { document.getElementById(id)?.classList.add('open'); }
function closeModal(id) { document.getElementById(id)?.classList.remove('open'); }

// Close on backdrop click
document.addEventListener('click', e => {
  if (e.target.classList.contains('modal-backdrop')) {
    e.target.classList.remove('open');
  }
});

// ── USER MENU ─────────────────────────────────────────────
function closeUserMenu() {
  document.getElementById('user-menu-dropdown')?.classList.remove('open');
}

document.addEventListener('click', e => {
  const btn = document.getElementById('user-menu-btn');
  const dd  = document.getElementById('user-menu-dropdown');
  if (!btn || !dd) return;
  if (btn.contains(e.target)) {
    dd.classList.toggle('open');
  } else if (!dd.contains(e.target)) {
    dd.classList.remove('open');
  }
});

// ── PROGRESS SIMULATION ───────────────────────────────────
function simulateProgress(barId) {
  const bar = document.getElementById(barId);
  if (!bar) return null;
  let pct = 0;
  return setInterval(() => {
    pct = Math.min(pct + Math.random() * 15, 90);
    bar.style.width = pct + '%';
  }, 250);
}

// ── MOCK DATA (fallback when API unreachable) ─────────────
const MOCK_DOCUMENTS = [
  { id: 'doc_a1b2c3d4', title: 'Q3 Financial Report',         filename: 'q3_financial_report.pdf',        size: 2_457_600, created_at: '2024-09-30T14:22:00Z', workspace: 'Finance Ops',  workspace_name: 'Finance Ops'  },
  { id: 'doc_b2c3d4e5', title: 'Partnership Agreement v2',    filename: 'partnership_agreement_v2.docx',  size:   512_000, created_at: '2024-10-12T09:15:00Z', workspace: 'Legal',        workspace_name: 'Legal'        },
  { id: 'doc_c3d4e5f6', title: 'Vendor Contract — AWS 2024',  filename: 'vendor_contract_aws_2024.pdf',   size: 1_024_000, created_at: '2024-10-18T11:00:00Z', workspace: 'Procurement',  workspace_name: 'Procurement'  },
  { id: 'doc_d4e5f6g7', title: 'NDA — Acme Corp',             filename: 'nda_acme_corp.pdf',              size:   204_800, created_at: '2024-10-20T16:45:00Z', workspace: 'Legal',        workspace_name: 'Legal'        },
  { id: 'doc_e5f6g7h8', title: 'Employee Handbook 2024',      filename: 'employee_handbook_2024.pdf',     size: 3_145_728, created_at: '2024-08-01T08:00:00Z', workspace: 'HR',           workspace_name: 'HR'           },
  { id: 'doc_f6g7h8i9', title: 'Security Policy v3.1',        filename: 'security_policy_v3.1.docx',     size:   307_200, created_at: '2024-07-15T10:30:00Z', workspace: 'IT Ops',       workspace_name: 'IT Ops'       },
  { id: 'doc_g7h8i9j0', title: 'Board Meeting Minutes Oct-24',filename: 'board_minutes_oct24.docx',      size:   122_880, created_at: '2024-10-25T17:00:00Z', workspace: 'Executive',    workspace_name: 'Executive'    },
  { id: 'doc_h8i9j0k1', title: 'Product Roadmap H1-2025',    filename: 'product_roadmap_h1_2025.pptx',  size: 5_242_880, created_at: '2024-10-15T13:20:00Z', workspace: 'Product',      workspace_name: 'Product'      },
];

const MOCK_WORKSPACES = [
  { id: 'ws_001', name: 'Finance Ops',  description: 'Financial statements, reports, and budget docs',      document_count: 34, member_count: 6, storage_used: 104_857_600 },
  { id: 'ws_002', name: 'Legal',        description: 'Contracts, NDAs, compliance, and regulatory files',   document_count: 87, member_count: 4, storage_used:  52_428_800 },
  { id: 'ws_003', name: 'HR',           description: 'Employee records, policies, and onboarding materials', document_count: 55, member_count: 3, storage_used:  26_214_400 },
  { id: 'ws_004', name: 'IT Ops',       description: 'Infrastructure docs, runbooks, and security policies', document_count: 29, member_count: 8, storage_used:  15_728_640 },
  { id: 'ws_005', name: 'Product',      description: 'Roadmaps, specs, and design documentation',            document_count: 63, member_count: 12, storage_used: 209_715_200 },
  { id: 'ws_006', name: 'Executive',    description: 'Board materials, M&A, and strategic documents',        document_count: 18, member_count: 5, storage_used:  31_457_280 },
];

const MOCK_USERS = [
  { id: 'usr_001', name: 'Alice Chen',    email: 'alice@vaultsync.io',  role: 'admin',   is_active: true,  created_at: '2023-01-15T00:00:00Z' },
  { id: 'usr_002', name: 'Bob Martinez',  email: 'bob@vaultsync.io',    role: 'auditor', is_active: true,  created_at: '2023-03-22T00:00:00Z' },
  { id: 'usr_003', name: 'Carol White',   email: 'carol@vaultsync.io',  role: 'user',    is_active: true,  created_at: '2023-06-10T00:00:00Z' },
  { id: 'usr_004', name: 'David Park',    email: 'david@vaultsync.io',  role: 'user',    is_active: true,  created_at: '2024-01-05T00:00:00Z' },
  { id: 'usr_005', name: 'Emma Thompson', email: 'emma@vaultsync.io',   role: 'user',    is_active: false, created_at: '2024-02-18T00:00:00Z' },
];

// ── HELPERS ───────────────────────────────────────────────
function escHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#039;');
}

function formatBytes(bytes, short = false) {
  if (!bytes || bytes === 0) return '0 B';
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(1024));
  const val = (bytes / Math.pow(1024, i)).toFixed(short && i > 0 ? 0 : 1);
  return `${val} ${sizes[i]}`;
}

function formatDate(dateStr) {
  if (!dateStr) return '—';
  try {
    return new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', year: 'numeric' }).format(new Date(dateStr));
  } catch { return '—'; }
}

function docTypeEmoji(filename) {
  if (!filename) return '📄';
  const ext = filename.split('.').pop().toLowerCase();
  const map = { pdf: '📕', doc: '📘', docx: '📘', xls: '📗', xlsx: '📗', ppt: '📙', pptx: '📙', txt: '📝', csv: '📊', zip: '📦', png: '🖼️', jpg: '🖼️', jpeg: '🖼️' };
  return map[ext] || '📄';
}

function docIconClass(filename) {
  const ext = (filename || '').split('.').pop().toLowerCase();
  const map = { pdf: 'doc-icon-pdf', doc: 'doc-icon-doc', docx: 'doc-icon-doc', xls: 'doc-icon-xls', xlsx: 'doc-icon-xls', ppt: 'doc-icon-ppt', pptx: 'doc-icon-ppt', txt: 'doc-icon-txt' };
  return map[ext] || 'doc-icon-gen';
}

function sleep(ms) { return new Promise(res => setTimeout(res, ms)); }

// ── DRAG AND DROP ON DOCUMENTS PAGE ──────────────────────
document.addEventListener('dragover',  e => { if (getRoute() === 'documents') e.preventDefault(); });
document.addEventListener('drop', e => {
  if (getRoute() !== 'documents') return;
  e.preventDefault();
  const files = Array.from(e.dataTransfer.files);
  if (files.length) {
    files.forEach(f => uploadSingleFile(f).then(() => loadDocuments()));
  }
});

// ── KEYBOARD SHORTCUTS ────────────────────────────────────
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') {
    document.querySelectorAll('.modal-backdrop.open').forEach(m => m.classList.remove('open'));
    closeUserMenu();
  }
  if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
    e.preventDefault();
    document.getElementById('global-search')?.focus();
  }
});

// ── GLOBAL SEARCH (stub) ──────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  const searchInput = document.getElementById('global-search');
  if (searchInput) {
    searchInput.addEventListener('keydown', e => {
      if (e.key === 'Enter' && searchInput.value.trim()) {
        navigate('documents');
        showToast('Search', `Showing results for "${searchInput.value.trim()}"`, 'info');
      }
    });
  }
});

// ── FORM BINDINGS ─────────────────────────────────────────
function bindForms() {
  document.getElementById('login-form')?.addEventListener('submit', handleLogin);
  document.getElementById('register-form')?.addEventListener('submit', handleRegister);
  document.getElementById('profile-form')?.addEventListener('submit', handleProfileUpdate);
  document.getElementById('audit-form')?.addEventListener('submit', handleAuditReport);
  document.getElementById('workspace-form')?.addEventListener('submit', handleCreateWorkspace);
}

// ── BOOT ──────────────────────────────────────────────────
(function boot() {
  bindForms();
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindForms);
  }

  const token = loadToken();

  if (token) {
    const payload = decodeJwt(token);
    if (payload) {
      state.currentUser = {
        id:    payload.sub   || payload.user_id || null,
        name:  payload.name  || payload.email?.split('@')[0] || 'User',
        email: payload.email || '',
        role:  payload.role  || 'user',
      };
    } else {
      clearToken();
    }
  }

  // Hash routing
  window.addEventListener('hashchange', handleRoute);
  handleRoute();
})();
