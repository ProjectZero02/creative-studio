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
"""An admin can't change, disable or reset another admin; the owner can (audit A1)."""

import secrets
from types import SimpleNamespace

import pytest

from common import session_auth as sa
from common import user_store as us
from common.identity import INTERNAL_VERIFIED_EMAIL_ENVIRON, INTERNAL_VERIFIED_ROLE_ENVIRON
from common.passwords import generate_password

OWNER, ADA, BEA, UMA = "owner@example.test", "ada@example.test", "bea@example.test", "uma@example.test"


@pytest.fixture
def store(monkeypatch, tmp_path):
    for marker in ("K_SERVICE", "KUBERNETES_SERVICE_HOST"):
        monkeypatch.delenv(marker, raising=False)
    monkeypatch.setenv("AUTH_MODE", "session")
    monkeypatch.setenv("APP_ENV", "local")
    monkeypatch.setenv("SESSION_SECRET", secrets.token_urlsafe(48))
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", OWNER)
    s = us.FileUserStore(tmp_path / "users.json")
    us.set_user_store(s)
    sa.forget_user()
    for email, role in ((OWNER, "admin"), (ADA, "admin"), (BEA, "admin"), (UMA, "user")):
        s.create(email=email, name=email.split("@")[0], role=role, password=generate_password())
    yield s
    us.set_user_store(None)
    sa.forget_user()


def _as(monkeypatch, email):
    from pages import admin_users

    env = {INTERNAL_VERIFIED_ROLE_ENVIRON: "admin", INTERNAL_VERIFIED_EMAIL_ENVIRON: email}
    monkeypatch.setattr(admin_users, "request", SimpleNamespace(environ=env))
    state = admin_users.AdminUsersState()
    monkeypatch.setattr(admin_users.me, "state", lambda cls: state)
    return admin_users, state


def _run(handler, event):
    out = handler(event)
    if out is not None:
        list(out)


def test_an_admin_cannot_change_another_admins_role(store, monkeypatch):
    page, state = _as(monkeypatch, ADA)
    _run(page.on_role_change, SimpleNamespace(key=BEA, value="user"))
    assert store.get(BEA)["role"] == "admin"
    assert state.error == page.OTHER_ADMIN


def test_an_admin_cannot_disable_another_admin(store, monkeypatch):
    page, state = _as(monkeypatch, ADA)
    _run(page.toggle_active, SimpleNamespace(key=BEA))
    assert store.get(BEA)["active"] is True
    assert state.error == page.OTHER_ADMIN


def test_an_admin_cannot_reset_another_admin_even_with_a_forged_state(store, monkeypatch):
    page, state = _as(monkeypatch, ADA)
    _run(page.open_reset, SimpleNamespace(key=BEA))
    assert state.reset_open is False and state.error == page.OTHER_ADMIN
    before = store.get(BEA)["password_hash"]
    state.reset_email, state.reset_password = BEA, generate_password()
    _run(page.submit_reset, SimpleNamespace(key=""))
    assert store.get(BEA)["password_hash"] == before


def test_an_admin_still_manages_users(store, monkeypatch):
    page, _state = _as(monkeypatch, ADA)
    _run(page.toggle_active, SimpleNamespace(key=UMA))
    assert store.get(UMA)["active"] is False
    _run(page.on_role_change, SimpleNamespace(key=UMA, value="admin"))
    assert store.get(UMA)["role"] == "admin"


def test_the_owner_can_change_other_admins(store, monkeypatch):
    page, state = _as(monkeypatch, OWNER)
    _run(page.on_role_change, SimpleNamespace(key=BEA, value="user"))
    assert store.get(BEA)["role"] == "user"
    _run(page.toggle_active, SimpleNamespace(key=ADA))
    assert store.get(ADA)["active"] is False
    assert state.error == ""


