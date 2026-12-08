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
"""Real email addresses, and new users confirm their email before signing in (audit A2)."""

import re
import secrets
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from common import session_auth as sa
from common import user_store as us
from common import verify_link
from common.identity import INTERNAL_VERIFIED_EMAIL_ENVIRON, INTERNAL_VERIFIED_ROLE_ENVIRON
from common.passwords import generate_password
from routers import auth_router

ADMIN = "admin@example.test"
ORIGIN = {"origin": "http://testserver"}


@pytest.mark.parametrize(
    "email",
    ["cvsvss@a", "a@b", "a@b.", "a@.com", "a..b@x.com", "a@x.c", "@x.com", "a b@x.com", "a@x_y.com"],
)
def test_bad_addresses_are_refused(email):
    assert not us.valid_email(email)


@pytest.mark.parametrize("email", ["ana@example.com", "A.B+tag@Mail.Example.co.uk", "o'neil@x.qa"])
def test_real_addresses_pass(email):
    assert us.valid_email(email)


@pytest.fixture
def env(monkeypatch, tmp_path):
    for marker in ("K_SERVICE", "KUBERNETES_SERVICE_HOST"):
        monkeypatch.delenv(marker, raising=False)
    monkeypatch.setenv("AUTH_MODE", "session")
    monkeypatch.setenv("APP_ENV", "local")
    monkeypatch.setenv("SESSION_SECRET", secrets.token_urlsafe(48))
    store = us.FileUserStore(tmp_path / "users.json")
    us.set_user_store(store)
    sa.forget_user()
    sa.login_limiter._hits.clear()
    sa.ip_limiter._hits.clear()
    store.create(email=ADMIN, name="Ada", role="admin", password=generate_password())
    yield store
    us.set_user_store(None)
    sa.forget_user()


def _add_as_admin(monkeypatch, email, password):
    from pages import admin_users

    env = {INTERNAL_VERIFIED_ROLE_ENVIRON: "admin", INTERNAL_VERIFIED_EMAIL_ENVIRON: ADMIN}
    monkeypatch.setattr(admin_users, "request", SimpleNamespace(environ=env))
    state = admin_users.AdminUsersState()
    monkeypatch.setattr(admin_users.me, "state", lambda cls: state)
    state.add_email, state.add_name, state.add_role, state.add_password = email, "New", "user", password
    list(admin_users.submit_add(SimpleNamespace(key="")))
    return state


def test_the_form_refuses_a_bad_address(env, monkeypatch):
    state = _add_as_admin(monkeypatch, "cvsvss@a", generate_password())
    assert state.add_error == "Enter a full email, like name@company.com."
    assert env.get("cvsvss@a") is None


def test_a_new_user_is_pending_and_the_admin_gets_a_link(env, monkeypatch):
    state = _add_as_admin(monkeypatch, "new@example.test", generate_password())
    assert env.get("new@example.test")["verified"] is False
    assert state.link_for == "new@example.test"
    assert verify_link.read(state.link.split("token=", 1)[1].replace("%3D", "=")) == "new@example.test"
    assert '"verified": false' in state.users_json


def test_older_accounts_count_as_confirmed():
    assert us.public_user({"email": "a@x.com", "active": True})["verified"] is True


def test_a_token_expires_and_resists_tampering(monkeypatch):
    token = verify_link.issue("a@example.com", secret="s" * 40)
    assert verify_link.read(token, secret="s" * 40) == "a@example.com"
    assert verify_link.read(token + "x", secret="s" * 40) is None
    assert verify_link.read(token, secret="t" * 40) is None
    monkeypatch.setattr(verify_link, "MAX_AGE", -1)
    assert verify_link.read(token, secret="s" * 40) is None


def _client():
    app = FastAPI()
    app.include_router(auth_router.router)
    return TestClient(app)


def _login(client, email, password):
    page = client.get("/login")
    csrf = re.search(r'name="csrf" value="([^"]+)"', page.text).group(1)
    return client.post(
        "/login",
        data={"email": email, "password": password, "csrf": csrf, "next": "/home"},
        headers=ORIGIN,
        follow_redirects=False,
    )


def test_a_new_user_cannot_sign_in_until_they_open_the_link(env):
    password = generate_password()
    env.create(email="new@example.test", name="N", role="user", password=password, verified=False)
    client = _client()

    refused = _login(client, "new@example.test", password)
    assert refused.status_code == 401
    assert "Confirm your email first" in refused.text

    wrong = _login(client, "new@example.test", password + "x")
    assert "Confirm your email" not in wrong.text  # only the right password learns it

    opened = client.get("/verify", params={"token": verify_link.issue("new@example.test")})
    assert opened.status_code == 200
    assert "Your email is confirmed" in opened.text
    assert env.get("new@example.test")["verified"] is True

    assert _login(client, "new@example.test", password).status_code == 303


def test_a_bad_link_says_so(env):
    page = _client().get("/verify", params={"token": "nope"})
    assert page.status_code == 400
    assert "This link has expired" in page.text


def test_verify_is_a_public_path():
    assert sa.is_public_path("/verify")
