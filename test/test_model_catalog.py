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
"""The daily model list: new models in, retired models out (audit M2)."""

import copy

import pytest

from config import gemini_image_models, gemini_tts, lyria_models, omni_models, pricing, veo_models
from services import model_catalog as mc
from services import studio_options as so

TODAY = "2026-12-07"


@pytest.fixture(autouse=True)
def catalog(monkeypatch: pytest.MonkeyPatch):
    """An in-memory catalog; registries and the price book restored after."""
    saved = {
        "image": list(gemini_image_models.GEMINI_IMAGE_MODELS),
        "omni": list(omni_models.OMNI_MODELS),
        "veo": list(veo_models.VEO_MODELS),
        "lyria": list(lyria_models.LYRIA_MODELS),
        "tts": dict(gemini_tts.GEMINI_TTS_MODELS),
        "tokens": dict(pricing.TOKEN_MODELS),
        "units": dict(pricing.UNIT_MODELS),
    }
    store: dict = {}
    monkeypatch.setattr(mc, "read_store", lambda: copy.deepcopy(store) or mc._empty())
    monkeypatch.setattr(mc, "write_store", lambda s: store.update(copy.deepcopy(s)))
    monkeypatch.setattr(mc, "_enabled", lambda: False)  # never a background run
    for name in ("GEMINI_IMAGE_GEN_MODEL", "DEFAULT_VEO_MODEL_NAME", "LYRIA_DEFAULT_MODEL", "DEFAULT_VOICE_MODEL"):
        monkeypatch.delenv(name, raising=False)
    mc.clear_cache()
    mc._registered.clear()
    yield store
    gemini_image_models.GEMINI_IMAGE_MODELS[:] = saved["image"]
    omni_models.OMNI_MODELS[:] = saved["omni"]
    veo_models.VEO_MODELS[:] = saved["veo"]
    lyria_models.LYRIA_MODELS[:] = saved["lyria"]
    gemini_tts.GEMINI_TTS_MODELS.clear()
    gemini_tts.GEMINI_TTS_MODELS.update(saved["tts"])
    pricing.TOKEN_MODELS.clear()
    pricing.TOKEN_MODELS.update(saved["tokens"])
    pricing.UNIT_MODELS.clear()
    pricing.UNIT_MODELS.update(saved["units"])
    mc.clear_cache()
    mc._registered.clear()


def _registry_ids() -> list[str]:
    return [r[2] for r in mc._registry_rows()]


def _facts(released: str, tier: str, price: float = 0.04, name: str = "") -> dict:
    return {
        "released": released,
        "tier": tier,
        "list_price_usd": price,
        "display_name": name,
        "sources": ["https://cloud.google.com/vertex-ai/generative-ai/pricing"],
    }


def _refresh(extra=(), drop=(), facts=None, billed=True, calls=None):
    calls = calls if calls is not None else []

    def researcher(model_id, family, kind):
        calls.append(model_id)
        return (facts or {}).get(model_id, _facts(TODAY, "standard"))

    available = [m for m in _registry_ids() if m not in drop] + list(extra)
    return mc.refresh(
        lister=lambda: available,
        researcher=researcher,
        billed=lambda _m: billed,
        now=TODAY,
    )


def _image_values() -> list[str]:
    return [o["value"] for o in so.fields("image")[0]["options"]]


def test_a_new_standard_model_in_a_known_family_becomes_the_default() -> None:
    state = _refresh(
        extra=["gemini-3.9-flash-image"],
        facts={"gemini-3.9-flash-image": _facts("2026-12-01", "standard", 0.03, "Nano Banana 3")},
    )
    entry = state["models"]["gemini-3.9-flash-image"]
    assert entry["status"] == "added" and entry["based_on"] == "gemini-3.1-flash-image"
    field = so.fields("image")[0]
    assert field["default"] == "gemini-3.9-flash-image"
    first = field["options"][0]
    assert first["value"] == "gemini-3.9-flash-image" and first["new"] is True
    assert first["hint"] == "NEW · Recommended"
    # It copied its settings from the closest sibling, so jobs can use it.
    assert gemini_image_models.get_gemini_image_model_config("gemini-3.9-flash-image")
    assert state["history"] == []  # first refresh: nothing to compare with
    assert state["defaults"]["image"] == "gemini-3.9-flash-image"


