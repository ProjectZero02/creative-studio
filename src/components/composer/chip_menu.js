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
 * <gm-chip-menu>: a compact setting chip for the prompt composer.
 *
 * kind="menu"   a chip that opens a listbox (model, aspect ratio, quality...).
 * kind="toggle" an on/off chip (aria-pressed), e.g. "Audio" or "Search".
 * A menu with a single option renders as a static chip (nothing to choose).
 *
 * Keyboard: Enter/Space/ArrowDown opens, arrows move, Home/End jump,
 * typing letters jumps to the matching option, Enter selects, Escape or Tab closes and returns focus to the chip.
 * The chip's accessible name is "<label>: <value>", so screen readers hear
 * what the setting is even though only the value is shown.
 */
import { LitElement, css, html, nothing } from '/ui/vendor/lit-3.2.1.js';

const CARET = 'M16.59 8.59 12 13.17 7.41 8.59 6 10l6 6 6-6z';
const CHECK = 'M9 16.17 4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41z';

const ICONS = {
  model: 'M12 2 9.5 8.5 3 11l6.5 2.5L12 20l2.5-6.5L21 11l-6.5-2.5z',
  aspect: 'M19 12h-2v3h-3v2h5v-5zM7 9h3V7H5v5h2V9zm14-6H3c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h18c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zm0 16.01H3V4.99h18v14.02z',
  quality: 'M19 3H5c-1.11 0-2 .9-2 2v14c0 1.1.89 2 2 2h14c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zm-8 12H9.5v-2h-2v2H6V9h1.5v2.5h2V9H11v6zm7-1c0 .55-.45 1-1 1h-.75v1.5h-1.5V15H14c-.55 0-1-.45-1-1v-4c0-.55.45-1 1-1h3c.55 0 1 .45 1 1v4zm-3.5-.5h2v-3h-2v3z',
  count: 'M3 5H1v16c0 1.1.9 2 2 2h16v-2H3V5zm18-4H7c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2V3c0-1.1-.9-2-2-2zm0 16H7V3h14v14z',
  timer: 'M15 1H9v2h6V1zm-4 13h2V8h-2v6zm8.03-6.61 1.42-1.42c-.43-.51-.9-.99-1.41-1.41l-1.42 1.42A8.962 8.962 0 0 0 12 4c-4.97 0-9 4.03-9 9s4.02 9 9 9 9-4.03 9-9c0-2.12-.74-4.07-1.97-5.61zM12 20c-3.87 0-7-3.13-7-7s3.13-7 7-7 7 3.13 7 7-3.13 7-7 7z',
  audio: 'M3 9v6h4l5 5V4L7 9H3zm13.5 3A4.5 4.5 0 0 0 14 7.97v8.05c1.48-.73 2.5-2.25 2.5-4.02zM14 3.23v2.06c2.89.86 5 3.54 5 6.71s-2.11 5.85-5 6.71v2.06c4.01-.91 7-4.49 7-8.77s-2.99-7.86-7-8.77z',
  search: 'M15.5 14h-.79l-.28-.27A6.47 6.47 0 0 0 16 9.5 6.5 6.5 0 1 0 9.5 16c1.61 0 3.09-.59 4.23-1.57l.27.28v.79l5 4.99L20.49 19l-4.99-5zm-6 0C7.01 14 5 11.99 5 9.5S7.01 5 9.5 5 14 7.01 14 9.5 11.99 14 9.5 14z',
  tune: 'M3 17v2h6v-2H3zM3 5v2h10V5H3zm10 16v-2h8v-2h-8v-2h-2v6h2zM7 9v2H3v2h4v2h2V9H7zm14 4v-2H11v2h10zm-6-4h2V7h4V5h-4V3h-2v6z',
  people: 'M16 11c1.66 0 2.99-1.34 2.99-3S17.66 5 16 5c-1.66 0-3 1.34-3 3s1.34 3 3 3zm-8 0c1.66 0 2.99-1.34 2.99-3S9.66 5 8 5C6.34 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-2.5c0-2.33-4.67-3.5-7-3.5zm8 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45V19h6v-2.5c0-2.33-4.67-3.5-7-3.5z',
};

