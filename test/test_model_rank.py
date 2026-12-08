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
"""The default model is the newest cost-effective one (audit M1)."""

import pytest

from config import model_rank as r
from config import pricing


def _m(value: str, released: str, tier: str, cost: float | None = 1.0) -> r.ModelInfo:
    return r.ModelInfo("image", value, value, value, released, tier, "fam", cost)


def test_default_is_the_newest_standard_model() -> None:
    models = [
        _m("old", "2025-01-01", "standard"),
        _m("new", "2026-06-01", "standard"),
        _m("cheap", "2026-07-01", "budget"),
    ]
    assert r.pick_default(models).value == "new"


def test_a_newer_premium_model_is_not_the_default() -> None:
    models = [_m("std", "2026-01-01", "standard"), _m("pro", "2026-09-01", "premium", 4)]
    assert r.pick_default(models).value == "std"


def test_a_model_with_no_price_is_never_the_default() -> None:
    models = [_m("priced", "2026-01-01", "standard"), _m("free?", "2026-09-01", "standard", None)]
    assert r.pick_default(models).value == "priced"


def test_with_no_standard_model_the_newest_priced_one_wins() -> None:
    models = [_m("pro", "2026-01-01", "premium"), _m("lite", "2026-03-01", "budget")]
    assert r.pick_default(models).value == "lite"


def test_a_pinned_model_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_IMAGE_GEN_MODEL", "gemini-3-pro-image")
    assert r.default_for("image").value == "gemini-3-pro-image"


def test_an_unknown_pin_is_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_IMAGE_GEN_MODEL", "no-such-model")
    monkeypatch.delenv("DEFAULT_VOICE_MODEL", raising=False)
    assert r.default_for("image").value == "gemini-nano-banana-2.1"


def test_order_is_default_then_strongest_then_newest() -> None:
    models = [
        _m("lite", "2026-07-01", "budget"),
        _m("std-old", "2025-01-01", "standard"),
        _m("pro", "2025-11-01", "premium"),
        _m("std-new", "2026-10-01", "standard"),
        _m("std-mid", "2026-06-01", "standard"),
    ]
    default = r.pick_default(models)
    assert [m.value for m in r.ordered(models, default)] == [
        "std-new",
        "pro",
        "std-mid",
        "std-old",
        "lite",
    ]


def test_the_cost_ratio_comes_from_pricing() -> None:
    models = r.registry("image")
    default = r.default_for("image", models)
    pro = next(m for m in models if m.value == "gemini-3-pro-image")
    expected = pricing.image_cost("gemini-3-pro-image", "1k", fetch=False) / (
        pricing.image_cost(default.model_name, "1k", fetch=False)
    )
    assert r.cost_ratio(pro, default) == pytest.approx(expected)
    assert r.cost_label(r.cost_ratio(pro, default)) == "4× cost"


@pytest.mark.parametrize(
    ("ratio", "label"),
    [
        (2.0, "2× cost"),
        (4.2, "4× cost"),
        (1.44, "1.4× cost"),
        (2.4, "2.5× cost"),
        (1.05, ""),
        (0.5, "½ cost"),
        (0.72, "¾ cost"),
        (0.1, "10% cost"),
        (None, ""),
    ],
)
def test_cost_labels_are_simple_figures(ratio: float | None, label: str) -> None:
    assert r.cost_label(ratio) == label


@pytest.mark.parametrize(
    ("kind", "default"),
    [
        ("image", "gemini-nano-banana-2.1"),
        ("video", "gemini-omni-1.2-flash"),
        ("music", "lyria-3-clip-preview"),
        ("voice", "gemini-3.8-flash-tts"),
    ],
)
def test_todays_defaults(
    monkeypatch: pytest.MonkeyPatch, kind: str, default: str
) -> None:
    for names in r.PIN_ENV.values():
        for name in names:
            monkeypatch.delenv(name, raising=False)
    assert r.default_value(kind) == default


def test_every_registry_model_has_rank_facts_and_a_price() -> None:
    for kind in r.KINDS:
        for m in r.registry(kind):
            assert m.released, m.value
            assert m.tier in r.TIERS, m.value
            assert m.family, m.value
            assert m.unit_cost is not None, m.value
