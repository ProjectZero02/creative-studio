# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Sign-in routes for ``AUTH_MODE=session``: GET/POST /login, POST /logout,
and POST /account/renew (stay signed in after changing your own password).

The login page is plain server-rendered HTML (no Mesop), styled by
``/ui/login.css``. It complies with the app CSP (only self, Google Fonts and an
inline toggle script, which the CSP already allows).
"""

from __future__ import annotations

import hmac
import html
import logging
from urllib.parse import parse_qs, quote

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from starlette.concurrency import run_in_threadpool

from common import demos
from common import session_auth as sa
from common import verify_link
from common.i18n import (
    LANG_COOKIE,
    LANGS,
    is_rtl,
    lang_from_accept_language,
    other_lang,
    tl,
)
from common.passwords import burn_time, verify_password
from common.ui_theme import versioned
from common.user_store import ROLE_ADMIN, get_user_store, normalize_email
from common.verified_identity import AUTH_MODE_SESSION, auth_mode

logger = logging.getLogger(__name__)

router = APIRouter(include_in_schema=False)

FONT_CSS = (
    "https://fonts.googleapis.com/css2?"
    "family=Google+Sans:opsz,wght@17..18,400..700"
    "&family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&display=swap"
)

BRAND_MARK = """<svg class="brand-mark" viewBox="0 0 36 36" aria-hidden="true">
<rect width="36" height="36" rx="10" fill="#1a5fd8"/>
<path d="M18 7.5l2.6 7.9 7.9 2.6-7.9 2.6L18 28.5l-2.6-7.9L7.5 18l7.9-2.6z" fill="#fff"/>
</svg>"""

_TILES = """
<div class="mosaic" aria-hidden="true">
  <div class="tile tile-image">
    <svg class="art" viewBox="0 0 300 188" preserveAspectRatio="xMidYMid slice">
      <rect width="300" height="188" fill="#13213d"/>
      <circle cx="212" cy="58" r="22" fill="#8cb4ff" opacity=".85"/>
      <path d="M0 150 L70 92 L120 128 L178 74 L300 152 L300 188 L0 188Z" fill="#1d3361"/>
      <path d="M0 170 L90 128 L160 160 L230 124 L300 168 L300 188 L0 188Z" fill="#274580"/>
    </svg>
    <span class="tile-label">{tile_image}</span>
    <span class="tile-sub">{tile_image_sub}</span>
  </div>
  <div class="tile tile-video">
    <svg class="art" viewBox="0 0 300 88" preserveAspectRatio="xMidYMid slice">
      <rect width="300" height="88" fill="#121c33"/>
      <g fill="#1c2b4d"><rect x="150" y="14" width="40" height="60" rx="6"/>
      <rect x="198" y="14" width="40" height="60" rx="6"/><rect x="246" y="14" width="40" height="60" rx="6"/></g>
      <path d="M212 34 L228 44 L212 54Z" fill="#8cb4ff"/>
    </svg>
    <span class="tile-label">{tile_video}</span>
    <span class="tile-sub">Veo</span>
  </div>
  <div class="tile tile-music">
    <svg class="art" viewBox="0 0 300 88" preserveAspectRatio="xMidYMid slice">
      <rect width="300" height="88" fill="#121c33"/>
      <g fill="#2a4a87"><rect x="160" y="40" width="8" height="30" rx="4"/>
      <rect x="176" y="24" width="8" height="46" rx="4"/><rect x="192" y="32" width="8" height="38" rx="4"/>
      <rect x="208" y="16" width="8" height="54" rx="4"/><rect x="224" y="36" width="8" height="34" rx="4"/>
      <rect x="240" y="26" width="8" height="44" rx="4"/><rect x="256" y="44" width="8" height="26" rx="4"/></g>
    </svg>
    <span class="tile-label">{tile_music}</span>
    <span class="tile-sub">Lyria</span>
  </div>
  <div class="tile tile-speech">
    <svg class="art" viewBox="0 0 620 88" preserveAspectRatio="xMidYMid slice">
      <rect width="620" height="88" fill="#121c33"/>
      <polyline fill="none" stroke="#3b64b0" stroke-width="3" stroke-linecap="round"
        points="300,44 316,30 332,58 348,22 364,66 380,36 396,52 412,26 428,62 444,40 460,48 476,32 492,56 508,42 524,46 540,38 556,50 572,44 604,44"/>
    </svg>
    <span class="tile-label">{tile_speech}</span>
    <span class="tile-sub">{tile_speech_sub}</span>
  </div>