Object.assign(ICONS, {
  voice: 'M9 13c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4zm7.76-9.64-1.68 1.69c.84 1.18.84 2.71 0 3.89l1.68 1.69c2.02-2.02 2.02-5.07 0-7.27zM20.07 2l-1.63 1.63c2.77 3.02 2.77 7.56 0 10.74L20.07 16c3.9-3.89 3.91-9.95 0-14z',
  language: 'M12.87 15.07l-2.54-2.51.03-.03A17.52 17.52 0 0 0 14.07 6H17V4h-7V2H8v2H1v2h11.17C11.5 7.92 10.44 9.75 9 11.35 8.07 10.32 7.3 9.19 6.69 8h-2c.73 1.63 1.73 3.17 2.98 4.56l-5.09 5.02L4 19l5-5 3.11 3.11.76-2.04zM18.5 10h-2L12 22h2l1.12-3h4.75L21 22h2l-4.5-12zm-2.62 7 1.62-4.33L19.12 17h-3.24z',
  style: 'M12 3a9 9 0 0 0 0 18c.83 0 1.5-.67 1.5-1.5 0-.39-.15-.74-.39-1.01-.23-.26-.38-.61-.38-.99 0-.83.67-1.5 1.5-1.5H16c2.76 0 5-2.24 5-5 0-4.42-4.03-8-9-8zm-5.5 9a1.5 1.5 0 1 1 0-3 1.5 1.5 0 0 1 0 3zm3-4a1.5 1.5 0 1 1 0-3 1.5 1.5 0 0 1 0 3zm5 0a1.5 1.5 0 1 1 0-3 1.5 1.5 0 0 1 0 3zm3 4a1.5 1.5 0 1 1 0-3 1.5 1.5 0 0 1 0 3z',
  // A logo in the corner of the frame (Video Studio's Logo chip).
  logo: 'M21 3H3c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h18c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zm0 16H3V5h18v14zm-2-2h-6v-4h6v4z',
  speed: 'M20.38 8.57l-1.23 1.85a8 8 0 0 1-.22 7.58H5.07A8 8 0 0 1 15.58 6.85l1.85-1.23A10 10 0 0 0 3.35 19a2 2 0 0 0 1.72 1h13.85a2 2 0 0 0 1.74-1 10 10 0 0 0-.27-10.44zm-9.79 6.84a2 2 0 0 0 2.83 0l5.66-8.49-8.49 5.66a2 2 0 0 0 0 2.83z',
  music: 'M12 3v10.55A4 4 0 1 0 14 17V7h4V3h-6z',
  lyrics: 'M14 17H4v2h10v-2zm6-8H4v2h16V9zM4 15h16v-2H4v2zM4 5v2h16V5H4z',
  code: 'M9.4 16.6 4.8 12l4.6-4.6L8 6l-6 6 6 6 1.4-1.4zm5.2 0 4.6-4.6-4.6-4.6L16 6l6 6-6 6-1.4-1.4z',
});

const svg = (d, size = 18) =>
  html`<svg viewBox="0 0 24 24" width=${size} height=${size} aria-hidden="true" focusable="false"><path d=${d}></path></svg>`;

let uid = 0;

class GmChipMenu extends LitElement {
  static properties = {
    label: { type: String },
    tip: { type: String }, // what the setting does, shown on hover and focus
    value: { type: String },
    options: { type: String }, // JSON: [{value, label, hint?}]
    icon: { type: String },
    kind: { type: String }, // "menu" | "toggle"
    checked: { type: Boolean },
    disabled: { type: Boolean },
    changeEvent: { type: String },
    _open: { state: true },
    _active: { state: true },
  };

  constructor() {
    super();
    this.label = '';
    this.value = '';
    this.options = '[]';
    this.icon = '';
    this.kind = 'menu';
    this.checked = false;
    this.disabled = false;
    this.changeEvent = '';
    this._open = false;
    this._active = 0;
    this._id = `gm-chip-${++uid}`;
    this._onDocDown = (e) => {
      if (this._open && !e.composedPath().includes(this)) this._close(false);
    };
  }

  connectedCallback() {
    super.connectedCallback();
    document.addEventListener('pointerdown', this._onDocDown, true);
  }

  disconnectedCallback() {
    document.removeEventListener('pointerdown', this._onDocDown, true);
    super.disconnectedCallback();
  }

  get _opts() {
    try {
      const parsed = JSON.parse(this.options || '[]');
      return Array.isArray(parsed) ? parsed : [];
    } catch (_) {
      return [];
    }
  }

  get _current() {
    return this._opts.find((o) => String(o.value) === String(this.value));
  }

  _emit(value) {
    if (!this.changeEvent) return;
    this.dispatchEvent(new MesopEvent(this.changeEvent, { value: String(value) }));
  }

