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
"""Email confirmation links for new users (audit A2).

An admin adds a person, then copies the link and sends it to them (no mail
is sent by the app yet). Opening it at ``/verify`` marks the account as
confirmed; until then the person can't sign in. The token is signed with
``SESSION_SECRET`` and lasts 24 hours.
"""

from __future__ import annotations

from urllib.parse import quote

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from common.session_auth import session_secret
from common.user_store import normalize_email

PATH = "/verify"
MAX_AGE = 24 * 3600
_SALT = "gm-verify-v1"


def _serializer(secret: str | None) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(secret or session_secret(), salt=_SALT)


def issue(email: str, secret: str | None = None) -> str:
    """Return a signed token for `email`."""
    return _serializer(secret).dumps({"e": normalize_email(email)})


def read(token: str | None, secret: str | None = None) -> str | None:
    """Return the email in a valid, unexpired token, else None."""
    if not token or len(token) > 2048:
        return None
    try:
        payload = _serializer(secret).loads(token, max_age=MAX_AGE)
    except (BadSignature, SignatureExpired):
        return None
    email = payload.get("e") if isinstance(payload, dict) else None
    return email if isinstance(email, str) and email else None


def link(base_url: str, email: str, secret: str | None = None) -> str:
    """The full link an admin sends: ``<base>/verify?token=...``."""
    return f"{base_url.rstrip('/')}{PATH}?token={quote(issue(email, secret))}"