</div>
"""

_PAGE = """<!doctype html>
<html lang="{lang}" dir="{dir}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>{s_title}</title>
<link rel="icon" href="/favicon.ico">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{font_css}">
<link rel="stylesheet" href="{login_css}">
</head>
<body>
<div class="auth">
  <aside class="auth-visual">
    <div class="brand">{brand_mark}<span>Creative Studio</span></div>
    <div class="visual-copy">
      <h2>{s_visual_title}</h2>
      <p>{s_visual_body}</p>
    </div>
    {tiles}
    <p class="visual-foot">{s_visual_foot}</p>
  </aside>
  <main class="auth-main">
    <button type="button" class="lang-switch" id="lang-switch" data-lang="{other_lang}"
      title="{s_switch}">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2a10 10 0 1 0 10 10A10 10 0 0 0 12 2zm6.9 6h-2.9a15.7 15.7 0 0 0-1.4-3.6A8 8 0 0 1 18.9 8zM12 4a14 14 0 0 1 1.9 4h-3.8A14 14 0 0 1 12 4zM4.3 14a8.2 8.2 0 0 1 0-4h3.4a16.5 16.5 0 0 0 0 4zm.8 2h2.9a15.7 15.7 0 0 0 1.4 3.6A8 8 0 0 1 5.1 16zM8 8H5.1a8 8 0 0 1 4.3-3.6A15.7 15.7 0 0 0 8 8zm4 12a14 14 0 0 1-1.9-4h3.8A14 14 0 0 1 12 20zm2.3-6H9.7a14.7 14.7 0 0 1 0-4h4.6a14.7 14.7 0 0 1 0 4zm.3 5.6a15.7 15.7 0 0 0 1.4-3.6h2.9a8 8 0 0 1-4.3 3.6zm1.7-5.6a16.5 16.5 0 0 0 0-4h3.4a8.2 8.2 0 0 1 0 4z"/></svg>
      <span lang="{other_lang}">{s_other_name}</span>
    </button>
    <div class="auth-card">
      <div class="brand">{brand_mark}<span>Creative Studio</span></div>
      <h1>{s_welcome}</h1>
      <p class="lead">{s_lead}</p>
      <form method="post" action="/login" autocomplete="on">
        <input type="hidden" name="csrf" value="{csrf}">
        <input type="hidden" name="next" value="{next}">
        <div class="field">
          <label for="email">{s_email}</label>
          <input id="email" name="email" type="email" required autocomplete="username"
            inputmode="email" spellcheck="false" value="{email}"{invalid}{autofocus_email}>
        </div>
        <div class="field">
          <label for="password">{s_password}</label>
          <div class="input-wrap">
            <input id="password" name="password" type="password" required
              autocomplete="current-password"{invalid}{autofocus_password}>
            <button type="button" class="reveal" id="reveal" aria-controls="password"
              aria-pressed="false" data-show="{s_show}" data-hide="{s_hide}">{s_show}<span class="sr-only">{s_sr_password}</span></button>
          </div>
        </div>
        <button type="submit" class="submit">{s_submit}</button>
        <p class="notice" role="status"{notice_hidden}>{notice}</p>
        <p class="error" id="form-error" role="alert"{error_hidden}>{error}</p>
      </form>
      <p class="help">{s_help}</p>
    </div>
  </main>
