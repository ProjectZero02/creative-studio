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
 * <lang-manager>: non-visual. Mirrors <theme-manager> for the language.
 *
 * - Always sets <html lang> and <html dir> ("rtl" for Arabic) from `current`.
 * - When the user picked a language (`chosen`), saves it in localStorage and in
 *   the `gm_lang` cookie (read by the server for the first render and /login).
 * - On load, sends the saved language to the server, or (until the user picks)
 *   the browser language, if it differs from what the server rendered.
 */
import { LitElement } from '/ui/vendor/lit-3.2.1.js';

const LANGS = ['en', 'ar'];
const RTL = new Set(['ar']);
const KEY = 'lang';
const COOKIE = 'gm_lang';

function readStored() {
  try {
    const v = localStorage.getItem(KEY);
    return LANGS.includes(v) ? v : '';
  } catch (_) {
    return '';
  }
}

function browserLang() {
  const nav = (navigator.languages && navigator.languages[0]) || navigator.language || '';
  return nav.toLowerCase().startsWith('ar') ? 'ar' : 'en';
}

// Material icons whose glyph points along the reading direction. In RTL they
// get .gm-flip (assets/ui/rtl.css mirrors them). Media "play" stays as is.
const DIRECTIONAL_ICONS = new Set([
  'arrow_forward', 'arrow_back', 'arrow_forward_ios', 'arrow_back_ios', 'arrow_back_ios_new',
  'arrow_right_alt', 'arrow_left', 'arrow_right', 'chevron_right', 'chevron_left',
  'navigate_next', 'navigate_before', 'keyboard_arrow_right', 'keyboard_arrow_left',
  'east', 'west', 'trending_flat', 'first_page', 'last_page', 'menu_open', 'read_more',
  'send', 'redo', 'undo', 'reply', 'forward', 'login', 'logout', 'exit_to_app',
  'keyboard_double_arrow_right', 'keyboard_double_arrow_left', 'start', 'subdirectory_arrow_right',
]);
const ICON_SELECTOR = 'mat-icon, .material-icons, .material-symbols-outlined, .material-symbols-rounded';
let flipObserver = null;
let flipQueued = false;

function markIcons(root) {
  root.querySelectorAll(ICON_SELECTOR).forEach((el) => {
    const name = (el.getAttribute('fonticon') || el.textContent || '').trim();
    el.classList.toggle('gm-flip', DIRECTIONAL_ICONS.has(name));
  });
}

function clearIcons() {
  document.querySelectorAll('.gm-flip').forEach((el) => el.classList.remove('gm-flip'));
}

function watchIcons(rtl) {
  if (!rtl) {
    if (flipObserver) flipObserver.disconnect();
    flipObserver = null;
    clearIcons();
    return;
  }
  markIcons(document);
  if (flipObserver) return;
  flipObserver = new MutationObserver(() => {
    if (flipQueued) return;
    flipQueued = true;
    requestAnimationFrame(() => {
      flipQueued = false;
      markIcons(document);
    });
  });
  flipObserver.observe(document.body, { childList: true, subtree: true, characterData: true });
}

export function applyDocumentLang(lang) {
  const root = document.documentElement;
  const dir = RTL.has(lang) ? 'rtl' : 'ltr';
  if (root.getAttribute('lang') !== lang) root.setAttribute('lang', lang);
  if (root.getAttribute('dir') !== dir) root.setAttribute('dir', dir);
  if (document.body && document.body.getAttribute('dir') !== dir) document.body.setAttribute('dir', dir);
  if (document.body) watchIcons(dir === 'rtl');
}

// Tab title in the page language. Mesop sets document.title from @me.page
// (English) on each navigation, so a set title is re-applied when it changes.
let wantTitle = '';
let pageTitle = ''; // the last title Mesop set, restored when switching back
let titleObserver = null;

function applyTitle(title) {
  const before = wantTitle;
  wantTitle = title || '';
  if (!wantTitle) {
    if (titleObserver) titleObserver.disconnect();
    titleObserver = null;
    if (before && document.title === before && pageTitle) document.title = pageTitle;
    return;
  }
  if (document.title !== wantTitle) {
    if (document.title !== before) pageTitle = document.title;
    document.title = wantTitle;
  }
  if (titleObserver || !document.head) return;
  titleObserver = new MutationObserver(() => {
    if (!wantTitle || document.title === wantTitle) return;
    pageTitle = document.title;
    document.title = wantTitle;
  });
  titleObserver.observe(document.head, { childList: true, subtree: true, characterData: true });
}