  _toggleOpen() {
    if (this.disabled) return;
    if (this._open) {
      this._close(true);
      return;
    }
    const idx = this._opts.findIndex((o) => String(o.value) === String(this.value));
    this._active = idx >= 0 ? idx : 0;
    this._open = true;
    this.updateComplete.then(() => {
      // Keep the menu on screen: flip to the chip's other edge near the edge
      // of a narrow window, so it never causes sideways scrolling. Either side:
      // in Arabic the menu starts at the chip's right edge and grows left.
      const menu = this.renderRoot.querySelector('.menu');
      const box = menu && menu.getBoundingClientRect();
      if (box && (box.right > window.innerWidth - 8 || box.left < 8)) {
        menu.style.insetInlineStart = 'auto';
        menu.style.insetInlineEnd = '0';
      }
      if (menu) this._placeVertically(menu);
      this._focusActive();
    });
  }

  // Always open downwards (never flip above the chip), and fit the height to
  // the room below so the list scrolls inside itself. A chip near the bottom
  // still gets a usable list (at least 160px, never taller than the window):
  // it slides up over the chip just enough to stay on screen, so every
  // option can be reached. The page itself is never scrolled.
  _placeVertically(menu) {
    const gap = 6;
    const margin = 8;
    const chip = this.renderRoot.querySelector('.chip').getBoundingClientRect();
    const below = window.innerHeight - chip.bottom - gap - margin;
    if (menu.scrollHeight <= below) return;
    const fit = Math.min(window.innerHeight - 2 * margin, Math.max(160, below));
    menu.style.maxHeight = `min(360px, 60vh, ${Math.floor(fit)}px)`;
    const box = menu.getBoundingClientRect();
    const over = box.bottom - (window.innerHeight - margin);
    if (over > 0) {
      const up = Math.min(over, box.top - margin);
      menu.style.top = `calc(100% + ${gap}px - ${Math.ceil(up)}px)`;
    }
  }

  _close(refocus) {
    this._open = false;
    if (refocus) this.updateComplete.then(() => this.renderRoot.querySelector('.chip')?.focus({ preventScroll: true }));
  }

  // Focus the active option and scroll only the menu to it: focus() and
  // scrollIntoView() would also scroll the page to reach it.
  _focusActive() {
    const items = this.renderRoot.querySelectorAll('[role="option"]');
    const item = items[this._active];
    const menu = this.renderRoot.querySelector('.menu');
    if (!item) return;
    item.focus({ preventScroll: true });
    if (!menu) return;
    const top = item.getBoundingClientRect().top - menu.getBoundingClientRect().top + menu.scrollTop;
    const pad = 6;
    if (top < menu.scrollTop) {
      menu.scrollTop = top - pad;
    } else if (top + item.offsetHeight > menu.scrollTop + menu.clientHeight) {
      menu.scrollTop = top + item.offsetHeight - menu.clientHeight + pad;
    }
  }

  _select(opt) {
    this._close(true);
    if (String(opt.value) !== String(this.value)) {
      this.value = String(opt.value);
      this._emit(opt.value);
    }
  }

  _onChipKey(e) {
    if (this.kind === 'toggle') return;
    if (['ArrowDown', 'ArrowUp'].includes(e.key) && !this._open) {
      e.preventDefault();
      this._toggleOpen();
      return;
    }
    // A letter on the closed chip opens the menu at the first match.
    if (!this._open && this._isTypeKey(e)) {
      const cur = this._opts.findIndex((o) => String(o.value) === String(this.value));
      this._active = cur >= 0 ? cur : 0;
      const hit = this._typeahead(e.key);
      e.preventDefault();
      this._toggleOpen();
      if (hit >= 0) this._active = hit;
    }
  }

  _isTypeKey(e) {
    if (e.ctrlKey || e.metaKey || e.altKey || e.isComposing || e.key.length !== 1) return false;
    // Space selects, unless it is part of a word being typed ("New Y…").
    return e.key !== ' ' || (Date.now() - (this._typedAt || 0) < 700 && !!this._typed);
  }

  /**
   * Type to jump, like a native select: "f" goes to the next option starting
   * with F (pressing it again moves on through the F's), and "fre" typed
   * quickly goes to "French". Case and accents are ignored.
   */
  _typeahead(key) {
    const opts = this._opts;
    const n = opts.length;
    const fold = (s) => String(s ?? '').normalize('NFD').replace(/\p{M}/gu, '').toLocaleLowerCase();
    const c = fold(key);
    const now = Date.now();
    this._typed = now - (this._typedAt || 0) < 700 ? (this._typed || '') + c : c;
    this._typedAt = now;
    const repeat = [...this._typed].every((x) => x === c);
    const prefix = repeat ? c : this._typed;
    const start = repeat ? this._active + 1 : this._active;
    for (let k = 0; k < n; k++) {
      const i = (start + k) % n;
      if (fold(opts[i].label ?? opts[i].value).startsWith(prefix)) return i;
    }
    return -1;
  }