</div>
<script>
(function () {{
  var b = document.getElementById('reveal'), p = document.getElementById('password');
  if (!b || !p) return;
  b.addEventListener('click', function () {{
    var show = p.type === 'password';
    p.type = show ? 'text' : 'password';
    b.setAttribute('aria-pressed', show ? 'true' : 'false');
    b.firstChild.nodeValue = show ? b.dataset.hide : b.dataset.show;
  }});
}})();
(function () {{
  var s = document.getElementById('lang-switch');
  if (!s) return;
  s.addEventListener('click', function () {{
    var lang = s.dataset.lang;
    try {{ localStorage.setItem('lang', lang); }} catch (e) {{}}
    document.cookie = '{cookie}=' + lang + '; path=/; max-age=31536000; samesite=lax';
    window.location.reload();
  }});
}})();
</script>
</body>
</html>
"""


def request_lang(request: Request) -> str:
    """The saved language (cookie), else the browser's Accept-Language."""
    saved = request.cookies.get(LANG_COOKIE, "")
    if saved in LANGS:
        return saved
    return lang_from_accept_language(request.headers.get("accept-language"))


_LOGIN_KEYS = (
    "title",
    "visual_title",
    "visual_body",
    "visual_foot",
    "welcome",
    "lead",
    "email",
    "password",
    "show",
    "hide",
    "sr_password",
    "submit",
    "help",
)
_TILE_KEYS = (
    "tile_image",
    "tile_image_sub",
    "tile_video",
    "tile_music",
    "tile_speech",
    "tile_speech_sub",
)


def render_login_page(
    *,
    csrf: str,
    next_path: str,
    email: str = "",
    error: str = "",
    notice: str = "",
    lang: str = "en",
) -> str:
    """Return the sign-in page HTML. Every dynamic value is escaped."""
    has_error = bool(error)
    lang = lang if lang in LANGS else "en"
    other = other_lang(lang)

    def esc(key: str) -> str:
        return html.escape(tl(lang, key), quote=True)

    strings = {f"s_{k}": esc(f"login.{k}") for k in _LOGIN_KEYS}
    tiles = _TILES.format(**{k: esc(f"login.{k}") for k in _TILE_KEYS})
    return _PAGE.format(
        font_css=html.escape(FONT_CSS, quote=True),
        login_css=versioned("/ui/login.css"),
        brand_mark=BRAND_MARK,
        tiles=tiles,
        lang=lang,
        dir="rtl" if is_rtl(lang) else "ltr",
        other_lang=other,
        s_other_name=esc(f"lang.name.{other}"),
        s_switch=esc("lang.switch"),
        cookie=LANG_COOKIE,
        **strings,
        csrf=html.escape(csrf, quote=True),
        next=html.escape(next_path, quote=True),
        email=html.escape(email, quote=True),
        invalid=' aria-invalid="true" aria-describedby="form-error"'
        if has_error
        else "",
        autofocus_email="" if email else " autofocus",
        autofocus_password=" autofocus" if email else "",
        error=html.escape(error),
        error_hidden="" if has_error else " hidden",
        notice=html.escape(notice),
        notice_hidden="" if notice else " hidden",
    )


def _no_store(response: Response) -> Response:
    response.headers["Cache-Control"] = "no-store"
    return response


def _login_response(
    request: Request,
    *,
    next_path: str,
    email: str = "",
    error: str = "",
    notice: str = "",
    status_code: int = 200,
) -> HTMLResponse:
    """Render the form with a fresh CSRF token (cookie + hidden field).

    `error` and `notice` are i18n keys (login.*) or plain text.
    """
    token = sa.new_csrf_token()
    lang = request_lang(request)
    message = tl(lang, error) if error.startswith("login.") else error
    note = tl(lang, notice) if notice.startswith("login.") else notice
    response = HTMLResponse(
        render_login_page(
            csrf=token,
            next_path=next_path,
            email=email,
            error=message,
            notice=note,
            lang=lang,
        ),
        status_code=status_code,
    )
    response.set_cookie(
        sa.CSRF_COOKIE,
        token,
        max_age=3600,
        httponly=True,
        secure=sa.secure_cookies(),
        samesite="strict",
        path="/login",
    )
    return _no_store(response)