def test_a_new_premium_model_shows_new_and_its_cost_but_is_not_the_default() -> None:
    _refresh(
        extra=["gemini-3.9-pro-image"],
        facts={"gemini-3.9-pro-image": _facts("2026-12-01", "premium", 0.0672 * 2)},
    )
    field = so.fields("image")[0]
    assert field["default"] == "gemini-nano-banana-2.1"
    pro = next(o for o in field["options"] if o["value"] == "gemini-3.9-pro-image")
    assert pro["new"] is True and pro["hint"] == "NEW · 4× cost" and pro["ratio"] == 4.0


def test_an_unknown_family_is_listed_for_admins_not_offered() -> None:
    state = _refresh(extra=["imagen-5.0-generate-001", "gemini-9-pro"])
    assert state["models"]["imagen-5.0-generate"]["status"] == "unknown"
    assert "gemini-9-pro" not in str(state["models"])  # not a media model
    assert "imagen-5.0-generate-001" not in _image_values()
    assert [e["id"] for e in mc.summary()["unknown"]] == ["imagen-5.0-generate-001"]


def test_an_admin_can_add_an_unknown_model_to_a_family(catalog) -> None:
    _refresh(extra=["gemini-image-x"])
    assert catalog["models"]["gemini-image-x"]["status"] == "unknown"
    mc.add_to_family("gemini-image-x", "nano-banana")
    state = _refresh(extra=["gemini-image-x"])
    assert state["models"]["gemini-image-x"]["status"] == "added"
    assert "gemini-image-x" in _image_values()


def test_a_retired_model_disappears_and_the_next_default_takes_over() -> None:
    _refresh(drop=["gemini-nano-banana-2.1"])
    values = _image_values()
    assert "gemini-nano-banana-2.1" not in values
    assert so.fields("image")[0]["default"] == "gemini-3.1-flash-image"
    assert "gemini-nano-banana-2.1" in mc.summary()["retired"]
    # A saved setting that names it falls back to the default.
    assert so.clean("image", {"model": "gemini-nano-banana-2.1"})["model"] == "gemini-3.1-flash-image"


def test_the_default_change_is_kept_in_the_history() -> None:
    _refresh()
    state = _refresh(drop=["gemini-nano-banana-2.1"])
    assert state["history"][0] == {
        "date": TODAY,
        "kind": "image",
        "old": "gemini-nano-banana-2.1",
        "new": "gemini-3.1-flash-image",
    }


def test_a_family_missing_from_the_list_is_not_retired() -> None:
    # A listing with no Lyria at all says nothing about Lyria: keep it.
    lyria = [m.model_name for m in lyria_models.LYRIA_MODELS]
    _refresh(drop=lyria)
    assert [o["value"] for o in so.fields("music")[0]["options"]][0] == "lyria-3-clip-preview"


def test_a_model_with_no_confirmed_price_is_not_offered() -> None:
    state = _refresh(
        extra=["gemini-3.9-flash-image"],
        facts={"gemini-3.9-flash-image": _facts("2026-12-01", "standard", 0.0)},
    )
    assert state["models"]["gemini-3.9-flash-image"]["status"] == "no_price"
    assert "gemini-3.9-flash-image" not in _image_values()


def test_a_looked_up_price_needs_a_billing_catalog_sku() -> None:
    state = _refresh(extra=["gemini-3.9-flash-image"], billed=False)
    assert state["models"]["gemini-3.9-flash-image"]["status"] == "no_price"