  _onListKey(e) {
    const n = this._opts.length;
    const move = (i) => {
      e.preventDefault();
      this._active = (i + n) % n;
      this._focusActive();
    };
    switch (e.key) {
      case 'ArrowDown': return move(this._active + 1);
      case 'ArrowUp': return move(this._active - 1);
      case 'Home': return move(0);
      case 'End': return move(n - 1);
      case 'Escape':
        e.preventDefault();
        return this._close(true);
      case 'Tab':
        return this._close(false);
      case 'Enter':
        e.preventDefault();
        return this._select(this._opts[this._active]);
      default: {
        if (!this._isTypeKey(e)) {
          if (e.key === ' ') { e.preventDefault(); return this._select(this._opts[this._active]); }
          return undefined;
        }
        e.preventDefault();
        const hit = this._typeahead(e.key);
        return hit >= 0 ? move(hit) : undefined;
      }
    }
  }

  _onToggle() {
    if (this.disabled) return;
    this.checked = !this.checked;
    this._emit(this.checked ? 'true' : 'false');
  }

  _tipEl() {
    const text = this.tip ? `${this.label}: ${this.tip}` : this.label;
    if (!text || this._open) return nothing;
    return html`<span class="tip" role="tooltip">${text}</span>`;
  }

  render() {
    const icon = ICONS[this.icon];
    if (this.kind === 'toggle') {
      return html`<button
        class="chip ${this.checked ? 'on' : ''}"
        type="button"
        aria-pressed=${this.checked ? 'true' : 'false'}
        ?disabled=${this.disabled}
        @click=${this._onToggle}
      >
        ${icon ? svg(icon) : nothing}<span class="text">${this.value || this.label}</span>
      </button>${this._tipEl()}`;
    }

    const opts = this._opts;
    const cur = this._current;
    const shown = cur ? cur.label : this.value;
    const isStatic = opts.length <= 1;
    if (isStatic) {
      return html`<span class="chip static" role="note" aria-label="${this.label}: ${shown}" tabindex="0">
        ${icon ? svg(icon) : nothing}<span class="text">${shown}</span>
      </span>${this._tipEl()}`;
    }
    return html`
      <button
        class="chip ${this._open ? 'open' : ''}"
        type="button"
        aria-haspopup="listbox"
        aria-expanded=${this._open ? 'true' : 'false'}
        aria-controls=${this._id}
        aria-label="${this.label}: ${shown}"
        ?disabled=${this.disabled}
        @click=${this._toggleOpen}
        @keydown=${this._onChipKey}
      >
        ${icon ? svg(icon) : nothing}<span class="text">${shown}</span>${svg(CARET, 18)}
      </button>
      ${this._tipEl()}
      ${this._open
        ? html`<div class="menu" role="listbox" id=${this._id} aria-label=${this.label} @keydown=${this._onListKey}>
            <div class="menu-title" aria-hidden="true">${this.label}</div>
            ${opts.map(
              (o, i) => html`<div
                role="option"
                tabindex=${i === this._active ? '0' : '-1'}
                aria-selected=${String(o.value) === String(this.value) ? 'true' : 'false'}
                class="opt"
                @click=${() => this._select(o)}
                @pointerenter=${() => { this._active = i; }}
              >
                <span class="opt-text"><span>${o.label}</span>${o.hint ? html`<span class="hint">${o.hint}</span>` : nothing}</span>
                ${String(o.value) === String(this.value) ? svg(CHECK, 18) : nothing}
              </div>`,
            )}
          </div>`
        : nothing}
    `;
  }

