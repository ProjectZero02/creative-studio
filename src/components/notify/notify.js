/**
 * <gm-notify>: shows a system notification when a generation finishes.
 *
 * The server bumps `seq` with a title and body (common/notify.py). When a
 * notice shows is decided in notify_util.js (also used by the Home chat).
 * The last seq shown is kept per tab so a re-render or a page change never
 * shows the same notice twice.
 */
import { LitElement } from '/ui/vendor/lit-3.2.1.js';
import { notifyDone } from './notify_util.js';

const SEEN = 'gm-notify-seen';

class GmNotify extends LitElement {
  static properties = {
    seq: { type: Number },
    title: { type: String },
    body: { type: String },
  };

  constructor() {
    super();
    this.seq = 0;
    this.title = '';
    this.body = '';
  }

  updated(changed) {
    if (!changed.has('seq') || !this.seq) return;
    let seen = 0;
    try { seen = Number(sessionStorage.getItem(SEEN) || 0); } catch (_) { /* private mode */ }
    if (this.seq <= seen) return;
    try { sessionStorage.setItem(SEEN, String(this.seq)); } catch (_) { /* ignore */ }
    notifyDone(this.title, this.body);
  }

  createRenderRoot() {
    return this;  // nothing to draw
  }
}

if (!customElements.get('gm-notify')) customElements.define('gm-notify', GmNotify);
