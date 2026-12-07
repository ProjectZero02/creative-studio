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

// <gm-icon-action>: a small round icon button with a real aria-label and no
// background until hover (me.content_button can't take an aria-label).
import { LitElement, css, html, svg } from '/ui/vendor/lit-3.2.1.js';

const PATHS = {
  close: 'M18.3 5.71 12 12l6.3 6.29-1.41 1.42L12 13.41l-6.29 6.3-1.42-1.42L10.59 12 4.29 5.71 5.71 4.29 12 10.59l6.29-6.3z',
};

class GmIconAction extends LitElement {
  static properties = {
    icon: { type: String },
    label: { type: String },
    value: { type: String },
    clickEvent: { type: String },
  };

  static styles = css`
    :host { display: inline-flex; }
    button {
      width: 32px; height: 32px; padding: 0; border: 0; border-radius: 50%;
      display: inline-flex; align-items: center; justify-content: center;
      background: transparent; color: var(--sys-on-surface-variant, currentColor);
      cursor: pointer; transition: background-color 120ms ease;
    }
    button:hover { background: var(--gm-tonal-hover, rgba(127, 127, 127, 0.14)); color: var(--sys-on-surface, currentColor); }
    button:focus-visible { outline: 2px solid var(--sys-primary, #1a73e8); outline-offset: 1px; }
    svg { width: 18px; height: 18px; fill: currentColor; }
  `;

  constructor() {
    super();
    this.icon = 'close';
    this.label = '';
    this.value = '';
    this.clickEvent = '';
  }

  _click() {
    if (this.clickEvent) {
      this.dispatchEvent(new MesopEvent(this.clickEvent, { value: this.value }));
    }
  }

  render() {
    const d = PATHS[this.icon] || PATHS.close;
    return html`<button type="button" aria-label=${this.label} title=${this.label} @click=${this._click}>
      <svg viewBox="0 0 24 24" aria-hidden="true">${svg`<path d=${d}></path>`}</svg>
    </button>`;
  }
}

if (!customElements.get('gm-icon-action')) customElements.define('gm-icon-action', GmIconAction);
