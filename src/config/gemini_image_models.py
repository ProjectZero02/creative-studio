# Copyright 2025 Google LLC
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

"""Configuration and registry for Gemini Image Generation models."""

from dataclasses import dataclass, field


# The thinnest shapes. Probed live on 2026-12-07 (scripts/spikes/
# image_ratio_probe.py, 1K): every model returns them, but Nano Banana 2.1
# with Google Search grounding ran out of tokens at 1:8 (finish reason
# MAX_TOKENS, no image) and worked with search off. So search is turned off
# for these shapes (models/gemini.py).
NO_SEARCH_RATIOS = frozenset({"1:8", "8:1", "1:4", "4:1"})


@dataclass
class GeminiImageModelConfig:
    """Configuration for a specific Gemini Image Generation model version."""

    version_id: str  # Short ID for UI/Logic (e.g., "3.0-pro", "3.1-flash")
    model_name: str  # Full API Model ID (e.g., "gemini-3.1-flash-image")
    display_name: str  # Human-readable name (e.g., "Gemini 3.1 Flash")
    button_label: str  # Label for the UI button (e.g., "Flash", "Pro", "2")

    # Capabilities
    max_input_images: int
    max_output_images: int
    requires_base_url: bool = False

    supported_aspect_ratios: list[str] = field(
        default_factory=lambda: [
            "1:1",
            "3:2",
            "2:3",
            "3:4",
            "4:3",
            "4:5",
            "5:4",
            "9:16",
            "16:9",
            "21:9",
        ],
    )
    supported_image_sizes: list[str] = field(
        default_factory=lambda: ["1K", "2K"],
    )
    supported_input_mime_types: list[str] = field(
        default_factory=lambda: [
            "image/jpeg",
            "image/png",
            "image/webp",
            "application/pdf",
        ],
    )

    # Future-proofing
    supports_negative_prompt: bool = False
    supports_person_generation_filter: bool = True
    supports_search: bool = False
    supports_thinking: bool = False
    # Rough wall-clock time for one generation, shown as a hint while it runs.
    typical_generation_seconds: int = 15
    # Ranking (services/studio_options.model_choices): the default is the
    # newest "standard" model with a known price. `released` is the date the
    # model became available to this app (ISO date); `tier` is "budget",
    # "standard" or "premium" within its `family`.
    released: str = ""
    tier: str = "standard"
    family: str = "nano-banana"