def test_without_super_admin_the_first_admin_is_the_owner(store, monkeypatch):
    """The deploy never set SUPER_ADMIN_EMAIL, which left nobody able to
    change another admin. The bootstrap admin is the owner then."""
    monkeypatch.delenv("SUPER_ADMIN_EMAIL")
    monkeypatch.setenv("BOOTSTRAP_ADMIN_EMAIL", OWNER.upper())
    assert us.super_admin_email() == OWNER
    page, state = _as(monkeypatch, OWNER)
    _run(page.toggle_active, SimpleNamespace(key=ADA))
    assert store.get(ADA)["active"] is False and state.error == ""
    page, state = _as(monkeypatch, BEA)
    _run(page.on_role_change, SimpleNamespace(key=ADA, value="user"))
    assert store.get(ADA)["role"] == "admin" and state.error == page.OTHER_ADMIN


def test_with_no_owner_settings_the_oldest_admin_is_the_owner(store, monkeypatch):
    monkeypatch.delenv("SUPER_ADMIN_EMAIL")
    monkeypatch.delenv("BOOTSTRAP_ADMIN_EMAIL", raising=False)
    for email, when in ((OWNER, "2026-01"), (ADA, "2026-03"), (BEA, "2026-02")):
        store._put(email, {**store.get(email), "created_at": f"{when}-01T00:00:00+00:00"})
    us._owner_cache.update(email="", at=0.0, store=None)
    assert us.super_admin_email() == OWNER


def test_the_row_controls_are_locked_for_other_admins(store, monkeypatch):
    page, _state = _as(monkeypatch, ADA)
    assert page._locked(BEA, ADA) is True
    assert page._locked(UMA, ADA) is False
    assert page._locked(ADA, ADA) is False
    assert page._locked(BEA, OWNER) is False


@pytest.mark.parametrize(
    "email",
    ["name@", "@company.com", "name", "name@company", "name@@company.com", "na me@company.com", " "],
)
def test_add_user_refuses_an_incomplete_email(store, monkeypatch, email):
    page, state = _as(monkeypatch, OWNER)
    before = len(store.list_users())
    _run(page.on_add_email, SimpleNamespace(value=email))
    state.add_password = generate_password()
    _run(page.submit_add, SimpleNamespace(key=""))
    assert state.add_error == page.t("admin.bad_email")
    assert len(store.list_users()) == before


def test_add_user_accepts_a_full_email(store, monkeypatch):
    page, state = _as(monkeypatch, OWNER)
    _run(page.on_add_email, SimpleNamespace(value="New.Person@Company.com"))
    assert state.add_error == ""
    state.add_password = generate_password()
    _run(page.submit_add, SimpleNamespace(key=""))
    assert store.get("new.person@company.com") is not None


def test_a_disabled_user_is_deleted_on_the_second_click(store, monkeypatch):
    store.update(UMA, active=False)
    page, state = _as(monkeypatch, ADA)
    _run(page.delete_user, SimpleNamespace(key=UMA))
    assert store.get(UMA) is not None and state.delete_confirm == UMA
    _run(page.delete_user, SimpleNamespace(key=UMA))
    assert store.get(UMA) is None and state.delete_confirm == ""


def test_an_active_user_cannot_be_deleted(store, monkeypatch):
    page, state = _as(monkeypatch, ADA)
    for _ in range(2):
        _run(page.delete_user, SimpleNamespace(key=UMA))
    assert store.get(UMA) is not None
    assert "Disable" in state.error
    with pytest.raises(us.UserStoreError):
        store.delete(UMA)


def test_only_the_owner_deletes_a_disabled_admin(store, monkeypatch):
    store.update(BEA, active=False)
    page, state = _as(monkeypatch, ADA)
    for _ in range(2):
        _run(page.delete_user, SimpleNamespace(key=BEA))
    assert store.get(BEA) is not None and state.error == page.OTHER_ADMIN
    page, state = _as(monkeypatch, OWNER)
    for _ in range(2):
        _run(page.delete_user, SimpleNamespace(key=BEA))
    assert store.get(BEA) is None


def test_the_owner_account_cannot_be_deleted(store, monkeypatch):
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", ADA)
    store.update(OWNER, active=False)
    page, state = _as(monkeypatch, BEA)
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", OWNER)
    for _ in range(2):
        _run(page.delete_user, SimpleNamespace(key=OWNER))
    assert store.get(OWNER) is not None
