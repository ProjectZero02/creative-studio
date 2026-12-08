/**
 * Copyright 2026 Google LLC
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

/**
 * <gm-chat-nav>: the top of the side menu.
 *
 * Always: New chat and Library. When the menu is open: a search box,
 * Projects (folders of chats) and Recents (chats grouped Today, Yesterday,
 * Previous 7 days, Older), like ChatGPT and Gemini. Data comes from
 * /api/chats and /api/projects (routers/chats_router.py).
 *
 * Talking to the Home chat (<gm-home-chat>) goes through window events, so
 * it works on any page:
 *   gm-open-chat {id}          open a saved chat
 *   gm-new-chat {project_id}   start an empty chat (optionally in a project)
 *   gm-chats-changed           the list changed: reload it
 *   gm-active-chat {id}        the Home chat now shows this chat
 *   gm-active-project {id}     the project page (<gm-project-view>) shows this project
 * When Home is not on screen, it asks Mesop to open /home?chat=<id>
 * (or ?new=1&project=<id>) through navEvent. A project's name opens its page
 * (/project?id=<id>); the caret beside it shows or hides its chats.
 *
 * Sharing is view only: "Share" in a chat's or project's menu opens a dialog
 * (an email field with suggestions from /api/people, the people who can
 * view it, Remove). "Shared with me" lists what colleagues shared
 * (/api/shared); those open read-only and have no menu.
 */
import { LitElement, css, html, nothing, svg as svgPart } from '/ui/vendor/lit-3.2.1.js';

const OPEN_KEY = 'gm-nav-projects-open';
// The five things Home makes. A row sets Home's mode (window event
// gm-pick-kind {kind}); on another page it opens /home?mode=<kind>.
const KINDS = ['image', 'video', 'music', 'voice', 'film'];
// The menu's own icons: one set, drawn with 1.8px round strokes on the 24px
// grid (an array of paths = a stroke icon). They replace a mix of filled
// Material glyphs of different weights.
const KIND_ICON = {
  image: ['M3.75 6.5a2.75 2.75 0 0 1 2.75-2.75h11a2.75 2.75 0 0 1 2.75 2.75v11a2.75 2.75 0 0 1-2.75 2.75h-11a2.75 2.75 0 0 1-2.75-2.75z',
    'M9 7.6a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3z', 'm20.25 15-4.5-4.5L7 19.25'],
  video: ['M3.25 8A2.75 2.75 0 0 1 6 5.25h7.5A2.75 2.75 0 0 1 16.25 8v8a2.75 2.75 0 0 1-2.75 2.75H6A2.75 2.75 0 0 1 3.25 16z',
    'm16.25 10.25 4.5-2.75v9l-4.5-2.75'],
  music: ['M9 17.5V5.75l11-2V15.5', 'M6.5 15a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5z', 'M17.5 13a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5z'],
  voice: ['M10 4.75a3.5 3.5 0 1 1 0 7 3.5 3.5 0 0 1 0-7z', 'M3.75 20.25c0-3.2 2.7-5.5 6.25-5.5s6.25 2.3 6.25 5.5',
    'M17.25 6.5a4.5 4.5 0 0 1 0 5.5', 'M19.75 4.25a8 8 0 0 1 0 10'],
  film: ['M3.75 9.75h16.5v8a2.5 2.5 0 0 1-2.5 2.5H6.25a2.5 2.5 0 0 1-2.5-2.5z',
    'M3.9 9.6 3.4 7.4a2.5 2.5 0 0 1 1.85-3l10.5-2.5a2.5 2.5 0 0 1 3 1.85l.5 2.2z', 'm8.3 4.3 2.7 3.6', 'm13.6 3.05 2.7 3.6'],
};
// How long "Chat deleted · Undo" stays before the delete is sent.
const UNDO_MS = 5000;

const ICON = {
  newchat: ['M11.5 4.25H6.75a2.5 2.5 0 0 0-2.5 2.5v10.5a2.5 2.5 0 0 0 2.5 2.5h10.5a2.5 2.5 0 0 0 2.5-2.5V12.5',
    'M17.4 3.85a1.9 1.9 0 0 1 2.7 2.7l-7.6 7.6-3.5.8.8-3.5z'],
  library: ['M7.25 3.75h10a3 3 0 0 1 3 3v10', 'M3.75 9.25a2.5 2.5 0 0 1 2.5-2.5h8.5a2.5 2.5 0 0 1 2.5 2.5v8.5a2.5 2.5 0 0 1-2.5 2.5h-8.5a2.5 2.5 0 0 1-2.5-2.5z',
    'm3.9 17 3.6-3.6 3 3 2-2 4.6 4.6'],
  search: ['M10.75 4.25a6.5 6.5 0 1 1 0 13 6.5 6.5 0 0 1 0-13z', 'm15.5 15.5 4.25 4.25'],
  folder: 'M10 4H4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-8z',
  folderOpen: 'M20 6h-8l-2-2H4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2zm0 12H4V8h16z',
  add: 'M19 13h-6v6h-2v-6H5v-2h6V5h2v6h6z',
  more: 'M6 10a2 2 0 1 0 0 4 2 2 0 0 0 0-4zm6 0a2 2 0 1 0 0 4 2 2 0 0 0 0-4zm6 0a2 2 0 1 0 0 4 2 2 0 0 0 0-4z',
  caret: 'M10 6 8.6 7.4l4.6 4.6-4.6 4.6L10 18l6-6z',
  pin: 'M16 9V4h1V2H7v2h1v5l-2 2v2h5.2v7h1.6v-7H18v-2z',
  people: ['M9 4.75a3.25 3.25 0 1 1 0 6.5 3.25 3.25 0 0 1 0-6.5z', 'M3.25 19.25c0-3 2.6-5.25 5.75-5.25s5.75 2.25 5.75 5.25',
    'M15.5 5a3 3 0 0 1 0 6', 'M17.25 14.25c2.1.5 3.5 2.3 3.5 5'],
};
const svg = (d, size = 20) => (Array.isArray(d)
  ? html`<svg class="stroke" viewBox="0 0 24 24" width=${size} height=${size} aria-hidden="true">${d.map((p) => svgPart`<path d=${p}></path>`)}</svg>`
  : html`<svg viewBox="0 0 24 24" width=${size} height=${size} aria-hidden="true"><path d=${d}></path></svg>`);

/** "today" | "yesterday" | "week" | "older" for an ISO time. */
export function dateGroup(iso, now = new Date()) {
  const t = new Date(iso || 0);
  if (Number.isNaN(t.getTime())) return 'older';
  const start = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const day = 86400000;
  if (t.getTime() >= start) return 'today';
  if (t.getTime() >= start - day) return 'yesterday';
  if (t.getTime() >= start - 7 * day) return 'week';
  return 'older';
}

