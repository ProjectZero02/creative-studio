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
"""Industry demos (Fashion, Product 360, Interiors, Brand kit): admins only (audit A3).

Each admin turns them on for their own side menu in Settings; the choice is
the ``demo_users`` app setting, so it survives signing out. Everyone starts
with them off. People who aren't admins never see them, and the demo routes
refuse them (the sign-in gate for page loads, components/demo_gate.py for
navigation inside the app).

Without session sign-in (local runs, IAP) there are no roles, so everyone
counts as an admin, as in Settings.
"""

from __future__ import annotations

import functools
import json
import os

from common.identity import INTERNAL_VERIFIED_ROLE_ENVIRON
from common.user_store import ROLE_ADMIN

SETTING = "demo_users"
GROUP = "workflows"  # the nav group in config/navigation.json


def _norm(email: str | None) -> str:
    return (email or "").strip().lower()


@functools.lru_cache(maxsize=1)
def routes() -> frozenset[str]:
    """Every demo route in navigation.json, feature flags or not."""
    path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config", "navigation.json")
    with open(path, encoding="utf-8") as f:
        pages = json.load(f).get("pages", [])
    return frozenset(p["route"] for p in pages if p.get("group") == GROUP and p.get("route"))


def is_demo_path(path: str) -> bool:
    return path.rstrip("/") in routes()


def viewer_is_admin(environ: dict | None = None) -> bool:
    """The current request is from an admin (or there are no roles).

    Reads the role the middleware set on this request, never Mesop state.
    """
    from common.verified_identity import AUTH_MODE_SESSION, auth_mode

    if auth_mode() != AUTH_MODE_SESSION:
        return True
    if environ is None:
        try:
            from flask import request

            environ = request.environ
        except RuntimeError:  # outside a request
            return False
    return environ.get(INTERNAL_VERIFIED_ROLE_ENVIRON, "") == ROLE_ADMIN


def is_on_for(email: str | None) -> bool:
    """This admin turned the demos on for their own menu."""
    from common import app_settings

    email = _norm(email)
    return bool(email) and email in {_norm(e) for e in app_settings.get(SETTING) or []}


def visible(email: str | None, environ: dict | None = None) -> bool:
    """Show the demos in this person's side menu."""
    return viewer_is_admin(environ) and is_on_for(email)


def set_for(email: str | None, on: bool) -> None:
    """Turn the demos on or off for one admin; other admins keep theirs."""
    from common import app_settings

    email = _norm(email)
    if not email:
        return
    try:
        current = app_settings.read_fresh().get(SETTING) or []
    except Exception:  # pylint: disable=broad-except
        current = app_settings.get(SETTING) or []
    people = {_norm(e) for e in current if _norm(e)}
    people = people | {email} if on else people - {email}
    app_settings.set_value(SETTING, sorted(people))