def test_a_book_price_confirms_a_new_model() -> None:
    # gemini-3.8-flash-lite-tts is in the price book but not the registry.
    state = _refresh(
        extra=["gemini-3.8-flash-lite-tts"],
        facts={"gemini-3.8-flash-lite-tts": _facts("2026-11-20", "budget", 0.0)},
        billed=False,
    )
    entry = state["models"]["gemini-3.8-flash-lite-tts"]
    assert entry["status"] == "added" and entry["price_source"] == "price book"
    voice = so.fields("voice")[0]
    assert "gemini-3.8-flash-lite-tts" in [o["value"] for o in voice["options"]]
    assert voice["default"] == "gemini-3.8-flash-tts"


def test_a_much_older_model_is_noted_not_added() -> None:
    state = _refresh(
        extra=["gemini-2.5-flash-image"],
        facts={"gemini-2.5-flash-image": _facts("2025-08-26", "standard")},
    )
    assert state["models"]["gemini-2.5-flash-image"]["status"] == "older"
    assert "gemini-2.5-flash-image" not in _image_values()


def test_each_new_model_is_looked_up_once() -> None:
    calls: list[str] = []
    _refresh(extra=["gemini-3.9-flash-image"], calls=calls)
    _refresh(extra=["gemini-3.9-flash-image"], calls=calls)
    assert calls == ["gemini-3.9-flash-image"]


def test_a_failed_lookup_is_tried_again() -> None:
    def broken(*_args):
        raise RuntimeError("quota")

    available = _registry_ids() + ["gemini-3.9-flash-image"]
    state = mc.refresh(lister=lambda: available, researcher=broken, now=TODAY)
    assert state["models"]["gemini-3.9-flash-image"]["status"] == "lookup_failed"
    calls: list[str] = []
    _refresh(extra=["gemini-3.9-flash-image"], calls=calls)
    assert calls == ["gemini-3.9-flash-image"]


def test_a_listing_error_keeps_the_last_good_list() -> None:
    _refresh(drop=["gemini-nano-banana-2.1"])

    def failing():
        raise RuntimeError("403")

    state = mc.refresh(lister=failing, researcher=lambda *a: {}, now=TODAY)
    assert state["ok"] is True and state["error"] == "403"
    assert "gemini-nano-banana-2.1" not in _image_values()


def test_with_no_list_ever_the_registry_is_used() -> None:
    def failing():
        raise RuntimeError("403")

    state = mc.refresh(lister=failing, researcher=lambda *a: {}, now=TODAY)
    assert state["ok"] is False
    assert "gemini-nano-banana-2.1" in _image_values()


def test_a_picker_is_never_emptied() -> None:
    lyria = [m.model_name for m in lyria_models.LYRIA_MODELS]
    # Lyria is "covered" by another Lyria id, yet none of ours is listed.
    _refresh(drop=lyria, extra=["lyria-9-experimental"], facts={"lyria-9-experimental": _facts("2026-12-01", "standard", 0)})
    assert [o["value"] for o in so.fields("music")[0]["options"]]


def test_due_after_a_day_and_not_while_refreshing() -> None:
    now = 1_000_000.0
    assert mc.due({"refreshed_ts": now - mc.REFRESH_SECONDS, "ok": True}, at=now)
    assert not mc.due({"refreshed_ts": now - 60, "ok": True}, at=now)
    assert not mc.due({"refreshed_ts": 0, "refreshing_until": now + 60}, at=now)
    assert not mc.due({"refreshed_ts": 0, "ok": False, "failed_ts": now - 60}, at=now)


@pytest.mark.parametrize(
    ("model_id", "family"),
    [
        ("gemini-3.9-flash-image", "nano-banana"),
        ("gemini-nano-banana-3", "nano-banana"),
        ("gemini-omni-2.0-flash", "omni"),
        ("veo-4.0-generate-001", "veo"),
        ("lyria-4-pro-preview", "lyria"),
        ("gemini-4.0-flash-tts", "gemini-tts"),
        ("gemini-4-neon", ""),
        ("imagen-5.0-generate-001", ""),
    ],
)
def test_families(model_id: str, family: str) -> None:
    assert mc.family_of(model_id) == family