  static styles = css`
    :host {
      position: relative;
      display: inline-flex;
      font-family: var(--gm-font, 'Google Sans', system-ui, sans-serif);
    }
    /* Hover / focus description above the chip (same look as Mesop tooltips). */
    .tip {
      position: absolute;
      bottom: calc(100% + 8px);
      left: 50%;
      transform: translateX(-50%);
      width: max-content;
      max-width: 260px;
      padding: 6px 10px;
      border-radius: 8px;
      background: var(--gm-tip-bg, #2b2f38);
      color: var(--gm-tip-fg, #fff);
      font-size: 12.5px;
      line-height: 1.4;
      text-align: center;
      pointer-events: none;
      opacity: 0;
      visibility: hidden;
      transition: opacity 120ms ease 350ms, visibility 0s linear 470ms;
      z-index: 30;
    }
    :host(:hover) .tip, :host(:focus-within) .tip {
      opacity: 1;
      visibility: visible;
      transition: opacity 120ms ease 350ms, visibility 0s linear 350ms;
    }
    .chip {
      all: unset;
      box-sizing: border-box;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      height: 36px;
      padding-block: 0;
      padding-inline: 12px 10px;
      border-radius: 999px;
      border: 1px solid var(--gm-border, #e1e4ea);
      background: var(--sys-surface-container-low, #f4f5f8);
      color: var(--sys-on-surface, #15171c);
      font-size: 14px;
      font-weight: 500;
      line-height: 1;
      white-space: nowrap;
      cursor: pointer;
      transition: background-color 160ms cubic-bezier(0.2, 0, 0, 1), border-color 160ms cubic-bezier(0.2, 0, 0, 1);
    }
    .chip svg { fill: currentColor; flex: none; }
    .chip svg:first-child { color: var(--sys-on-surface-variant, #4b515d); }
    .chip:hover:not([disabled]):not(.static) { background: var(--sys-surface-container-high, #e6e9ee); }
    .chip:focus-visible { outline: 2px solid var(--gm-focus, #1a5fd8); outline-offset: 2px; }
    .chip.open { border-color: var(--sys-primary, #1a5fd8); }
    .chip.static { cursor: default; padding-inline-end: 12px; }
    .chip.on {
      background: var(--sys-primary-container, #dce7fd);
      color: var(--sys-on-primary-container, #0a2a66);
      border-color: transparent;
    }
    .chip.on svg:first-child { color: inherit; }
    .chip[disabled] { opacity: 0.5; cursor: not-allowed; }
    .menu {
      position: absolute;
      top: calc(100% + 6px);
      inset-inline-start: 0;
      z-index: 1000;
      min-width: max(100%, 200px);
      max-height: min(360px, 60vh);
      overflow-y: auto;
      padding: 6px;
      border-radius: 14px;
      border: 1px solid var(--gm-border, #e1e4ea);
      background: var(--sys-surface-container-lowest, #fff);
      color: var(--sys-on-surface, #15171c);
      box-shadow: var(--gm-card-shadow-hover, 0 8px 24px rgba(0, 0, 0, 0.14));
      animation: pop 160ms cubic-bezier(0.2, 0, 0, 1);
    }
    /* A slim rounded scrollbar with no arrow buttons (Windows draws arrows on
       the "thin" one, and they stick out of the rounded corners). The track
       is kept clear of the corners. */
    .menu::-webkit-scrollbar { width: 10px; }
    .menu::-webkit-scrollbar-button { display: none; width: 0; height: 0; }
    .menu::-webkit-scrollbar-track { background: transparent; margin-block: 12px; }
    .menu::-webkit-scrollbar-thumb {
      border: 3px solid transparent;
      border-radius: 999px;
      background: var(--gm-scroll-thumb, rgba(127, 127, 127, 0.35)) padding-box;
    }
    @supports not selector(::-webkit-scrollbar) {
      .menu { scrollbar-width: thin; scrollbar-color: var(--gm-scroll-thumb, rgba(127, 127, 127, 0.35)) transparent; }
    }
    .menu-title {
      padding: 6px 10px 8px;
      font-size: 12px;
      font-weight: 500;
      letter-spacing: 0.02em;
      color: var(--sys-on-surface-variant, #4b515d);
    }
    .opt {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      min-height: 40px;
      padding: 6px 10px;
      border-radius: 10px;
      font-size: 14px;
      cursor: pointer;
      outline: none;
    }
    .opt:hover, .opt:focus-visible { background: var(--gm-hover, rgba(0, 0, 0, 0.05)); }
    .opt:focus-visible { box-shadow: inset 0 0 0 2px var(--gm-focus, #1a5fd8); }
    .opt[aria-selected='true'] { color: var(--sys-primary, #1a5fd8); font-weight: 500; }
    .opt svg { fill: currentColor; flex: none; }
    .opt-text { display: flex; flex-direction: column; gap: 2px; }
    .hint { font-size: 12px; font-weight: 400; color: var(--sys-on-surface-variant, #4b515d); }
    @keyframes pop {
      from { opacity: 0; transform: translateY(-4px); }
      to { opacity: 1; transform: none; }
    }
    @media (max-width: 600px) {
      .chip { height: 44px; padding-block: 0; padding-inline: 14px 12px; }
      .opt { min-height: 44px; }
    }
    @media (prefers-reduced-motion: reduce) {
      .menu { animation: none; }
      .chip { transition: none; }
    }
  `;
}

if (!customElements.get('gm-chip-menu')) customElements.define('gm-chip-menu', GmChipMenu);
