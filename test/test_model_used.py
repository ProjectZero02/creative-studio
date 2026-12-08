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
"""A model's NEW badge hides once the person has generated with it (audit M3)."""

import pytest

from common import usage, user_store
from config import model_rank
from services import studio_options as so

EMAIL = "ana@example.com"


@pytest.fixture
def store(tmp_path, monkeypatch):
    s = user_store.FileUserStore(tmp_path / "users.json")
    s.create(email=EMAIL, name="Ana", role=user_store.ROLE_USER, password="a-long-password-1")
    user_store.set_user_store(s)
    usage._used_seen.clear()
    yield s
    user_store.set_user_store(None)
    usage._used_seen.clear()


def _new_model() -> model_rank.ModelInfo:
    return model_rank.ModelInfo(
        "image", "gemini-3.9-pro-image", "gemini-3.9-pro-image-preview", "Pro 2",
        "2026-12-01", "premium", "nano-banana", 0.13,
    )


def _default() -> model_rank.ModelInfo:
    return model_rank.ModelInfo(
        "image", "std", "std", "Std", "2026-10-01", "standard", "nano-banana", 0.0335,
    )


def test_a_successful_generation_marks_the_model_used(store) -> None:
    usage._note_used({"owner": EMAIL, "model": "gemini-3.9-pro-image-preview", "status": "success"})
    assert store.used_models(EMAIL) == ["gemini-3.9-pro-image"]


def test_a_failed_call_or_an_unknown_owner_marks_nothing(store) -> None:
    usage._note_used({"owner": EMAIL, "model": "gemini-3.9-pro-image", "status": "failure"})
    usage._note_used({"owner": "unknown", "model": "gemini-3.9-pro-image", "status": "success"})
    usage._note_used({"owner": "nobody@example.com", "model": "x", "status": "success"})
    assert store.used_models(EMAIL) == []


def test_each_model_is_kept_once(store) -> None:
    assert store.mark_model_used(EMAIL, "m1") is True
    assert store.mark_model_used(EMAIL, "m1") is False
    assert store.used_models(EMAIL) == ["m1"]


def test_the_badge_drops_new_once_used() -> None:
    model, default = _new_model(), _default()
    fresh = so.model_badge(model, default, today="2026-12-07")
    assert fresh["new"] is True and fresh["hint"].startswith("NEW")
    used = so.model_badge(model, default, today="2026-12-07", used={"gemini-3.9-pro-image"})
    assert used["new"] is False and used["hint"] == "4× cost"


def test_a_pricier_model_carries_its_cost_notice() -> None:
    badge = so.model_badge(_new_model(), _default(), today="2026-12-07")
    assert badge["notice"] == "This model costs about 4× the recommended one."
    assert so.model_badge(_default(), _default())["notice"] == ""