def _session_mode() -> bool:
    return auth_mode() == AUTH_MODE_SESSION


@router.get("/login")
async def login_page(request: Request):
    if not _session_mode():
        return RedirectResponse("/home", status_code=302)
    next_path = sa.safe_next(request.query_params.get("next"))
    identity = await run_in_threadpool(
        sa.identity_from_token, request.cookies.get(sa.SESSION_COOKIE),
    )
    if identity is not None:
        return RedirectResponse(next_path, status_code=302)
    return _login_response(request, next_path=next_path)


def _authenticate(email: str, password: str) -> tuple[dict | None, str]:
    """Return ``(record, "")`` if the password is right and the user is active
    and confirmed, else ``(None, error key)``. Only a right password learns
    that the account still needs confirming."""
    record = get_user_store().get(email) if email else None
    if record is None:
        burn_time(password)
        return None, "login.err_generic"
    if not verify_password(password, record.get("password_hash")):
        return None, "login.err_generic"
    if not record.get("active"):
        return None, "login.err_generic"
    if record.get("verified") is False:
        return None, "login.err_unverified"
    return record, ""


@router.get(verify_link.PATH)
async def verify_email(request: Request):
    """Confirm a new user's email from the link their admin sent them."""
    if not _session_mode():
        return RedirectResponse("/home", status_code=302)
    email = verify_link.read(request.query_params.get("token"))
    record = await run_in_threadpool(get_user_store().get, email) if email else None
    if record is None:
        return _login_response(
            request, next_path="/home", error="login.err_link", status_code=400,
        )
    if record.get("verified") is False:
        await run_in_threadpool(get_user_store().update, email, verified=True)
        sa.forget_user(email)
    return _login_response(request, next_path="/home", email=email, notice="login.verified")


@router.post("/login")
async def login_submit(request: Request):
    if not _session_mode():
        return RedirectResponse("/home", status_code=303)

    body = (await request.body())[:8192].decode("utf-8", errors="replace")
    form = {k: v[0] for k, v in parse_qs(body, keep_blank_values=True).items()}
    email = normalize_email(form.get("email"))[:254]
    password = form.get("password", "")[:256]
    next_path = sa.safe_next(form.get("next"))

    if not sa.same_origin(request.headers) or not sa.csrf_matches(
        request.cookies.get(sa.CSRF_COOKIE), form.get("csrf"),
    ):
        return _login_response(
            request,
            next_path=next_path,
            email=email,
            error="login.err_expired",
            status_code=400,
        )

    ip = sa.client_ip(request.headers, request.client.host if request.client else None)
    keys = (f"acct:{email}|{ip}", f"ip:{ip}")
    if sa.login_limiter.blocked(keys[0]) or sa.ip_limiter.blocked(keys[1]):
        return _login_response(
            request,
            next_path=next_path,
            email=email,
            error="login.err_too_many",
            status_code=429,
        )

    record, problem = await run_in_threadpool(_authenticate, email, password)
    if record is None:
        sa.login_limiter.hit(keys[0])
        sa.ip_limiter.hit(keys[1])
        logger.info("Failed sign-in from %s", ip)
        return _login_response(
            request,
            next_path=next_path,
            email=email,
            error=problem,
            status_code=401,
        )

    sa.login_limiter.reset(keys[0])
    await run_in_threadpool(get_user_store().record_login, record["email"])
    sa.forget_user(record["email"])

    response = RedirectResponse(next_path, status_code=303)
    response.set_cookie(
        sa.SESSION_COOKIE,
        sa.issue_session(record),
        max_age=sa.session_ttl_seconds(),
        httponly=True,
        secure=sa.secure_cookies(),
        samesite="lax",
        path="/",
    )
    response.delete_cookie(sa.CSRF_COOKIE, path="/login")
    return _no_store(response)


