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
"""Industry demos: admins only, off by default, saved per admin (audit A3)."""

from types import SimpleNamespace

import pytest

from common import app_settings, demos
from common.identity import INTERNAL_VERIFIED_ROLE_ENVIRON
from routers import auth_router

ADA, BEA = "ada@example.test", "bea@example.test"
ADMIN = {INTERNAL_VERIFIED_ROLE_ENVIRON: "admin"}
USER = {INTERNAL_VERIFIED_ROLE_ENVIRON: "user"}


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr(app_settings, "LOCAL_PATH", str(tmp_path / "app_settings.json"))
    monkeypatch.setattr(app_settings, "_local", lambda: True)
    monkeypatch.setenv("AUTH_MODE", "session")
    app_settings.clear_cache()
    yield
    app_settings.clear_cache()


def test_the_demo_routes_come_from_the_nav():
    assert {"/fashion", "/object-rotation", "/interior_design", "/starter-pack"} <= demos.routes()
    assert demos.is_demo_path("/fashion/")
    assert not demos.is_demo_path("/home")


def test_an_admin_starts_with_them_off(settings):
    assert not demos.visible(ADA, ADMIN)


def test_turning_them_on_is_saved_for_that_admin_only(settings):
    demos.set_for(ADA, True)
    app_settings.clear_cache()  # as after signing out and back in
    assert demos.visible(ADA, ADMIN)
    assert not demos.visible(BEA, ADMIN)
    demos.set_for(BEA, True)
    demos.set_for(ADA, False)
    assert not demos.visible(ADA, ADMIN)
    assert demos.visible(BEA, ADMIN)


def test_a_user_never_sees_them_even_if_listed(settings):
    demos.set_for(ADA, True)
    assert not demos.visible(ADA, USER)


def test_no_roles_means_everyone_counts_as_admin(settings, monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "local")
    assert demos.viewer_is_admin(USER)


@pytest.mark.parametrize("path", ["/fashion", "/object-rotation", "/interior_design", "/starter-pack"])
def test_the_gate_sends_a_user_home_from_a_demo_url(settings, path):
    user = SimpleNamespace(role="user")
    page = auth_router.session_gate(user, "GET", path, "", "text/html")
    assert page.status_code == 302 and page.headers["location"] == "/home"
    api = auth_router.session_gate(user, "POST", path, "", "application/json")
    assert api.status_code == 403
    assert auth_router.session_gate(SimpleNamespace(role="admin"), "GET", path, "", "text/html") is None


def test_the_page_guard_lets_an_admin_in(settings, monkeypatch):
    from components import demo_gate

    monkeypatch.setattr(demos, "viewer_is_admin", lambda environ=None: True)
    assert demo_gate.refused("fashion") is False
