/**
 * Copyright 2025 Google LLC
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
 * The browser notice for "your generation is done", shared by <gm-notify>
 * (server-side jobs, common/notify.py) and the Home chat (jobs it polls
 * itself). A notice shows only when the person switched notifications on in
 * Settings > General (localStorage "gm-notify" = "on"), the browser allowed
 * them, and the tab is in the background: a visible tab already shows the
 * result. Clicking the notice brings the tab back.
 */

/** Would a notice show right now? */
export function canNotify() {
  let on = false;
  try { on = localStorage.getItem('gm-notify') === 'on'; } catch (_) { /* private mode */ }
  return on && 'Notification' in window && Notification.permission === 'granted' && document.hidden;
}

/** Show a notice if the person wants one. Returns whether it showed. */
export function notifyDone(title, body = '', tag = 'gm-done') {
  if (!canNotify()) return false;
  try {
    const n = new Notification(title || 'Creative Studio', { body: body || '', tag });
    n.onclick = () => { window.focus(); n.close(); };
    return true;
  } catch (_) {
    // Some browsers only allow notifications from a service worker.
    return false;
  }
}