@router.post("/logout")
async def logout(request: Request):
    if not sa.same_origin(request.headers):
        return Response("Bad request", status_code=400)
    response = RedirectResponse("/login", status_code=303)
    response.delete_cookie(
        sa.SESSION_COOKIE,
        path="/",
        secure=sa.secure_cookies(),
        httponly=True,
        samesite="lax",
    )
    return _no_store(response)


# --------------------------------------------------------------------------- #
# /account/renew: stay signed in after changing your own password             #
# --------------------------------------------------------------------------- #
ACCOUNT_PATH = "/account"


@router.post(ACCOUNT_PATH + "/renew")
async def account_renew(request: Request):
    """Swap a renewal token for a fresh session cookie.

    The Account settings page (pages/account.py) changes the password, which
    invalidates every session token including the one in use, then has the
    browser POST a short-lived renewal token here (see
    session_auth.issue_renewal). The token is bound to the email and the new
    password version, so it cannot outlive another password change.
    """
    if not _session_mode():
        return RedirectResponse("/home", status_code=303)
    if not sa.same_origin(request.headers):
        return Response("Bad request", status_code=400)
    body = (await request.body())[:8192].decode("utf-8", errors="replace")
    form = {k: v[0] for k, v in parse_qs(body, keep_blank_values=True).items()}
    payload = sa.read_renewal(form.get("token"))
    record = (
        await run_in_threadpool(get_user_store().get, payload["e"]) if payload else None
    )
    if (
        record is None
        or not record.get("active")
        or not hmac.compare_digest(
            str(payload.get("v", "")), sa.password_version(record.get("password_hash")),
        )
    ):
        return RedirectResponse(login_redirect_url(ACCOUNT_PATH, ""), status_code=303)
    sa.forget_user(record["email"])
    response = RedirectResponse(ACCOUNT_PATH + "?changed=1", status_code=303)
    response.set_cookie(
        sa.SESSION_COOKIE,
        sa.issue_session(record),
        max_age=sa.session_ttl_seconds(),
        httponly=True,
        secure=sa.secure_cookies(),
        samesite="lax",
        path="/",
    )
    return _no_store(response)


def login_redirect_url(path: str, query: str) -> str:
    """``/login?next=<path?query>`` for an unauthenticated page load."""
    target = path + (f"?{query}" if query else "")
    target = sa.safe_next(target)
    if target == "/home":
        return "/login"
    return "/login?next=" + quote(target, safe="/")


def is_admin_path(path: str) -> bool:
    return path == "/admin" or path.startswith("/admin/")


def session_gate(identity, method: str, path: str, query: str, accept: str | None):
    """Session-mode access decision for one request; None means "let it through".

    * Public paths (login, health checks, /ui/*) always pass.
    * No valid session: page loads get a 302 to /login?next=..., everything
      else (Mesop /__ui__, /api, /media, assets) gets a 401.
    * /admin/* needs the admin role (the page re-checks in every handler too).
    * The industry demo pages need the admin role too (a page load goes home).
    """
    if sa.is_public_path(path):
        return None
    if identity is None:
        if sa.wants_html(method, path, accept):
            return RedirectResponse(login_redirect_url(path, query), status_code=302)
        return JSONResponse({"detail": "Not signed in"}, status_code=401)
    if is_admin_path(path) and identity.role != ROLE_ADMIN:
        return JSONResponse({"detail": "Forbidden"}, status_code=403)
    if demos.is_demo_path(path) and identity.role != ROLE_ADMIN:
        # The industry demos are for admins only (audit A3).
        if sa.wants_html(method, path, accept):
            return RedirectResponse("/home", status_code=302)
        return JSONResponse({"detail": "Forbidden"}, status_code=403)
    return None