# Single source of truth
GEMINI_IMAGE_MODELS: list[GeminiImageModelConfig] = [
    GeminiImageModelConfig(
        version_id="3.0-pro",
        released="2025-11-17",
        tier="premium",
        model_name="gemini-3-pro-image",
        display_name="Gemini 3 Pro",
        typical_generation_seconds=30,
        button_label="Pro",
        max_input_images=14,
        max_output_images=1,
        requires_base_url=True,
        supported_image_sizes=["1K", "2K", "4K"],
        supports_search=True,
    ),
    GeminiImageModelConfig(
        version_id="3.1-flash",
        released="2026-06-01",
        tier="standard",
        model_name="gemini-3.1-flash-image",
        display_name="Gemini 3.1 Flash",
        button_label="2",
        max_input_images=14,
        max_output_images=1,
        requires_base_url=True,
        supported_aspect_ratios=[
            "1:1",
            "3:2",
            "2:3",
            "3:4",
            "4:3",
            "1:4",
            "4:1",
            "4:5",
            "5:4",
            "1:8",
            "8:1",
            "9:16",
            "16:9",
            "21:9",
        ],
        supported_image_sizes=["512", "1K", "2K", "4K"],
        supported_input_mime_types=[
            "image/jpeg",
            "image/png",
            "image/webp",
            "application/pdf",
            "video/mp4",
            "video/quicktime",
            "video/x-matroska",
            "video/webm",
        ],
        supports_search=True,
        supports_thinking=True,
    ),
    GeminiImageModelConfig(
        version_id="3.1-flash-lite",
        released="2026-07-09",
        tier="budget",
        model_name="gemini-3.1-flash-lite-image",
        display_name="Gemini 3.1 Flash-Lite",
        button_label="2 Lite",
        max_input_images=14,
        max_output_images=1,
        requires_base_url=True,
        supported_aspect_ratios=[
            "1:1",
            "3:2",
            "2:3",
            "3:4",
            "4:3",
            "1:4",
            "4:1",
            "4:5",
            "5:4",
            "1:8",
            "8:1",
            "9:16",
            "16:9",
            "21:9",
        ],
        supported_image_sizes=["1K"],
        supported_input_mime_types=[
            "image/jpeg",
            "image/png",
            "image/webp",
            "application/pdf",
            "video/mp4",
            "video/quicktime",
            "video/x-matroska",
            "video/webm",
        ],
        supports_search=False,
        supports_thinking=True,
    ),
    GeminiImageModelConfig(
        version_id="nano-banana-2.1",
        released="2026-10-06",
        tier="standard",
        model_name="gemini-nano-banana-2.1",
        display_name="Gemini Nano Banana 2.1",
        button_label="2.1",
        max_input_images=14,
        max_output_images=1,
        # Validated live on the default Agent Platform `global` endpoint (2026-10-06
        # spike): the literal id works without a custom base_url, so the flag
        # stays False. See nanobanana-2.1-spike-2026-10-06.md.
        requires_base_url=False,
        # The doc lists 15 ratios including 9:21, but the API refuses 9:21
        # (400 INVALID_ARGUMENT, probed live 2026-12-08 with
        # scripts/spikes/image_ratio_probe.py). These 14 all returned images.
        supported_aspect_ratios=[
            "1:1",
            "3:2",
            "2:3",
            "3:4",
            "4:3",
            "1:4",
            "4:1",
            "4:5",
            "5:4",
            "1:8",
            "8:1",
            "9:16",
            "16:9",
            "21:9",
        ],
        supported_image_sizes=["1K", "2K", "4K"],
        # Doc input MIME: png/jpeg/webp/heic/heif; video input is supported.
        supported_input_mime_types=[
            "image/png",
            "image/jpeg",
            "image/webp",
            "image/heic",
            "image/heif",
            "video/mp4",
            "video/quicktime",
            "video/x-matroska",
            "video/webm",
        ],
        supports_search=True,
        supports_thinking=True,
    ),
]


def _ratio_value(ratio: str) -> float | None:
    try:
        w, h = (float(x) for x in str(ratio).split(":"))
    except (TypeError, ValueError):
        return None
    return w / h if w > 0 and h > 0 else None


def fit_image_settings(
    cfg: "GeminiImageModelConfig | None", aspect: str, size: str | None
) -> tuple[str, str | None]:
    """``aspect`` and ``size`` moved onto what ``cfg`` supports.

    A shape the model refuses (an old saved setting, a typed "9:21") becomes
    the supported shape closest to it; an unsupported size becomes the
    nearest smaller one, else the model's first. Unknown models pass through.
    """
    if cfg is None:
        return aspect, size
    ratios = cfg.supported_aspect_ratios
    if aspect not in ratios and ratios:
        wanted = _ratio_value(aspect)
        if wanted is None:
            aspect = "1:1" if "1:1" in ratios else ratios[0]
        else:
            aspect = min(
                ratios, key=lambda r: abs((_ratio_value(r) or 1.0) - wanted)
            )
    sizes = cfg.supported_image_sizes
    if size and sizes and size not in sizes:
        order = ["512", "1K", "2K", "4K"]
        rank = order.index(size) if size in order else 1
        smaller = [s for s in sizes if s in order and order.index(s) <= rank]
        size = smaller[-1] if smaller else sizes[0]
    return aspect, size


def get_gemini_image_model_config(
    model_name_or_version: str,
) -> GeminiImageModelConfig | None:
    """Find config by either full model name or short version ID."""
    for model in GEMINI_IMAGE_MODELS:
        if model_name_or_version in (model.model_name, model.version_id):
            return model
    return None
