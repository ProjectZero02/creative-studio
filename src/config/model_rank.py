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
"""Which model each mode starts on, and how the model pickers are ordered.

The owner's rule: the default is the **newest cost-effective model**, worked
out here rather than hard-coded. That is the newest ``standard``-tier model
with a known price. A newer model that costs more is offered, not made the
default, and shows its cost against the default ("2× cost").

Every registry entry carries ``released`` (ISO date), ``tier`` (``budget`` /
``standard`` / ``premium``) and ``family``. The price is one standard unit
per mode, from ``config/pricing.py`` list prices (never a network call):

* image: one 1K image
* video: 8 seconds of 720p video with sound
* music: one track
* voice: 1,000 characters of speech (about a minute)

An env var still pins a mode's default when the owner sets it
(``GEMINI_IMAGE_GEN_MODEL``, ``DEFAULT_VEO_MODEL_NAME``,
``LYRIA_DEFAULT_MODEL``, ``DEFAULT_VOICE_MODEL``).

This module is pure and has no service imports, so config modules can use it
at import time. ``services/studio_options.model_choices`` adds the daily model
catalog (services/model_catalog.py) on top.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, replace

KINDS = ("image", "video", "music", "voice")
TIERS = ("premium", "standard", "budget")  # strongest first

# The env var that pins each mode's default, when set.
PIN_ENV = {
    "image": ("GEMINI_IMAGE_GEN_MODEL",),
    "video": ("DEFAULT_VEO_MODEL_NAME",),
    "music": ("LYRIA_DEFAULT_MODEL",),
    "voice": ("DEFAULT_VOICE_MODEL",),
}

VIDEO_SECONDS = 8
VOICE_CHARACTERS = 1000
VOICE_CHARS_PER_SECOND = 15  # about 900 characters a minute of speech


@dataclass(frozen=True)
class ModelInfo:
    """One model as the pickers see it."""

    kind: str
    value: str  # what the Home picker sends (and pages store)
    model_name: str  # the API id, used for prices and the model catalog
    label: str
    released: str  # ISO date; "" sorts as oldest
    tier: str  # budget / standard / premium
    family: str
    unit_cost: float | None = None  # USD per standard unit, None = no price
    first_seen: str = ""  # from the model catalog (NEW badge); "" = released


# ------------------------------------------------------------------ registry


def _image() -> list[ModelInfo]:
    from config.gemini_image_models import GEMINI_IMAGE_MODELS

    return [
        ModelInfo(
            "image",
            m.model_name,
            m.model_name,
            m.display_name,
            m.released,
            m.tier,
            m.family,
        )
        for m in GEMINI_IMAGE_MODELS
    ]


def _video() -> list[ModelInfo]:
    from config.default import Default
    from config.omni_models import OMNI_MODELS
    from config.veo_models import VEO_MODELS

    out = [
        ModelInfo(
            "video",
            m.version_id,
            m.model_name,
            m.display_name,
            m.released,
            m.tier,
            m.family,
        )
        # Older Omni previews stay out of the pickers (a deep link still works).
        for m in OMNI_MODELS
        if "preview" not in m.model_name
    ]
    pin = os.environ.get("DEFAULT_VEO_MODEL_NAME", "").strip()
    try:  # SHOW_VEO_MODELS, through the one switch the pages use
        from config.video_studio_models import veo_models_shown

        shown = veo_models_shown()
    except ImportError:  # video_studio_models is still importing
        shown = Default().SHOW_VEO_MODELS
    if shown or pin:
        out += [
            ModelInfo(
                "video",
                m.version_id,
                m.model_name,
                m.display_name,
                m.released,
                m.tier,
                m.family,
            )
            for m in VEO_MODELS
            # A Veo model pinned as the default is offered even when hidden.
            if shown or pin in (m.model_name, m.version_id)
        ]
    return out


def _music() -> list[ModelInfo]:
    from config.lyria_models import LYRIA_MODELS

    return [
        ModelInfo(
            "music",
            m.model_name,
            m.model_name,
            m.display_name,
            m.released,
            m.tier,
            m.family,
        )
        for m in LYRIA_MODELS
    ]


def _voice() -> list[ModelInfo]:
    from config.gemini_tts import GEMINI_TTS_MODELS
    from config.voice import CHIRP_ENGINE, CHIRP_LABEL, CHIRP_RANK

    out = [
        ModelInfo(
            "voice",
            model_id,
            model_id,
            m["label"],
            m.get("released", ""),
            m.get("tier", "standard"),
            m.get("family", "gemini-tts"),
        )
        for model_id, m in GEMINI_TTS_MODELS.items()
    ]
    out.append(
        ModelInfo(
            "voice",
            CHIRP_ENGINE,
            CHIRP_ENGINE,
            CHIRP_LABEL,
            CHIRP_RANK["released"],
            CHIRP_RANK["tier"],
            CHIRP_RANK["family"],
        )
    )
    return out


_REGISTRY = {"image": _image, "video": _video, "music": _music, "voice": _voice}


def unit_cost(kind: str, model_name: str) -> float | None:
    """USD for one standard unit of the mode (list price, no network)."""
    try:
        cost = _unit_cost(kind, model_name)
    except Exception:  # pylint: disable=broad-except
        return None
    return cost if cost and cost > 0 else None  # a zero price is no price


def _unit_cost(kind: str, model_name: str) -> float | None:
    """One standard unit of the mode at list price (see the module docstring)."""
    from config import pricing

    if kind == "image":
        return pricing.image_cost(model_name, "1k", fetch=False)
    if kind == "video":
        rate = pricing.video_rate_per_second(
            model_name, "720p", True, fetch=False
        )
        return rate * VIDEO_SECONDS if rate is not None else None
    if kind == "music":
        return pricing.estimate(model_name, {"sample_count": 1}, fetch=False)
    if kind == "voice":
        units = {
            "characters_synthesized": VOICE_CHARACTERS,
            "audio_seconds": VOICE_CHARACTERS / VOICE_CHARS_PER_SECOND,
        }
        return pricing.estimate(model_name, units, fetch=False)
    return None


def registry(kind: str) -> list[ModelInfo]:
    """Every model the registries offer for a mode, priced."""
    build = _REGISTRY.get(kind)
    if not build:
        return []
    return [replace(m, unit_cost=unit_cost(kind, m.model_name)) for m in build()]


# ------------------------------------------------------------------ the rule


def _tier_rank(tier: str) -> int:
    return TIERS.index(tier) if tier in TIERS else len(TIERS)


def _find(models: list[ModelInfo], name: str) -> ModelInfo | None:
    name = (name or "").strip()
    if not name:
        return None
    for m in models:
        if name in (m.value, m.model_name):
            return m
    return None


def pinned(kind: str, models: list[ModelInfo]) -> ModelInfo | None:
    """The model an env var pins for this mode, when one is set and offered."""
    for env in PIN_ENV.get(kind, ()):
        value = os.environ.get(env, "").strip()
        if not value:
            continue
        found = _find(models, value)
        if found is None and kind == "music":
            from config.lyria_models import get_lyria_model_config

            cfg = get_lyria_model_config(value)
            found = _find(models, cfg.model_name) if cfg else None
        if found is not None:
            return found
    return None


def pick_default(
    models: list[ModelInfo], pin: ModelInfo | None = None
) -> ModelInfo | None:
    """The newest standard-tier model with a known price.

    A pinned model wins. With no priced standard model, the newest priced
    model of any tier; with no price at all, the first model.
    """
    if not models:
        return None
    if pin is not None and pin in models:
        return pin
    priced = [m for m in models if m.unit_cost is not None]
    standard = [m for m in priced if m.tier == "standard"]
    pool = standard or priced
    if not pool:
        return models[0]
    return max(pool, key=lambda m: (m.released, -_tier_rank(m.tier)))


def ordered(models: list[ModelInfo], default: ModelInfo | None) -> list[ModelInfo]:
    """The default first, then premium, standard, budget; newest first."""
    rest = sorted(
        (m for m in models if m != default),
        key=lambda m: (_tier_rank(m.tier), _desc(m.released)),
    )
    return ([default] if default in models else []) + rest


def _desc(date: str) -> tuple:
    # Newest first: sort on the negated digits of the ISO date.
    digits = "".join(ch for ch in date if ch.isdigit())
    return (-int(digits) if digits else 0,)


def cost_ratio(model: ModelInfo, default: ModelInfo | None) -> float | None:
    """The model's unit cost over the default's (None when either is unknown)."""
    if default is None or model.unit_cost is None or not default.unit_cost:
        return None
    return model.unit_cost / default.unit_cost


# Simple figures a person reads at a glance.
_FRACTIONS = ((0.25, "¼"), (1 / 3, "⅓"), (0.5, "½"), (2 / 3, "⅔"), (0.75, "¾"))


def cost_label(ratio: float | None) -> str:
    """'2× cost', '1.5× cost', '½ cost'; '' when about the same or unknown."""
    if ratio is None or ratio <= 0 or 0.9 <= ratio <= 1.1:
        return ""
    if ratio > 1:
        if ratio < 1.5:
            figure = round(ratio, 1)
        elif ratio < 3:
            figure = round(ratio * 2) / 2
        else:
            figure = round(ratio)
        return f"{figure:g}× cost"
    if ratio < 0.2:
        return f"{max(ratio, 0.01):.0%} cost"
    _, sign = min(_FRACTIONS, key=lambda pair: abs(pair[0] - ratio))
    return f"{sign} cost"


def default_for(kind: str, models: list[ModelInfo] | None = None) -> ModelInfo | None:
    """The mode's default from the registries (and a pin), with no catalog."""
    models = registry(kind) if models is None else models
    return pick_default(models, pinned(kind, models))


def default_value(kind: str, fallback: str = "") -> str:
    """The default model's picker value for a mode (fallback when none)."""
    found = default_for(kind)
    return found.value if found else fallback