async function api(method, url, body) {
  const r = await fetch(url, {
    method,
    credentials: 'same-origin',
    headers: body ? { 'Content-Type': 'application/json' } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!r.ok) {
    const err = new Error(String(r.status));
    err.status = r.status;
    try { err.detail = (await r.json()).detail || ''; } catch (_) { err.detail = ''; }
    throw err;
  }
  return r.status === 204 ? {} : r.json();
}

const fill = (text, name) => String(text || '').replace('{name}', name || '');

class GmChatNav extends LitElement {
  static properties = {
    open: { type: Boolean, reflect: true },
    current: { type: String }, // the page route, for the Library highlight
    stringsJson: { type: String },
    navEvent: { type: String },
    _chats: { state: true },
    _projects: { state: true },
    _filter: { state: true },
    _openProjects: { state: true },
    _menu: { state: true }, // {kind: 'chat'|'project', id, anchor: DOMRect, x, y}
    _sub: { state: true }, // the "Move to project" submenu: {x, y} or null
    _renaming: { state: true }, // {kind, id}
    _adding: { state: true }, // typing a new project name
    _confirm: { state: true }, // project id waiting for a second Delete click (it still has chats)
    _gone: { state: true }, // a chat just deleted, shown with Undo: {chat, timer}
    _active: { state: true },
    _activeProject: { state: true },
    _shared: { state: true }, // {chats, projects} others shared with me
    _sharing: { state: true }, // the Share dialog: {kind, id, name, people, error, busy}
    _suggest: { state: true }, // email suggestions for the Share field
  };

  constructor() {
    super();
    this.open = false;
    this.current = '';
    this.stringsJson = '{}';
    this.navEvent = '';
    this._chats = [];
    this._projects = [];
    this._filter = '';
    this._menu = null;
    this._sub = null;
    this._renaming = null;
    this._adding = false;
    this._confirm = '';
    this._gone = null;
    this._active = '';
    this._activeProject = '';
    this._shared = { chats: [], projects: [] };
    this._sharing = null;
    this._suggest = [];
    this._onActiveProject = (e) => {
      this._activeProject = (e.detail && e.detail.id) || '';
      if (this._activeProject) this._active = ''; // the project page shows no chat
    };
    try { this._openProjects = new Set(JSON.parse(localStorage.getItem(OPEN_KEY) || '[]')); } catch (_) { this._openProjects = new Set(); }
    this._onChanged = () => this._load();
    this._onActive = (e) => { this._active = (e.detail && e.detail.id) || ''; };
    this._kind = window.gmKind || '';
    this._onKind = (e) => { this._kind = (e.detail && e.detail.kind) || ''; this.requestUpdate(); };
    this._onDocClick = (e) => { if (this._menu && !e.composedPath().includes(this)) this._closeMenu(); };
    // The menu floats over the page (position: fixed): a scroll or resize
    // would leave it behind its row, so it closes instead.
    this._onViewport = (e) => {
      if (!this._menu) return;
      if (e && e.type === 'scroll' && e.composedPath().some((n) => n.classList && n.classList.contains('menu'))) return;
      this._closeMenu();
    };
    // Leaving the page finishes a delete that is waiting on its Undo.
    this._onLeave = () => this._flushDelete(true);
  }

  get _s() {
    try { return JSON.parse(this.stringsJson || '{}'); } catch (_) { return {}; }
  }

  connectedCallback() {
    super.connectedCallback();
    window.addEventListener('gm-chats-changed', this._onChanged);
    window.addEventListener('gm-active-chat', this._onActive);
    window.addEventListener('gm-active-project', this._onActiveProject);
    window.addEventListener('gm-kind-changed', this._onKind);
    document.addEventListener('click', this._onDocClick);
    window.addEventListener('scroll', this._onViewport, true);
    window.addEventListener('resize', this._onViewport);
    window.addEventListener('pagehide', this._onLeave);
    try {
      const url = new URL(window.location.href);
      this._activeProject = url.pathname === '/project' ? (url.searchParams.get('id') || window.gmActiveProject || '') : '';
      this._active = this._activeProject ? '' : (url.searchParams.get('chat') || window.gmActiveChat || '');
    } catch (_) { /* ignore */ }
    this._load();
    // The menu button opens and closes the side menu in the browser only
    // (theme_manager.js sets <html data-sidenav>), so follow that too.
    this._navObserver = new MutationObserver(() => this._syncOpen());
    this._navObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['data-sidenav'] });
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    window.removeEventListener('gm-chats-changed', this._onChanged);
    window.removeEventListener('gm-active-chat', this._onActive);
    window.removeEventListener('gm-active-project', this._onActiveProject);
    window.removeEventListener('gm-kind-changed', this._onKind);
    document.removeEventListener('click', this._onDocClick);
    window.removeEventListener('scroll', this._onViewport, true);
    window.removeEventListener('resize', this._onViewport);
    window.removeEventListener('pagehide', this._onLeave);
    this._navObserver?.disconnect();
    this._flushDelete(true);
  }

  _syncOpen() {
    const v = document.documentElement?.dataset.sidenav;
    if (v === 'open' || v === 'closed') this.open = v === 'open';
  }

  willUpdate(changed) {
    // Mesop may send the server's older open value; the page's own state wins.
    if (changed.has('open')) {
      const v = document.documentElement?.dataset.sidenav;
      if (v === 'open' || v === 'closed') this.open = v === 'open';
    }
  }

  updated(changed) {
    if (changed.has('open') && this.open) this._load();
  }

  async _load() {
    try {
      const [c, p] = await Promise.all([api('GET', '/api/chats'), api('GET', '/api/projects')]);
      // A chat waiting on its Undo stays out of the list until it is gone.
      const gone = this._gone && this._gone.chat.id;
      this._chats = (c.chats || []).filter((x) => x.id !== gone);
      this._projects = p.projects || [];
    } catch (_) { /* signed out or offline: keep what we have */ }
    try {
      const s = await api('GET', '/api/shared');
      this._shared = { chats: s.chats || [], projects: s.projects || [] };
    } catch (_) { /* keep what we have */ }
  }

  _changed() {
    window.dispatchEvent(new CustomEvent('gm-chats-changed'));
  }

  // ------------------------------------------------------------- navigation

  _home() { return document.querySelector('gm-home-chat') || this._findDeep('gm-home-chat'); }

  _findDeep(tag) {
    // Mesop renders web components in the light DOM, but be safe.
    const walk = (root) => {
      const hit = root.querySelector(tag);
      if (hit) return hit;
      for (const el of root.querySelectorAll('*')) if (el.shadowRoot) { const f = walk(el.shadowRoot); if (f) return f; }
      return null;
    };
    try { return walk(document); } catch (_) { return null; }
  }

  _go(url, params) {
    if (this.navEvent) this.dispatchEvent(new MesopEvent(this.navEvent, { url, params: params || {} }));
    else window.location.assign(url + (params ? `?${new URLSearchParams(params)}` : ''));
  }

  _newChat(projectId = '') {
    this._closeMenu();
    if (this._home()) window.dispatchEvent(new CustomEvent('gm-new-chat', { detail: { project_id: projectId } }));
    else this._go('/home', projectId ? { new: '1', project: projectId } : { new: '1' });
  }

  _pickKind(kind) {
    this._closeMenu();
    // Film has its own screen. Open it directly: going through
    // /home?mode=film drew the home page for a second and then jumped on.
    if (kind === 'film' && !this._home()) {
      if (window.location.pathname !== '/story') this._go('/story');
      return;
    }
    if (this._home()) window.dispatchEvent(new CustomEvent('gm-pick-kind', { detail: { kind } }));
    else this._go('/home', { mode: kind });
  }

  _openChat(id) {
    this._active = id;
    if (this._home()) window.dispatchEvent(new CustomEvent('gm-open-chat', { detail: { id } }));
    else this._go('/home', { chat: id });
  }

  _openProject(id) {
    this._closeMenu();
    this._activeProject = id;
    this._active = '';
    this._go('/project', { id });
  }

  // ------------------------------------------------------------- edits

  async _rename(kind, id, name) {
    // Enter saves, then the field leaves the page and blurs: save once.
    if (!this._renaming || this._renaming.id !== id) return;
    this._renaming = null;
    const value = (name || '').trim();
    if (!value) return;
    try {
      if (kind === 'chat') await api('PATCH', `/api/chats/${id}`, { title: value });
      else await api('PATCH', `/api/projects/${id}`, { name: value });
      this._changed();
    } catch (_) { this._load(); }
  }

  /**
   * One click deletes. A chat leaves the list at once and a short "Chat
   * deleted · Undo" note shows; the server delete runs when the note goes
   * (or the page closes), so Undo just puts it back. A project that still
   * holds chats asks once more ("Delete? Chats stay").
   */
  async _delete(kind, id) {
    if (kind === 'project') {
      const full = this._chats.some((c) => c.project_id === id);
      if (full && this._confirm !== id) { this._confirm = id; return; }
      this._confirm = '';
      this._closeMenu();
      try {
        await api('DELETE', `/api/projects/${id}`);
        if (id === this._activeProject) { this._activeProject = ''; this._go('/home'); }
        this._changed();
      } catch (_) { this._load(); }
      return;
    }
    this._closeMenu();
    const chat = this._chats.find((c) => c.id === id);
    if (!chat) return;
    this._flushDelete(); // one waiting delete at a time
    this._chats = this._chats.filter((c) => c.id !== id);
    if (id === this._active) this._newChat();
    this._gone = { chat, timer: setTimeout(() => this._flushDelete(), UNDO_MS) };
  }

  /** Bring back the chat that was just deleted. */
  _undoDelete() {
    const g = this._gone;
    if (!g) return;
    clearTimeout(g.timer);
    this._gone = null;
    if (!this._chats.some((c) => c.id === g.chat.id)) this._chats = [...this._chats, g.chat];
  }

  /** Send the waiting delete now (`leaving`: the page is going, so it must outlive it). */
  async _flushDelete(leaving = false) {
    const g = this._gone;
    if (!g) return;
    clearTimeout(g.timer);
    this._gone = null;
    const url = `/api/chats/${g.chat.id}`;
    if (leaving) {
      try { fetch(url, { method: 'DELETE', credentials: 'same-origin', keepalive: true }); } catch (_) { /* best effort */ }
      return;
    }
    try { await api('DELETE', url); this._changed(); } catch (_) { this._load(); }
  }

  async _patchChat(id, patch) {
    this._closeMenu();
    try { await api('PATCH', `/api/chats/${id}`, patch); this._changed(); } catch (_) { this._load(); }
  }

  async _addProject(name) {
    if (!this._adding) return; // Enter already saved it (the blur follows)
    this._adding = false;
    const value = (name || '').trim();
    if (!value) return;
    try {
      const body = await api('POST', '/api/projects', { name: value });
      const id = body.project && body.project.id;
      if (id) this._toggleProject(id, true);
      this._changed();
    } catch (_) { this._load(); }
  }

  // ------------------------------------------------------------- sharing

  _shareUrl(s) { return `/api/${s.kind === 'chat' ? 'chats' : 'projects'}/${s.id}/share`; }

  async _share(kind, id, name) {
    this._menu = null;
    this._suggest = [];
    this._sharing = { kind, id, name, people: null, error: '', busy: false };
    await this.updateComplete;
    const dialog = this.renderRoot.querySelector('dialog.share');
    if (dialog && !dialog.open) dialog.showModal();
    dialog?.querySelector('input')?.focus();
    try {
      const body = await api('GET', this._shareUrl(this._sharing));
      if (this._sharing && this._sharing.id === id) this._sharing = { ...this._sharing, people: body.people || [] };
    } catch (_) {
      if (this._sharing && this._sharing.id === id) this._sharing = { ...this._sharing, people: [], error: this._s.share_failed || "Couldn't save. Try again." };
    }
  }

  _shareError(err) {
    const S = this._s;
    if (err && err.status === 400) return /you\./i.test(err.detail || '') ? (S.share_self || "That's your own email.") : (S.share_unknown || 'No active user has that email.');
    return S.share_failed || "Couldn't save. Try again.";
  }

  async _changeShare(method, email) {
    const s = this._sharing;
    const value = (email || '').trim();
    if (!s || !value || s.busy) return;
    this._sharing = { ...s, busy: true, error: '' };
    try {
      const body = await api(method, this._shareUrl(s), { email: value });
      if (!this._sharing || this._sharing.id !== s.id) return;
      this._sharing = { ...this._sharing, people: body.people || [], busy: false };
      if (method === 'POST') {
        const input = this.renderRoot.querySelector('dialog.share input');
        if (input) input.value = '';
        this._suggest = [];
      }
      this._changed();
    } catch (err) {
      if (this._sharing && this._sharing.id === s.id) this._sharing = { ...this._sharing, busy: false, error: this._shareError(err) };
    }
  }

  _onShareInput(e) {
    const q = e.target.value.trim();
    if (this._sharing && this._sharing.error) this._sharing = { ...this._sharing, error: '' };
    clearTimeout(this._suggestTimer);
    if (q.length < 2) { this._suggest = []; return; }
    this._suggestTimer = setTimeout(async () => {
      try { this._suggest = (await api('GET', `/api/people?q=${encodeURIComponent(q)}`)).people || []; } catch (_) { this._suggest = []; }
    }, 180);
  }

  _closeShare() {
    const dialog = this.renderRoot.querySelector('dialog.share');
    if (dialog && dialog.open) dialog.close(); // its close event clears _sharing
    else this._sharing = null;
  }

  _shareView() {
    const s = this._sharing;
    if (!s) return nothing;
    const S = this._s;
    const add = () => this._changeShare('POST', this.renderRoot.querySelector('dialog.share input')?.value);
    const people = s.people || [];
    return html`<dialog class="share" aria-labelledby="share-title" @close=${() => { this._sharing = null; this._suggest = []; }}
        @click=${(e) => { if (e.target === e.currentTarget) this._closeShare(); }}>
      <div class="share-body">
        <h2 id="share-title">${fill(S.share_title || 'Share \u201c{name}\u201d', s.name)}</h2>
        <p class="share-note">${S.share_note || 'People you add can view it. Only you can change it.'}</p>
        <form class="share-add" @submit=${(e) => { e.preventDefault(); add(); }}>
          <input type="email" list="gm-share-people" autocomplete="off" maxlength="320" dir="ltr"
            placeholder=${S.share_email || 'Add people by email'} aria-label=${S.share_email || 'Add people by email'}
            aria-invalid=${s.error ? 'true' : 'false'} aria-describedby="share-error" @input=${(e) => this._onShareInput(e)}>
          <datalist id="gm-share-people">${this._suggest.map((p) => html`<option value=${p.email}>${p.name || p.email}</option>`)}</datalist>
          <button type="submit" class="btn primary" ?disabled=${s.busy}>${S.share_add || 'Add'}</button>
        </form>
        <p id="share-error" class="share-error" role="alert">${s.error || ''}</p>
        <div class="share-label">${S.share_people || 'People with access'}</div>
        <ul class="share-people">
          ${s.people === null ? html`<li class="muted">\u2026</li>` : nothing}
          ${s.people !== null && !people.length ? html`<li class="muted">${S.share_none || 'Not shared with anyone yet.'}</li>` : nothing}
          ${people.map((p) => html`<li>
            <span class="who">${p.name ? html`<span class="nm">${p.name}</span>` : nothing}<span class="em" dir="ltr">${p.email}</span></span>
            <button type="button" class="btn quiet small" ?disabled=${s.busy} @click=${() => this._changeShare('DELETE', p.email)}
              aria-label=${(S.share_remove || 'Remove') + ': ' + p.email}>${S.share_remove || 'Remove'}</button>
          </li>`)}
        </ul>
        <div class="share-foot"><button type="button" class="btn quiet" @click=${() => this._closeShare()}>${S.share_done || 'Done'}</button></div>
      </div>
    </dialog>`;
  }

  _toggleProject(id, force) {
    const next = new Set(this._openProjects);
    const on = force ?? !next.has(id);
    if (on) next.add(id); else next.delete(id);
    this._openProjects = next;
    try { localStorage.setItem(OPEN_KEY, JSON.stringify([...next])); } catch (_) { /* ignore */ }
  }

  _closeMenu() {
    this._menu = null;
    this._sub = null;
  }

  /**
   * Open a row's "…" menu. It floats over the page (position: fixed, in
   * viewport coordinates), so the scrolling side menu never clips it: it
   * opens under the row, or above it when there is no room below.
   */
  _openMenu(e, kind, id) {
    e.stopPropagation();
    this._confirm = '';
    this._sub = null;
    if (this._menu && this._menu.id === id) { this._menu = null; return; }
    const anchor = e.currentTarget.getBoundingClientRect();
    this._menu = { kind, id, anchor, x: -9999, y: -9999 };
    this.updateComplete.then(() => {
      this._placeMenu();
      this.renderRoot.querySelector('.menu button')?.focus({ preventScroll: true });
    });
  }

  _rtl() { return getComputedStyle(this).direction === 'rtl'; }

  /** Put the open menu next to its row, inside the window. */
  _placeMenu() {
    const m = this._menu;
    const el = this.renderRoot.querySelector('.menu');
    if (!m || !el) return;
    const a = m.anchor;
    const { width: w, height: h } = el.getBoundingClientRect();
    const below = a.bottom + 4;
    const y = below + h > window.innerHeight - 8 ? Math.max(8, a.top - h - 4) : below;
    // Lined up with the row's end ("…" button), like before.
    const x0 = this._rtl() ? a.left : a.right - w;
    const x = Math.min(Math.max(8, x0), window.innerWidth - w - 8);
    if (x !== m.x || y !== m.y) this._menu = { ...m, x, y };
  }

  /** Open "Move to project" beside its item (left of it in Arabic). */
  _openSub(e, focus = false) {
    const item = (e && e.currentTarget) || this.renderRoot.querySelector('.menu .has-sub');
    if (!item) return;
    const r = item.getBoundingClientRect();
    this._sub = { item: r, x: -9999, y: -9999 };
    this.updateComplete.then(() => {
      const el = this.renderRoot.querySelector('.submenu');
      const s = this._sub;
      if (!el || !s) return;
      const { width: w, height: h } = el.getBoundingClientRect();
      const menu = this.renderRoot.querySelector('.menu').getBoundingClientRect();
      let x = this._rtl() ? menu.left - w + 2 : menu.right - 2;
      // No room on that side: open on the other one.
      if (x + w > window.innerWidth - 8 || x < 8) x = this._rtl() ? menu.right - 2 : menu.left - w + 2;
      const y = Math.min(Math.max(8, s.item.top - 6), window.innerHeight - h - 8);
      this._sub = { ...s, x, y };
      if (focus) el.querySelector('button')?.focus({ preventScroll: true });
    });
  }

  _closeSub(focusItem = false) {
    if (!this._sub) return;
    this._sub = null;
    if (focusItem) this.updateComplete.then(() => this.renderRoot.querySelector('.menu .has-sub')?.focus({ preventScroll: true }));
  }

  /** Arrow keys move through a menu; Esc and the "back" arrow step out. */
  _menuKey(e, sub) {
    const rtl = this._rtl();
    const inward = rtl ? 'ArrowLeft' : 'ArrowRight';
    const outward = rtl ? 'ArrowRight' : 'ArrowLeft';
    const box = this.renderRoot.querySelector(sub ? '.submenu' : '.menu');
    const items = box ? [...box.querySelectorAll('button')] : [];
    const at = items.indexOf(this.renderRoot.activeElement);
    let next = -1;
    if (e.key === 'ArrowDown') next = (at + 1) % items.length;
    else if (e.key === 'ArrowUp') next = (at - 1 + items.length) % items.length;
    else if (e.key === 'Home') next = 0;
    else if (e.key === 'End') next = items.length - 1;
    else if (e.key === 'Escape' || (sub && e.key === outward)) {
      e.preventDefault();
      e.stopPropagation();
      if (sub) { this._closeSub(true); return; }
      const id = this._menu && this._menu.id;
      this._closeMenu();
      this.updateComplete.then(() => this.renderRoot.querySelector(`.chat[data-id="${id}"] .more`)?.focus());
      return;
    } else if (!sub && e.key === inward && this.renderRoot.activeElement?.classList.contains('has-sub')) {
      e.preventDefault();
      this._openSub(null, true);
      return;
    } else if (e.key === 'Tab') { this._closeMenu(); return; }
    if (next >= 0) { e.preventDefault(); items[next].focus(); }
  }

  // ------------------------------------------------------------- drag and drop

  _drop(e, projectId) {
    e.preventDefault();
    e.currentTarget.classList.remove('over');
    const id = e.dataTransfer.getData('text/gm-chat');
    if (id) this._patchChat(id, { project_id: projectId });
  }

  // ------------------------------------------------------------- render

  _row({ icon, label, active, onClick, title }) {
    return html`<button type="button" class="row ${active ? 'active' : ''}" @click=${onClick} title=${this.open ? '' : (title || label)} aria-label=${label}>
      ${svg(icon, 20)}<span class="lbl">${label}</span></button>`;
  }

  _editor(kind, id, value) {
    const done = (e) => this._rename(kind, id, e.target.value);
    return html`<input class="edit" .value=${value} maxlength="80" aria-label=${this._s.rename || 'Rename'}
      @keydown=${(e) => { if (e.key === 'Enter') done(e); if (e.key === 'Escape') this._renaming = null; }}
      @blur=${done}>`;
  }

  _chatRow(c, indent = false) {
    const S = this._s;
    const title = c.title || S.untitled || 'New chat';
    if (this._renaming && this._renaming.id === c.id) return html`<div class="chat ${indent ? 'in' : ''}">${this._editor('chat', c.id, title)}</div>`;
    return html`<div data-id=${c.id} class="chat ${indent ? 'in' : ''} ${c.id === this._active ? 'active' : ''} ${this._menu && this._menu.id === c.id ? 'menuing' : ''}"
        draggable="true" @dragstart=${(e) => { e.dataTransfer.setData('text/gm-chat', c.id); e.dataTransfer.effectAllowed = 'move'; }}>
      <button type="button" class="chat-open" @click=${() => this._openChat(c.id)} title=${title}>
        ${c.pinned ? html`<span class="pin">${svg(ICON.pin, 14)}</span>` : nothing}<span class="t">${title}</span>
        ${(c.shared_with || []).length ? html`<span class="shared-mark" title=${S.is_shared || 'Shared'}>${svg(ICON.people, 15)}</span>` : nothing}</button>
      <button type="button" class="more" @click=${(e) => this._openMenu(e, 'chat', c.id)} aria-label=${(S.options || 'Options') + ': ' + title}>${svg(ICON.more, 18)}</button>
    </div>`;
  }

  _menuView() {
    const m = this._menu;
    if (!m) return nothing;
    const S = this._s;
    const style = `left:${m.x}px;top:${m.y}px`;
    if (m.kind === 'project') {
      const p = this._projects.find((x) => x.id === m.id);
      if (!p) return nothing;
      return html`<div class="menu" style=${style} role="menu" @keydown=${(e) => this._menuKey(e, false)}>
        <button role="menuitem" @click=${() => this._newChat(p.id)}>${S.new_in_project || 'New chat here'}</button>
        <button role="menuitem" @click=${() => { this._closeMenu(); this._renaming = { kind: 'project', id: p.id }; }}>${S.rename || 'Rename'}</button>
        <button role="menuitem" @click=${() => this._share('project', p.id, p.name)}>${S.share || 'Share'}</button>
        <button role="menuitem" class="danger" @click=${() => this._delete('project', p.id)}>${this._confirm === p.id ? (S.confirm_delete_project || 'Delete? Chats stay') : (S.delete || 'Delete')}</button>
      </div>`;
    }
    const c = this._chats.find((x) => x.id === m.id);
    if (!c) return nothing;
    const targets = this._projects.filter((p) => p.id !== c.project_id);
    const canMove = targets.length || c.project_id;
    const hover = () => { if (this._sub) this._closeSub(); };
    return html`<div class="menu" style=${style} role="menu" @keydown=${(e) => this._menuKey(e, false)}>
      <button role="menuitem" @pointerenter=${hover} @click=${() => { this._closeMenu(); this._renaming = { kind: 'chat', id: c.id }; }}>${S.rename || 'Rename'}</button>
      <button role="menuitem" @pointerenter=${hover} @click=${() => this._patchChat(c.id, { pinned: !c.pinned })}>${c.pinned ? (S.unpin || 'Unpin') : (S.pin || 'Pin')}</button>
      <button role="menuitem" @pointerenter=${hover} @click=${() => this._share('chat', c.id, c.title || S.untitled || 'New chat')}>${S.share || 'Share'}</button>
      ${canMove ? html`<button role="menuitem" class="has-sub ${this._sub ? 'open' : ''}" aria-haspopup="menu" aria-expanded=${this._sub ? 'true' : 'false'}
          @pointerenter=${(e) => { if (!this._sub) this._openSub(e); }}
          @click=${(e) => (this._sub ? this._closeSub() : this._openSub(e, e.detail === 0))}>
          <span class="grow">${S.move || 'Move to project'}</span><span class="chev">${svg(ICON.caret, 16)}</span></button>` : nothing}
      <button role="menuitem" class="danger" @pointerenter=${hover} @click=${() => this._delete('chat', c.id)}>${S.delete || 'Delete'}</button>
    </div>
    ${this._sub && canMove ? html`<div class="menu submenu" style=${`left:${this._sub.x}px;top:${this._sub.y}px`} role="menu"
        aria-label=${S.move || 'Move to project'} @keydown=${(e) => this._menuKey(e, true)}>
      ${targets.map((p) => html`<button role="menuitem" @click=${() => this._patchChat(c.id, { project_id: p.id })}>${svg(ICON.folder, 16)}<span class="grow">${p.name}</span></button>`)}
      ${c.project_id ? html`<button role="menuitem" @click=${() => this._patchChat(c.id, { project_id: '' })}>${S.no_project || 'Remove from project'}</button>` : nothing}
    </div>` : nothing}`;
  }

  /** "Chat deleted · Undo" for a few seconds after a delete. */
  _snack() {
    if (!this._gone) return nothing;
    const S = this._s;
    return html`<div class="snack" role="status">
      <span>${S.deleted || 'Chat deleted'}</span>
      <button type="button" @click=${() => this._undoDelete()}>${S.undo || 'Undo'}</button>
    </div>`;
  }

  _lists() {
    const S = this._s;
    const q = this._filter.trim().toLowerCase();
    const match = (c) => !q || (c.title || '').toLowerCase().includes(q);
    const chats = this._chats.filter(match);
    const groups = [
      ['pinned', S.pinned || 'Pinned'], ['today', S.today || 'Today'], ['yesterday', S.yesterday || 'Yesterday'],
      ['week', S.week || 'Previous 7 days'], ['older', S.older || 'Older'],
    ];
    const loose = chats.filter((c) => !c.project_id || q);
    const byGroup = {};
    loose.forEach((c) => { const g = c.pinned ? 'pinned' : dateGroup(c.updated_at); (byGroup[g] ||= []).push(c); });
    return html`
      <label class="search">${svg(ICON.search, 18)}<input type="search" .value=${this._filter} placeholder=${S.search || 'Search chats'}
        aria-label=${S.search || 'Search chats'} @input=${(e) => { this._filter = e.target.value; }}></label>

      ${q ? nothing : html`<div class="head"><span>${S.projects || 'Projects'}</span>
          <button type="button" class="head-btn" @click=${() => { this._adding = true; this.updateComplete.then(() => this.renderRoot.querySelector('.new-project')?.focus()); }}
            aria-label=${S.new_project || 'New project'} title=${S.new_project || 'New project'}>${svg(ICON.add, 18)}</button></div>
        ${this._adding ? html`<div class="chat"><input class="edit new-project" maxlength="60" placeholder=${S.project_name || 'Project name'}
            @keydown=${(e) => { if (e.key === 'Enter') this._addProject(e.target.value); if (e.key === 'Escape') this._adding = false; }}
            @blur=${(e) => this._addProject(e.target.value)}></div>` : nothing}
        ${!this._projects.length && !this._adding ? html`<p class="empty">${S.projects_empty || 'Group chats for one client or campaign.'}</p>` : nothing}
        ${this._projects.map((p) => {
          const open = this._openProjects.has(p.id);
          const inside = this._chats.filter((c) => c.project_id === p.id);
          return html`<div class="project" @dragover=${(e) => { e.preventDefault(); e.currentTarget.classList.add('over'); }}
              @dragleave=${(e) => e.currentTarget.classList.remove('over')} @drop=${(e) => this._drop(e, p.id)}>
            ${this._renaming && this._renaming.id === p.id ? html`<div class="chat">${this._editor('project', p.id, p.name)}</div>` : html`
            <div data-id=${p.id} class="chat proj ${p.id === this._activeProject ? 'active' : ''} ${this._menu && this._menu.id === p.id ? 'menuing' : ''}">
              <button type="button" class="caret-btn" @click=${() => this._toggleProject(p.id)} aria-expanded=${open ? 'true' : 'false'}
                aria-label=${(S.show_chats || 'Show chats') + ': ' + p.name}><span class="caret ${open ? 'down' : ''}">${svg(ICON.caret, 16)}</span></button>
              <button type="button" class="chat-open" @click=${() => this._openProject(p.id)} title=${p.name}
                aria-current=${p.id === this._activeProject ? 'page' : 'false'}>${svg(open ? ICON.folderOpen : ICON.folder, 18)}<span class="t">${p.name}</span></button>
              <button type="button" class="more" @click=${(e) => this._openMenu(e, 'project', p.id)} aria-label=${(S.options || 'Options') + ': ' + p.name}>${svg(ICON.more, 18)}</button>
            </div>`}
            ${open ? html`${inside.map((c) => this._chatRow(c, true))}
              <button type="button" class="chat in add-here" @click=${() => this._newChat(p.id)}>${svg(ICON.add, 16)}<span class="t">${S.new_in_project || 'New chat here'}</span></button>` : nothing}
          </div>`;
        })}`}

      ${this._sharedList(match)}

      <div class="head"><span>${S.recents || 'Recents'}</span></div>
      ${!loose.length ? html`<p class="empty">${q ? (S.no_match || 'No chats match.') : (S.recents_empty || 'Your chats show up here.')}</p>` : nothing}
      ${groups.filter(([g]) => byGroup[g]).map(([g, label]) => html`<div class="group">${label}</div>${byGroup[g].map((c) => this._chatRow(c))}`)}
    `;
  }

  _sharedList(match) {
    const S = this._s;
    const chats = this._shared.chats.filter(match);
    const projects = this._shared.projects.filter((p) => match({ title: p.name }));
    if (!chats.length && !projects.length) return nothing;
    const by = (row) => fill(S.shared_by || 'Shared by {name}', row.owner);
    return html`<div class="head"><span>${S.shared || 'Shared with me'}</span></div>
      ${projects.map((p) => html`<div class="chat shared ${p.id === this._activeProject ? 'active' : ''}">
        <button type="button" class="chat-open" @click=${() => this._openProject(p.id)} title=${`${p.name}\n${by(p)}`}
          aria-current=${p.id === this._activeProject ? 'page' : 'false'}>${svg(ICON.folder, 18)}<span class="t">${p.name}</span></button></div>`)}
      ${chats.map((c) => {
        const title = c.title || S.untitled || 'New chat';
        return html`<div class="chat shared ${c.id === this._active ? 'active' : ''}">
          <button type="button" class="chat-open" @click=${() => this._openChat(c.id)} title=${`${title}\n${by(c)}`}>
            ${svg(ICON.people, 16)}<span class="t">${title}</span></button></div>`;
      })}`;
  }

  render() {
    const S = this._s;
    return html`
      <nav aria-label=${S.nav || 'Chats'}>
        ${this._row({ icon: ICON.newchat, label: S.new_chat || 'New chat', onClick: () => this._newChat() })}
        ${this._row({ icon: ICON.library, label: S.library || 'Library', active: /library/.test(this.current || ''), onClick: () => this._go('/library') })}
        <div class="kinds" role="group" aria-label=${S.create || 'Create'}>
          ${KINDS.map((k) => this._row({
            icon: KIND_ICON[k], label: S[`kind_${k}`] || k, onClick: () => this._pickKind(k),
            active: this._kind === k && /^\/(home)?$/.test(window.location.pathname),
          }))}
        </div>
        ${this.open ? html`<div class="lists">${this._lists()}</div>` : nothing}
        ${this._menuView()}
        ${this._snack()}
        ${this._shareView()}
      </nav>`;
  }

  static styles = css`
    :host { display: block; position: relative; font-family: var(--gm-font, 'Google Sans', system-ui, sans-serif); color: var(--sys-on-surface, #e8eaed); }
    * { box-sizing: border-box; }
    button { font: inherit; color: inherit; }
    svg { fill: currentColor; flex: none; }
    nav { display: flex; flex-direction: column; gap: 2px; }
    .kinds { display: flex; flex-direction: column; gap: 2px; margin: 8px 0 4px; }
    /* Rows match the rail's Mesop items: 40px, icon at 10px, pill shape. */
    /* Rows match the rail's other items: 40px, a 20px icon 10px in, so every
       icon sits on one centre line, open or closed. */
    .row { display: flex; align-items: center; gap: 14px; width: 100%; height: 40px; padding: 0 10px; border: 0; border-radius: 20px;
      background: transparent; cursor: pointer; text-align: start; font-size: 14px; color: var(--sys-on-surface, #e8eaed); overflow: hidden;
      transition: background-color 140ms ease, color 140ms ease; }
    .row svg { color: var(--sys-on-surface-variant, #9aa0a6); transition: color 140ms ease; }
    svg.stroke { fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
    .row:hover { background: var(--gm-hover, rgba(127, 127, 127, 0.12)); }
    .row:hover svg { color: var(--sys-on-surface, #e8eaed); }
    /* The open item: a primary tint and a primary icon, not just grey. */
    .row.active { background: var(--gm-active-nav, rgba(127, 127, 127, 0.18)); font-weight: 600; }
    .row.active svg { color: var(--sys-primary, #8ab4f8); }
    .row:focus-visible, .chat-open:focus-visible, .more:focus-visible, .caret-btn:focus-visible, .head-btn:focus-visible { outline: 2px solid var(--sys-primary, #8ab4f8); outline-offset: -2px; }
    .lbl { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; opacity: 1; transition: opacity 160ms ease 70ms; }
    :host(:not([open])) .lbl { opacity: 0; transition: opacity 70ms ease; }
    .lists { display: flex; flex-direction: column; gap: 1px; margin-top: 8px; animation: fade 220ms ease both; }
    @keyframes fade { from { opacity: 0; transform: translateY(-4px); } to { opacity: 1; transform: none; } }

    .search { display: flex; align-items: center; gap: 8px; height: 36px; padding: 0 12px; margin: 0 0 6px; border-radius: 18px;
      background: var(--gm-tonal, rgba(127, 127, 127, 0.1)); color: var(--sys-on-surface-variant, #9aa0a6); }
    .search input { flex: 1; min-width: 0; border: 0; outline: 0; background: transparent; color: var(--sys-on-surface, #e8eaed); font: inherit; font-size: 13.5px; unicode-bidi: plaintext; }
    .search input::-webkit-search-cancel-button { filter: grayscale(1); }
    .search input::-webkit-search-decoration { display: none; -webkit-appearance: none; }
    .search svg { flex: none; }
    .search:focus-within { outline: 2px solid var(--sys-primary, #8ab4f8); outline-offset: -2px; }

    .head { display: flex; align-items: center; justify-content: space-between; height: 32px; padding-block: 10px 0; padding-inline: 12px 6px;
      font-size: 11px; font-weight: 600; letter-spacing: 0.06em; text-transform: uppercase; color: var(--sys-on-surface-variant, #9aa0a6); }
    .head-btn { width: 28px; height: 28px; border: 0; border-radius: 50%; background: transparent; cursor: pointer; display: grid; place-items: center; color: var(--sys-on-surface-variant, #9aa0a6); }
    .head-btn:hover { background: var(--gm-hover, rgba(127, 127, 127, 0.12)); color: var(--sys-on-surface, #e8eaed); }
    .group { padding: 10px 12px 2px; font-size: 12px; color: var(--sys-on-surface-variant, #9aa0a6); }
    .empty { margin: 2px 12px 6px; font-size: 12.5px; line-height: 1.4; color: var(--sys-on-surface-variant, #9aa0a6); }

    .chat { position: relative; display: flex; align-items: center; height: 34px; border-radius: 17px; }
    .chat.in { padding-inline-start: 22px; }
    .chat:hover, .chat.menuing { background: var(--gm-hover, rgba(127, 127, 127, 0.12)); }
    .chat.active { background: var(--gm-active-nav, rgba(127, 127, 127, 0.18)); }
    .chat-open { flex: 1; min-width: 0; height: 100%; display: flex; align-items: center; gap: 6px; padding-block: 0; padding-inline: 12px 4px; border: 0; background: transparent;
      cursor: pointer; text-align: start; font-size: 13.5px; }
    .chat.in .chat-open { padding-inline-start: 10px; }
    .t { min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; unicode-bidi: plaintext; }
    /* Arabic has no capitals and is not letter-spaced. */
    :host(:lang(ar)) .head { text-transform: none; letter-spacing: 0; font-size: 12px; }
    .pin { display: inline-flex; color: var(--sys-on-surface-variant, #9aa0a6); }
    .proj .chat-open { padding-inline: 2px 4px; gap: 6px; }
    .proj svg { color: var(--sys-on-surface-variant, #9aa0a6); }
    .proj.active .chat-open { font-weight: 600; }
    .proj.active .chat-open svg { color: var(--sys-on-surface, #e8eaed); }
    .caret-btn { width: 26px; height: 26px; margin-inline-start: 4px; padding: 0; border: 0; border-radius: 50%; background: transparent; cursor: pointer;
      display: grid; place-items: center; flex: none; }
    .caret-btn:hover { background: var(--gm-tonal-hover, rgba(127, 127, 127, 0.16)); }
    .caret { display: inline-flex; transition: transform 160ms ease; }
    .caret.down { transform: rotate(90deg); }
    :host(:dir(rtl)) .caret:not(.down) { transform: scaleX(-1); }
    .more { width: 30px; height: 30px; margin-inline-end: 2px; border: 0; border-radius: 50%; background: transparent; cursor: pointer; display: grid; place-items: center;
      color: var(--sys-on-surface-variant, #9aa0a6); opacity: 0; }
    .chat:hover .more, .chat.menuing .more, .more:focus-visible { opacity: 1; }
    .more:hover { color: var(--sys-on-surface, #e8eaed); }
    .add-here { gap: 6px; padding-inline-end: 8px; border: 0; background: transparent; cursor: pointer; font-size: 13px; color: var(--sys-on-surface-variant, #9aa0a6); width: 100%; }
    .add-here svg { margin-inline-start: 10px; }
    .project.over { outline: 2px dashed var(--sys-primary, #8ab4f8); outline-offset: -2px; border-radius: 17px; }
    .edit { unicode-bidi: plaintext; width: 100%; height: 30px; margin: 0 2px; padding: 0 10px; border: 0; border-radius: 15px; outline: 2px solid var(--sys-primary, #8ab4f8);
      background: var(--gm-tonal, rgba(127, 127, 127, 0.1)); color: var(--sys-on-surface, #e8eaed); font: inherit; font-size: 13.5px; }

    /* The "…" menu floats over the page in viewport coordinates (placed by
       _placeMenu), so the scrolling side menu never cuts it off. */
    .menu { position: fixed; z-index: 1000; min-width: 190px; max-width: 240px; padding: 6px; border-radius: 14px;
      background: var(--gm-menu-bg, var(--sys-surface-container-high, #2b2f36)); box-shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
      display: flex; flex-direction: column; animation: fade 140ms ease both; }
    .menu button { display: flex; align-items: center; gap: 8px; min-height: 34px; padding: 0 10px; border: 0; border-radius: 9px; background: transparent;
      cursor: pointer; text-align: start; font-size: 13.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .menu button:hover, .menu .has-sub.open { background: var(--gm-hover, rgba(127, 127, 127, 0.14)); }
    .menu .grow { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; }
    .menu .chev { display: inline-flex; margin-inline-end: -4px; color: var(--sys-on-surface-variant, #9aa0a6); }
    :host(:dir(rtl)) .menu .chev { transform: scaleX(-1); }
    .submenu { max-height: min(320px, calc(100vh - 16px)); overflow-y: auto; }
    .submenu svg { color: var(--sys-on-surface-variant, #9aa0a6); }
    .menu .danger { color: #f28b82; }
    /* "Chat deleted · Undo", in the side menu just above its bottom items, for a few
       seconds (clear of the composer and the menu footer). */
    .snack { position: fixed; z-index: 1000; bottom: 132px; inset-inline-start: 20px; display: flex; align-items: center; gap: 12px;
      min-height: 44px; padding-block: 0; padding-inline: 16px 6px; border-radius: 12px; font-size: 14px;
      background: var(--sys-inverse-surface, #2b2f36); color: var(--sys-inverse-on-surface, #f1f3f4);
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.3); animation: snack-in 180ms ease both; }
    @keyframes snack-in { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
    .snack button { height: 34px; padding: 0 12px; border: 0; border-radius: 8px; background: transparent; cursor: pointer;
      font-weight: 600; color: var(--sys-inverse-primary, #8ab4f8); }
    .snack button:hover { background: rgba(127, 127, 127, 0.2); }
    .shared-mark { display: inline-flex; margin-inline-start: auto; color: var(--sys-on-surface-variant, #9aa0a6); }
    .chat.shared .chat-open { gap: 8px; }
    .chat.shared .chat-open svg { color: var(--sys-on-surface-variant, #9aa0a6); }

    /* The Share dialog: a native modal, so it sits above the side menu and
       the page in the top layer. */
    dialog.share { width: min(440px, calc(100vw - 32px)); max-height: min(560px, calc(100vh - 48px)); padding: 0; border: 0; border-radius: 20px;
      background: var(--gm-menu-bg, var(--sys-surface-container-high, #2b2f36)); color: var(--sys-on-surface, #e8eaed);
      box-shadow: 0 24px 60px rgba(0, 0, 0, 0.4); font-family: inherit; }
    dialog.share::backdrop { background: rgba(0, 0, 0, 0.45); }
    dialog.share[open] { animation: fade 160ms ease both; }
    .share-body { display: flex; flex-direction: column; padding: 22px 22px 16px; }
    .share-body h2 { margin: 0; font-size: 18px; font-weight: 500; line-height: 1.3; overflow-wrap: anywhere; }
    .share-note { margin: 6px 0 16px; font-size: 13px; line-height: 1.45; color: var(--sys-on-surface-variant, #9aa0a6); }
    .share-add { display: flex; gap: 8px; }
    .share-add input { flex: 1; min-width: 0; height: 40px; padding: 0 14px; border: 1px solid var(--sys-outline-variant, rgba(127, 127, 127, 0.35)); border-radius: 12px;
      background: transparent; color: inherit; font: inherit; font-size: 14px; text-align: start; }
    :host(:dir(rtl)) .share-add input:placeholder-shown { direction: rtl; }
    .share-add input:focus { outline: 2px solid var(--sys-primary, #8ab4f8); outline-offset: -1px; border-color: transparent; }
    .share-add input[aria-invalid="true"] { border-color: #f28b82; }
    .btn { height: 40px; padding: 0 18px; border: 0; border-radius: 20px; cursor: pointer; font-size: 14px; font-weight: 500; white-space: nowrap; }
    .btn.primary { background: var(--sys-primary, #8ab4f8); color: var(--sys-on-primary, #062e6f); }
    .btn.quiet { background: var(--gm-tonal, rgba(127, 127, 127, 0.12)); color: var(--sys-on-surface, #e8eaed); }
    .btn.quiet:hover { background: var(--gm-tonal-hover, rgba(127, 127, 127, 0.2)); }
    .btn.small { height: 30px; padding: 0 12px; font-size: 13px; }
    .btn:disabled { opacity: 0.55; cursor: default; }
    .share-error { min-height: 18px; margin: 6px 2px 4px; font-size: 12.5px; color: #f28b82; }
    .share-label { padding: 4px 2px 6px; font-size: 12px; font-weight: 600; color: var(--sys-on-surface-variant, #9aa0a6); }
    .share-people { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 2px; max-height: 240px; overflow: auto; }
    .share-people li { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 44px; padding: 4px 2px; }
    .share-people li.muted { font-size: 13px; color: var(--sys-on-surface-variant, #9aa0a6); }
    .who { display: flex; flex-direction: column; min-width: 0; }
    .who .nm { font-size: 14px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .who .em { font-size: 12.5px; color: var(--sys-on-surface-variant, #9aa0a6); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; text-align: start; unicode-bidi: plaintext; }
    .share-foot { display: flex; justify-content: flex-end; margin-top: 14px; }
    button:focus-visible, input:focus-visible { outline: 2px solid var(--sys-primary, #8ab4f8); outline-offset: 1px; }
    @media (prefers-reduced-motion: reduce) { .lists, .menu, .snack, dialog.share[open] { animation: none; } .lbl, .caret { transition: none; } }
  `;
}

if (!customElements.get('gm-chat-nav')) customElements.define('gm-chat-nav', GmChatNav);
