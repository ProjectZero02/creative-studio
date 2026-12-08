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
 * <gm-color-picker>: an "Add colour" button that opens a small picker
 * (audit B2): a saturation/brightness square, a hue slider, a hex field, an
 * eyedropper where the browser has one, and colours taken from the logo.
 * Nothing is added until "Add" is pressed; then `pickEvent` fires with
 * { value: "#rrggbb" }.
 */

import { LitElement, css, html, nothing } from '/ui/vendor/lit-3.2.1.js';

const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));

function hsvToRgb(h, s, v) {
  const f = (n) => {
    const k = (n + h / 60) % 6;
    return v - v * s * Math.max(0, Math.min(k, 4 - k, 1));
  };
  return [f(5), f(3), f(1)].map((x) => Math.round(x * 255));
}

function rgbToHsv(r, g, b) {
  r /= 255; g /= 255; b /= 255;
  const max = Math.max(r, g, b), min = Math.min(r, g, b), d = max - min;
  let h = 0;
  if (d) {
    if (max === r) h = ((g - b) / d) % 6;
    else if (max === g) h = (b - r) / d + 2;
    else h = (r - g) / d + 4;
    h *= 60;
    if (h < 0) h += 360;
  }
  return [h, max ? d / max : 0, max];
}

const toHex = (rgb) => '#' + rgb.map((x) => x.toString(16).padStart(2, '0')).join('');