class LangManager extends LitElement {
  static properties = {
    current: { type: String },
    chosen: { type: Boolean },
    title: { type: String },
    langLoaded: { type: String },
  };

  constructor() {
    super();
    this.current = 'en';
    this.chosen = false;
    this.title = '';
    this.langLoaded = '';
  }

  connectedCallback() {
    super.connectedCallback();
    applyDocumentLang(this.current);
    const stored = readStored();
    let want = '';
    let chosen = false;
    if (stored) {
      want = stored;
      chosen = true;
    } else if (!this.chosen) {
      want = browserLang();
    }
    if (want && (want !== this.current || chosen !== this.chosen) && this.langLoaded) {
      this.dispatchEvent(new MesopEvent(this.langLoaded, { lang: want, chosen }));
    }
  }

  updated(changed) {
    if (changed.has('current')) applyDocumentLang(this.current);
    if (changed.has('title')) applyTitle(this.title);
    if ((changed.has('current') || changed.has('chosen')) && this.chosen && LANGS.includes(this.current)) {
      try {
        localStorage.setItem(KEY, this.current);
      } catch (_) { /* private mode: the cookie still works */ }
      document.cookie = `${COOKIE}=${this.current}; path=/; max-age=31536000; samesite=lax`;
    }
  }

  render() {
    return '';
  }
}

// Dropdowns always open downwards. A select (mat-select) near the bottom of
// the window flips its panel above the field; move it back below and fit its
// height to the room left, so the list scrolls inside itself. Lives here
// because <lang-manager> is on every page; it runs once per page load.
const ABOVE = 'mat-mdc-select-panel-above';

function placeSelectBelow(pane) {
  if (!pane.classList || !pane.classList.contains(ABOVE)) return;
  const field = document.querySelector('.mat-mdc-select[aria-expanded="true"]');
  if (!field) return;
  const gap = 6;
  const margin = 8;
  const top = field.getBoundingClientRect().bottom;
  pane.classList.remove(ABOVE);
  pane.style.bottom = '';
  const panel = pane.querySelector('.mat-mdc-select-panel');
  // A usable list (at least 160px, never taller than the window); near the
  // bottom it slides up over its field so every option stays on screen.
  const room = Math.min(window.innerHeight - 2 * margin, Math.max(160, Math.floor(window.innerHeight - top - gap - margin)));
  if (panel) panel.style.maxHeight = `min(275px, ${room}px)`;
  const height = panel ? panel.getBoundingClientRect().height : 0;
  const placed = Math.max(margin, Math.min(top, window.innerHeight - margin - height));
  pane.style.top = `${Math.round(placed)}px`;
}

function watchOverlays(container) {
  container.querySelectorAll(`.${ABOVE}`).forEach(placeSelectBelow);
  // The overlay re-places the panel on scroll and resize: put it back each time.
  new MutationObserver((records) => {
    for (const r of records) {
      if (r.type === 'attributes') placeSelectBelow(r.target);
      else r.addedNodes.forEach((n) => n.querySelectorAll && n.querySelectorAll(`.${ABOVE}`).forEach(placeSelectBelow));
    }
  }).observe(container, { subtree: true, childList: true, attributes: true, attributeFilter: ['class'] });
}

function keepSelectsBelow() {
  if (window.__gmSelectsBelow) return;
  window.__gmSelectsBelow = true;
  const found = document.querySelector('.cdk-overlay-container');
  if (found) {
    watchOverlays(found);
    return;
  }
  // The overlay container is made on the first open.
  const wait = new MutationObserver(() => {
    const c = document.querySelector('body > .cdk-overlay-container');
    if (!c) return;
    wait.disconnect();
    watchOverlays(c);
  });
  wait.observe(document.body, { childList: true });
}

try {
  keepSelectsBelow();
} catch (_) { /* never block the language setup */ }

if (!customElements.get('lang-manager')) customElements.define('lang-manager', LangManager);