function parseHex(text) {
  const m = String(text || '').trim().match(/^#?([0-9a-f]{3}|[0-9a-f]{6})$/i);
  if (!m) return null;
  let d = m[1].toLowerCase();
  if (d.length === 3) d = d.split('').map((c) => c + c).join('');
  return [0, 2, 4].map((i) => parseInt(d.slice(i, i + 2), 16));
}

class GmColorPicker extends LitElement {
  static properties = {
    label: { type: String },
    addLabel: { type: String },
    cancelLabel: { type: String },
    hexLabel: { type: String },
    pickLabel: { type: String },
    logoLabel: { type: String },
    swatches: { type: Array },
    disabled: { type: Boolean },
    pickEvent: { type: String },
    _open: { state: true },
    _up: { state: true },
    _end: { state: true },
    _h: { state: true },
    _s: { state: true },
    _v: { state: true },
    _hexText: { state: true },
  };

  static styles = css`
    :host { position: relative; display: inline-block; }
    .trigger {
      display: inline-flex; align-items: center; gap: 6px; height: var(--gm-control-h, 40px);
      padding: 0 16px; border: 0; border-radius: 999px; cursor: pointer; font: inherit; font-size: 14px;
      font-weight: 500; color: var(--sys-on-surface, inherit);
      background: var(--gm-tonal, rgba(127, 127, 127, 0.12));
    }
    .trigger:hover:not(:disabled) { background: var(--gm-tonal-hover, rgba(127, 127, 127, 0.2)); }
    .trigger:disabled { opacity: 0.5; cursor: default; }
    .trigger:focus-visible, button:focus-visible, input:focus-visible, .sv:focus-visible {
      outline: 2px solid var(--sys-primary, #1a73e8); outline-offset: 2px;
    }
    .pop {
      position: absolute; z-index: 20; top: calc(100% + 8px); inset-inline-start: 0; width: 248px;
      padding: 12px; border-radius: 16px; display: flex; flex-direction: column; gap: 10px;
      background: var(--sys-surface-container-high, #fff); color: var(--sys-on-surface, #111);
      box-shadow: 0 8px 28px rgba(0, 0, 0, 0.22);
    }
    .pop.up { top: auto; bottom: calc(100% + 8px); }
    .pop.end { inset-inline-start: auto; inset-inline-end: 0; }
    .sv { position: relative; height: 150px; border-radius: 10px; cursor: crosshair; touch-action: none; }
    .sv::before, .sv::after { content: ''; position: absolute; inset: 0; border-radius: inherit; }
    .sv::before { background: linear-gradient(to right, #fff, rgba(255, 255, 255, 0)); }
    .sv::after { background: linear-gradient(to top, #000, rgba(0, 0, 0, 0)); }
    .knob {
      position: absolute; z-index: 1; width: 14px; height: 14px; margin: -7px 0 0 -7px; border-radius: 50%;
      box-shadow: 0 0 0 2px #fff, 0 0 0 3px rgba(0, 0, 0, 0.35); pointer-events: none;
    }
    .hue {
      -webkit-appearance: none; appearance: none; width: 100%; height: 12px; margin: 0; border-radius: 999px;
      background: linear-gradient(to right, #f00, #ff0, #0f0, #0ff, #00f, #f0f, #f00); cursor: pointer;
    }
    .hue::-webkit-slider-thumb {
      -webkit-appearance: none; width: 16px; height: 16px; border-radius: 50%; background: #fff;
      box-shadow: 0 0 0 1px rgba(0, 0, 0, 0.35);
    }
    .hue::-moz-range-thumb { width: 16px; height: 16px; border-radius: 50%; background: #fff; border: 1px solid rgba(0, 0, 0, 0.35); }
    .row { display: flex; align-items: center; gap: 8px; }
    .preview { width: 32px; height: 32px; flex: 0 0 32px; border-radius: 8px; box-shadow: inset 0 0 0 1px rgba(127, 127, 127, 0.3); }
    .hex {
      flex: 1 1 auto; min-width: 0; height: 32px; box-sizing: border-box; padding: 0 10px; border: 0; border-radius: 8px;
      font-family: ui-monospace, monospace; font-size: 13px; direction: ltr;
      color: inherit; background: var(--gm-field-bg, rgba(127, 127, 127, 0.12));
    }
    .hex[aria-invalid='true'] { box-shadow: inset 0 0 0 1px var(--sys-error, #d93025); }
    .icon {
      width: 32px; height: 32px; flex: 0 0 32px; border: 0; border-radius: 50%; cursor: pointer; color: inherit;
      background: transparent; display: inline-flex; align-items: center; justify-content: center;
    }
    .icon:hover { background: var(--gm-tonal-hover, rgba(127, 127, 127, 0.16)); }
    .small { font-size: 12px; color: var(--sys-on-surface-variant, #555); }
    .swatches { display: flex; flex-wrap: wrap; gap: 6px; }
    .swatch {
      width: 24px; height: 24px; border: 0; border-radius: 50%; cursor: pointer; padding: 0;
      box-shadow: inset 0 0 0 1px rgba(127, 127, 127, 0.35);
    }
    .actions { display: flex; justify-content: flex-end; gap: 8px; }
    .btn {
      height: 36px; padding: 0 16px; border: 0; border-radius: 999px; cursor: pointer; font: inherit;
      font-size: 14px; font-weight: 500; color: inherit; background: var(--gm-tonal, rgba(127, 127, 127, 0.12));
    }
    .btn.primary { background: var(--sys-primary, #1a73e8); color: var(--sys-on-primary, #fff); }
    .btn:disabled { opacity: 0.5; cursor: default; }
  `;

  constructor() {
    super();
    this.label = 'Add colour';
    this.addLabel = 'Add';
    this.cancelLabel = 'Cancel';
    this.hexLabel = 'Hex colour';
    this.pickLabel = 'Pick from screen';
    this.logoLabel = 'From your logo';
    this.swatches = [];
    this.disabled = false;
    this._open = false;
    this._setRgb([26, 115, 232]);
    this._onDocDown = (e) => { if (this._open && !e.composedPath().includes(this)) this._close(); };
    this._onKey = (e) => { if (this._open && e.key === 'Escape') { e.stopPropagation(); this._close(); } };
  }

  connectedCallback() {
    super.connectedCallback();
    document.addEventListener('pointerdown', this._onDocDown, true);
    document.addEventListener('keydown', this._onKey, true);
  }

  disconnectedCallback() {
    document.removeEventListener('pointerdown', this._onDocDown, true);
    document.removeEventListener('keydown', this._onKey, true);
    super.disconnectedCallback();
  }

  get _hex() { return toHex(hsvToRgb(this._h, this._s, this._v)); }

  _setRgb(rgb) {
    [this._h, this._s, this._v] = rgbToHsv(...rgb);
    this._hexText = toHex(rgb);
  }

  _sync() { this._hexText = this._hex; }

  _toggle() {
    if (this.disabled) return;
    this._open = !this._open;
    this._up = false;
    this._end = false;
    if (this._open) {
      this.updateComplete.then(() => {
        // Open upward when the popover would run past the bottom of the window.
        const pop = this.renderRoot.querySelector('.pop');
        const box = this.getBoundingClientRect();
        const h = pop ? pop.offsetHeight : 0;
        this._up = box.bottom + h + 8 > window.innerHeight && box.top > h + 8;
        // Line it up with the far edge of the button when it would leave the window sideways.
        const w = pop ? pop.offsetWidth : 0;
        const rtl = getComputedStyle(this).direction === 'rtl';
        this._end = rtl ? box.right - w < 8 : box.left + w > window.innerWidth - 8;
        this.renderRoot.querySelector('.sv')?.focus();
      });
    }
  }

  _close() {
    this._open = false;
    this.renderRoot.querySelector('.trigger')?.focus();
  }

  _svAt(e) {
    const box = e.currentTarget.getBoundingClientRect();
    this._s = clamp((e.clientX - box.left) / box.width, 0, 1);
    this._v = clamp(1 - (e.clientY - box.top) / box.height, 0, 1);
    this._sync();
  }

  _svDown(e) {
    e.currentTarget.setPointerCapture(e.pointerId);
    this._svAt(e);
  }

  _svMove(e) { if (e.buttons) this._svAt(e); }

  _svKey(e) {
    const step = e.shiftKey ? 0.1 : 0.02;
    const moves = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, step], ArrowDown: [0, -step] };
    const m = moves[e.key];
    if (!m) { if (e.key === 'Enter') this._add(); return; }
    e.preventDefault();
    this._s = clamp(this._s + m[0], 0, 1);
    this._v = clamp(this._v + m[1], 0, 1);
    this._sync();
  }

  _hue(e) { this._h = Number(e.target.value); this._sync(); }

  _typed(e) {
    this._hexText = e.target.value;
    const rgb = parseHex(this._hexText);
    if (rgb) [this._h, this._s, this._v] = rgbToHsv(...rgb);
  }

  _hexKey(e) { if (e.key === 'Enter') this._add(); }

  async _eyedrop() {
    try {
      const { sRGBHex } = await new window.EyeDropper().open();
      const rgb = parseHex(sRGBHex);
      if (rgb) this._setRgb(rgb);
    } catch (_) { /* cancelled */ }
  }

  _useSwatch(hex) {
    const rgb = parseHex(hex);
    if (rgb) this._setRgb(rgb);
  }

  _add() {
    const rgb = parseHex(this._hexText);
    if (!rgb) return;
    if (this.pickEvent) this.dispatchEvent(new MesopEvent(this.pickEvent, { value: toHex(rgb) }));
    this._close();
  }

  render() {
    const valid = !!parseHex(this._hexText);
    const hueColor = toHex(hsvToRgb(this._h, 1, 1));
    const plus = html`<svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M19 13h-6v6h-2v-6H5v-2h6V5h2v6h6z"/></svg>`;
    const drop = html`<svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M20.71 5.63l-2.34-2.34a1 1 0 0 0-1.41 0l-3.12 3.12-1.93-1.91-1.41 1.41 1.42 1.42L3 16.25V21h4.75l8.92-8.92 1.42 1.42 1.41-1.41-1.92-1.92 3.12-3.12a1 1 0 0 0 .01-1.42zM6.92 19L5 17.08l8.06-8.06 1.92 1.92L6.92 19z"/></svg>`;
    return html`
      <button class="trigger" type="button" ?disabled=${this.disabled} aria-haspopup="dialog"
        aria-expanded=${this._open ? 'true' : 'false'} @click=${this._toggle}>${plus}${this.label}</button>
      ${this._open ? html`
        <div class=${["pop", this._up ? "up" : "", this._end ? "end" : ""].join(" ").trim()} role="dialog" aria-label=${this.label}>
          <div class="sv" tabindex="0" role="slider" aria-label=${this.label}
            aria-valuetext=${this._hex} style="background:${hueColor}"
            @pointerdown=${this._svDown} @pointermove=${this._svMove} @keydown=${this._svKey}>
            <span class="knob" style="left:${this._s * 100}%;top:${(1 - this._v) * 100}%;background:${this._hex}"></span>
          </div>
          <input class="hue" type="range" min="0" max="359" .value=${String(Math.round(this._h))}
            aria-label="Hue" @input=${this._hue}>
          <div class="row">
            <span class="preview" style="background:${valid ? this._hexText : 'transparent'}"></span>
            <input class="hex" .value=${this._hexText} aria-label=${this.hexLabel} spellcheck="false"
              aria-invalid=${valid ? 'false' : 'true'} maxlength="7" @input=${this._typed} @keydown=${this._hexKey}>
            ${'EyeDropper' in window ? html`<button class="icon" type="button" title=${this.pickLabel}
              aria-label=${this.pickLabel} @click=${this._eyedrop}>${drop}</button>` : nothing}
          </div>
          ${this.swatches && this.swatches.length ? html`
            <span class="small">${this.logoLabel}</span>
            <div class="swatches">${this.swatches.map((c) => html`<button class="swatch" type="button"
              style="background:${c}" title=${c} aria-label=${c} @click=${() => this._useSwatch(c)}></button>`)}</div>
          ` : nothing}
          <div class="actions">
            <button class="btn" type="button" @click=${this._close}>${this.cancelLabel}</button>
            <button class="btn primary" type="button" ?disabled=${!valid} @click=${this._add}>${this.addLabel}</button>
          </div>
        </div>` : nothing}
    `;
  }
}

if (!customElements.get('gm-color-picker')) customElements.define('gm-color-picker', GmColorPicker);
