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

import functools
import json
import os
from dataclasses import dataclass, field
from typing import TypedDict

from dotenv import load_dotenv
from pydantic import BaseModel

from common.identity import require_authenticated_user
from common.verified_identity import resolve_auth_mode, validate_identity_config

load_dotenv(override=True)


def _csv_env(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    """Read a comma-separated env var into a tuple, falling back to ``default``."""
    raw = os.environ.get(name, "")
    values = tuple(item.strip() for item in raw.split(",") if item.strip())
    return values or default


# Define ImageModel here
class ImageModel(TypedDict):
    """Defines Models For Image Generation."""

    display: str
    model_name: str


class NavItem(BaseModel):
    id: int
    display: str
    icon: str
    route: str | None = None
    group: str | None = None
    align: str | None = None
    feature_flag: str | None = None
    feature_flag_not: str | None = None
    description: str | None = None
    video_url: str | None = None
    video_object_position: str | None = None


class NavConfig(BaseModel):
    pages: list[NavItem]


@dataclass
class Default:
    """Defaults class."""

    VERSION: str = "1.26.0"  # Fallback if package metadata is missing
    BUILD_COMMIT: str = ""
    BUILD_DATE: str = ""
    # Product name shown in the UI (sidebar, page titles, sign-in).
    APP_NAME: str = os.environ.get("APP_NAME", "Creative Studio")

    APP_ENV: str = os.environ.get("APP_ENV", "")
    REQUIRE_AUTHENTICATED_USER: bool = require_authenticated_user(APP_ENV)
    # Identity source mode, derived from APP_ENV (not an operator boolean):
    # deployed envs verify the IAP assertion; local envs use a mock identity.
    AUTH_MODE: str = resolve_auth_mode(APP_ENV, os.environ.get("AUTH_MODE"))
    # Per-env IAP JWT audience (opaque, infra-owned). Required in iap mode; the
    # literal value is never hardcoded. Startup validation enforces its presence.
    IAP_JWT_AUDIENCE: str = os.environ.get("IAP_JWT_AUDIENCE", "")
    API_BASE_URL: str = os.environ.get(
        "API_BASE_URL",
        f"http://localhost:{os.environ.get('PORT', '8080')}",
    )

    SERVICE_ACCOUNT_EMAIL: str = os.environ.get("SERVICE_ACCOUNT_EMAIL")
    # Gemini
    PROJECT_ID: str = os.environ.get("PROJECT_ID")
    LOCATION: str = os.environ.get("LOCATION", "us-central1")
    # Centralized Agent Platform API version for all google-genai client inits.
    # Defaults to "v1beta1" (the google-genai SDK default for Agent Platform) so the
    # effective behavior is unchanged; override via VERTEX_API_VERSION to switch
    # the API surface in one place.
    VERTEX_API_VERSION: str = os.environ.get("VERTEX_API_VERSION", "v1beta1")
    # Gemini 3.x models are not served from single regions such as us-central1 —
    # only from the global endpoint (and the us/eu multi-regions). LOCATION stays
    # regional because Veo/Imagen/Lyria/VTO and the Cloud Tasks queue need it.
    GEMINI_LOCATION: str = os.environ.get("GEMINI_LOCATION", "global")
    GEMINI_TTS_LOCATION: str = os.environ.get("GEMINI_TTS_LOCATION", "global")
    GA_MEASUREMENT_ID: str = os.environ.get("GA_MEASUREMENT_ID")
    # Live voice agent (call button on every page; see docs/LIVE_AGENT_PLAN.md).
    LIVE_AGENT_ENABLED: bool = (
        os.environ.get("LIVE_AGENT_ENABLED", "true").lower() == "true"
    )
    LIVE_MODEL: str = os.environ.get("LIVE_MODEL", "gemini-3.8-live")
    LIVE_LOCATION: str = os.environ.get("LIVE_LOCATION", "us-central1")
    LIVE_VOICE: str = os.environ.get("LIVE_VOICE", "Aoede")
    # Live Avatar: a talking presenter video instead of voice only, when the
    # presenter turns on "Avatar" in the call dock. A preset avatar name, or
    # empty to hide the switch. Video costs far more tokens than audio.
    LIVE_AVATAR: str = os.environ.get("LIVE_AVATAR", "Kira")
    # The avatar's voice. Without one the avatar speaks with a male default
    # voice, which does not match Kira, so it gets a female voice.
    LIVE_AVATAR_VOICE: str = os.environ.get("LIVE_AVATAR_VOICE", "Aoede")
    # NON_BLOCKING job tools with WHEN_IDLE results. Set false for Live models
    # that only support blocking tools; results then arrive as text updates.
    LIVE_ASYNC_TOOLS: bool = (
        os.environ.get("LIVE_ASYNC_TOOLS", "true").lower() == "true"
    )
    # Use the scripted offline agent (typed commands, no model) instead of Live.
    LIVE_AGENT_OFFLINE: bool = (
        os.environ.get("LIVE_AGENT_OFFLINE", "false").lower() == "true"
    )
    # Newest Gemini text model (Gemini 4 Neon; served from GEMINI_LOCATION=global).
    MODEL_ID: str = os.environ.get("MODEL_ID", "gemini-4-neon")
    INIT_VERTEX: bool = True
    # Pins the image default when set. Unset, the default is the newest
    # cost-effective image model (config/model_rank.py); this value is only
    # the last fallback.
    GEMINI_IMAGE_GEN_MODEL: str = os.environ.get(
        "GEMINI_IMAGE_GEN_MODEL",
        "gemini-nano-banana-2.1",
    )
    GEMINI_IMAGE_GEN_LOCATION: str = os.environ.get(
        "GEMINI_IMAGE_GEN_LOCATION",
        "global",
    )
    GEMINI_IMAGE_GEN_API_BASE_URL: str | None = os.environ.get(
        "GEMINI_IMAGE_GEN_API_BASE_URL",
    )

    GEMINI_AUDIO_ANALYSIS_MODEL_ID: str = os.environ.get(
        "GEMINI_AUDIO_ANALYSIS_MODEL_ID",
        "gemini-4-neon",  # newest Gemini; takes audio input
    )
    # Gemini Writers Workshop: the model picker offers exactly these models, and
    # GEMINI_WRITERS_WORKSHOP_MODEL_ID is the one preselected (it is added to the
    # picker if it is not already listed).
    GEMINI_WRITERS_WORKSHOP_MODELS: tuple[str, ...] = _csv_env(
        "GEMINI_WRITERS_WORKSHOP_MODELS",
        ("gemini-4-neon", "gemini-4-argon", "gemini-3.8-flash"),
    )
    GEMINI_WRITERS_WORKSHOP_MODEL_ID: str = os.environ.get(
        "GEMINI_WRITERS_WORKSHOP_MODEL_ID",
        "gemini-4-neon",
    )
    # Storyboarder Narrative Writer: the model picker offers exactly these
    # models, and GEMINI_STORYBOARDER_NARRATIVE_MODEL_ID is the one preselected
    # (it is added to the picker if it is not already listed).
    GEMINI_STORYBOARDER_NARRATIVE_MODELS: tuple[str, ...] = _csv_env(
        "GEMINI_STORYBOARDER_NARRATIVE_MODELS",
        (
            "gemini-4-neon",
            "gemini-3.8-flash",
            "gemini-4-argon",
            "gemini-3.5-flash-lite",
        ),
    )
    GEMINI_STORYBOARDER_NARRATIVE_MODEL_ID: str = os.environ.get(
        "GEMINI_STORYBOARDER_NARRATIVE_MODEL_ID",
        "gemini-4-neon",
    )
    GEMINI_CRITIQUE_MODEL_ID: str = os.environ.get(
        "GEMINI_CRITIQUE_MODEL_ID",
        "gemini-4-neon",
    )
    GEMINI_CRITIQUE_LOCATION: str = os.environ.get(
        "GEMINI_CRITIQUE_LOCATION",
        "global",
    )

    # Collections
    GENMEDIA_FIREBASE_DB: str = os.environ.get("GENMEDIA_FIREBASE_DB", "(default)")
    GENMEDIA_COLLECTION_NAME: str = os.environ.get(
        "GENMEDIA_COLLECTION_NAME",
        "genmedia",
    )
    SESSIONS_COLLECTION_NAME: str = os.environ.get(
        "SESSIONS_COLLECTION_NAME",
        "sessions",
    )

    # storage
    GENMEDIA_BUCKET: str = os.environ.get("GENMEDIA_BUCKET", f"{PROJECT_ID}-assets")
    # Sub-paths default to the main bucket, so a deploy that only sets
    # GENMEDIA_BUCKET never points at a bucket that does not exist.
    _BUCKET_BASE = GENMEDIA_BUCKET.removeprefix("gs://").rstrip("/")
    VIDEO_BUCKET: str = os.environ.get("VIDEO_BUCKET", f"{_BUCKET_BASE}/videos")
    IMAGE_BUCKET: str = os.environ.get("IMAGE_BUCKET", f"{_BUCKET_BASE}/images")
    GCS_ASSETS_BUCKET: str = os.environ.get("GCS_ASSETS_BUCKET")

    # Library
    LIBRARY_MEDIA_PER_PAGE: int = int(os.environ.get("LIBRARY_MEDIA_PER_PAGE", 15))

    # Veo
    # Gemini Omni is the default video model everywhere. Veo stays available for
    # upstream merges: set SHOW_VEO_MODELS=true to list Veo in the video model
    # pickers again (a ?veo_model= deep link to a Veo model always works).
    SHOW_VEO_MODELS: bool = os.environ.get("SHOW_VEO_MODELS", "false").lower() == "true"
    # Pins the default video model for every page when set (name kept so
    # existing deploys work); a veo-* name makes Veo the default again.
    # Unset: the newest cost-effective video model (config/model_rank.py).
    DEFAULT_VEO_MODEL_NAME: str = os.environ.get(
        "DEFAULT_VEO_MODEL_NAME",
        "gemini-omni-1.2-flash",
    )
    VEO_LOCATION: str = os.environ.get("VEO_LOCATION", "us-central1")
    PREVIEW_LOCATION: str = os.environ.get("PREVIEW_LOCATION", "global")

    VEO_MODEL_ID: str = os.environ.get("VEO_MODEL_ID", "veo-3.1-fast-generate-001")
    VEO_PROJECT_ID: str = os.environ.get("VEO_PROJECT_ID", PROJECT_ID)

    VEO_EXP_MODEL_ID: str = os.environ.get(
        "VEO_EXP_MODEL_ID",
        "veo-3.1-generate-001",
    )
    VEO_EXP_FAST_MODEL_ID: str = os.environ.get(
        "VEO_EXP_FAST_MODEL_ID",
        "veo-3.1-fast-generate-001",
    )
    VEO_EXP_PROJECT_ID: str = os.environ.get("VEO_EXP_PROJECT_ID", PROJECT_ID)

    # Gemini Omni
    DEFAULT_OMNI_MODEL_NAME: str = os.environ.get(
        "DEFAULT_OMNI_MODEL_NAME",
        "gemini-omni-1.2-flash",
    )
    OMNI_LOCATION: str = os.environ.get("OMNI_LOCATION", "global")
    OMNI_MODEL_ID: str = os.environ.get(
        "OMNI_MODEL_ID", "gemini-omni-1.2-flash"
    )
    OMNI_PROJECT_ID: str = os.environ.get("OMNI_PROJECT_ID", PROJECT_ID)
    OMNI_TIMEOUT_MS: int = int(os.environ.get("OMNI_TIMEOUT_MS", "600000"))

    # VTO
    VTO_LOCATION: str = os.environ.get("VTO_LOCATION", "us-central1")
    # TODO: virtual-try-on-001 was deprecated by Google on 2026-09-14 and is
    # retired on 2027-03-15. Move Fashion (/fashion, Try on) to its successor
    # before then; set VTO_MODEL_ID to switch without a code change.
    VTO_MODEL_ID: str = os.environ.get("VTO_MODEL_ID", "virtual-try-on-001")
    GENMEDIA_VTO_MODEL_COLLECTION_NAME: str = os.environ.get(
        "GENMEDIA_VTO_MODEL_COLLECTION_NAME",
        "genmedia-vto-model",
    )
    GENMEDIA_VTO_CATALOG_COLLECTION_NAME: str = os.environ.get(
        "GENMEDIA_VTO_CATALOG_COLLECTION_NAME",
        "genmedia-vto-catalog",
    )

    # Temperatures for Character Consistency Workflow
    # Low temp for factual, structured output. Increasing may break JSON parsing.
    TEMP_FORENSIC_ANALYSIS: float = 0.1
    # Low temp for direct, non-creative translation of data to text.
    TEMP_DESCRIPTION_TRANSLATION: float = 0.1
    # Mid-range temp for creative but controlled prompt engineering.
    TEMP_SCENE_GENERATION: float = 0.3
    # Low temp for analytical comparison and structured JSON output.
    TEMP_BEST_IMAGE_SELECTION: float = 0.2

    # Character Consistency
    # NOTE: CHARACTER_CONSISTENCY_IMAGEN_MODEL ("imagen-3.0-capability-001") was
    # removed for the 2026-06-30 GA sunset. The Character Consistency edit steps
    # (subject customization + 16:9 reframe) were ported to the prompt-based
    # Gemini Image (Nano Banana) adapter, which uses GEMINI_IMAGE_GEN_MODEL.
    CHARACTER_CONSISTENCY_VEO_MODEL: str = os.environ.get(
        "CHARACTER_CONSISTENCY_VEO_MODEL",
        "gemini-omni-1.2-flash",  # a veo-* name switches back to Veo
    )
    CHARACTER_CONSISTENCY_GEMINI_MODEL: str = os.environ.get(
        "CHARACTER_CONSISTENCY_GEMINI_MODEL",
        MODEL_ID,
    )
    CHARACTER_CONSISTENCY_GEMINI_LOCATION: str = os.environ.get(
        "CHARACTER_CONSISTENCY_GEMINI_LOCATION",
        "global",
    )

    # Lyria
    LYRIA_LOCATION: str = os.environ.get("LYRIA_LOCATION", "us-central1")
    # Endpoint id for the Lyria 2 predict path only (Lyria 3 uses Interactions).
    LYRIA_MODEL_VERSION: str = os.environ.get("LYRIA_MODEL_VERSION", "lyria-002")
    # Pins the Music default (a config.lyria_models version_id or model name).
    # Unset: the newest cost-effective Lyria model (config/model_rank.py).
    LYRIA_DEFAULT_MODEL: str = os.environ.get("LYRIA_DEFAULT_MODEL", "")
    LYRIA_PROJECT_ID: str = os.environ.get("LYRIA_PROJECT_ID", PROJECT_ID)
    MEDIA_BUCKET: str = os.environ.get("MEDIA_BUCKET", _BUCKET_BASE)

    # Image output folders (names kept for stored media paths).
    IMAGEN_GENERATED_SUBFOLDER: str = os.environ.get(
        "IMAGEN_GENERATED_SUBFOLDER",
        "generated_images",
    )
    IMAGEN_EDITED_SUBFOLDER: str = os.environ.get(
        "IMAGEN_EDITED_SUBFOLDER",
        "edited_images",
    )

    USE_MEDIA_PROXY: bool = os.environ.get("USE_MEDIA_PROXY", "true").lower() == "true"

    # Shared Library: when true (default) any authenticated user can open items
    # from the "All Users" Library view in the detail viewer (read-only). When
    # false, reads are owner-only and the Library hides the "All Users" toggle.
    # Writes/deletes are always owner-scoped regardless of this setting.
    SHARED_LIBRARY: bool = os.environ.get("SHARED_LIBRARY", "true").lower() in (
        "true",
        "1",
        "yes",
    )

    # Interior Design
    INTERIOR_DESIGN_VIDEO_MODEL: str = os.environ.get(
        "INTERIOR_DESIGN_VIDEO_MODEL",
        "gemini-omni-1.2-flash",
    )
    INTERIOR_DESIGN_IMAGE_MODEL: str = os.environ.get(
        "INTERIOR_DESIGN_IMAGE_MODEL",
        "gemini-nano-banana-2.1",
    )
    INTERIOR_DESIGN_VIDEO_DURATION: int = int(
        os.environ.get("INTERIOR_DESIGN_VIDEO_DURATION", 6),
    )

    # Object Rotation
    # Feature flag for the Object Rotation ("Edit Images") workflow. It is
    # referenced by config/navigation.json (to gate the nav entry) and by
    # main.py (to gate the /object-rotation route). Disabled by default per
    # product decision: the Object Rotation page is not exposed.
    #
    # Previously this flag was referenced but never defined, so the navigation
    # lookup `getattr(Default, "EDIT_IMAGES_ENABLED", False)` fell back to False
    # and the page was hidden only implicitly. Defining it here makes that intent
    # explicit while still allowing an operator to opt in via the environment.
    # This fork shows it as "Product 360" in Industry demos, so it is on by default.
    EDIT_IMAGES_ENABLED: bool = (
        os.environ.get("EDIT_IMAGES_ENABLED", "true").lower() == "true"
    )

    # Pages merged into others or kept only for reference (Gemini Omni, Gemini TTS,
    # Chirp 3 HD, Writers Workshop, Virtual Try-On, Shop the Look, Motion Portraits,
    # Character Consistency, Storyboarder, Pixie Compositor, Labs, About, Settings)
    # stay reachable by URL but are left out of the menu and home page unless this
    # is true. See config/navigation.json (feature_flag SHOW_LEGACY_PAGES).
    SHOW_LEGACY_PAGES: bool = (
        os.environ.get("SHOW_LEGACY_PAGES", "false").lower() == "true"
    )

    OBJECT_ROTATION_VIDEO_MODEL: str = os.environ.get(
        "OBJECT_ROTATION_VIDEO_MODEL",
        "gemini-omni-1.2-flash",
    )
    OBJECT_ROTATION_IMAGE_MODEL: str = os.environ.get(
        "OBJECT_ROTATION_IMAGE_MODEL",
        "gemini-nano-banana-2.1",
    )

    # Story Studio (/story): idea -> scenario -> storyboard -> film.
    # STORY_STUDIO_MOCK: "true"/"false" forces demo mode on/off. Empty means
    # automatic: demo mode when APP_ENV is local and no GCP credentials exist
    # (see services/story_service.is_mock_mode).
    STORY_STUDIO_MOCK: str = os.environ.get("STORY_STUDIO_MOCK", "")
    STORIES_COLLECTION_NAME: str = os.environ.get(
        "STORIES_COLLECTION_NAME", "stories"
    )
    # Sets: reusable characters, voices, locations and props (owner-only).
    STORY_SETS_COLLECTION_NAME: str = os.environ.get(
        "STORY_SETS_COLLECTION_NAME", "story_sets"
    )
    # Home chat: saved chats and their projects (folders), owner-only.
    CHATS_COLLECTION_NAME: str = os.environ.get("CHATS_COLLECTION_NAME", "chats")
    PROJECTS_COLLECTION_NAME: str = os.environ.get(
        "PROJECTS_COLLECTION_NAME", "chat_projects"
    )
    # Cost guardrails: every film is capped by these values.
    # A one-shot film is one scene (one continuous take).
    STORY_MIN_SCENES: int = 1
    STORY_MAX_SCENES: int = int(os.environ.get("STORY_MAX_SCENES", 120))
    STORY_MAX_FILM_SECONDS: int = int(os.environ.get("STORY_MAX_FILM_SECONDS", 900))
    STORY_SEQUENCE_THRESHOLD_SCENES: int = int(
        os.environ.get("STORY_SEQUENCE_THRESHOLD_SCENES", 10)
    )
    STORY_AUDIO_OVERLAP_SECONDS: float = float(
        os.environ.get("STORY_AUDIO_OVERLAP_SECONDS", 0.18)
    )
    STORY_MUSIC_LOOP_CROSSFADE: float = float(
        os.environ.get("STORY_MUSIC_LOOP_CROSSFADE", 2.5)
    )
    STORY_COLOR_MATCH: bool = (
        os.environ.get("STORY_COLOR_MATCH", "true").lower() == "true"
    )
    STORY_VIDEO_RESOLUTION: str = os.environ.get("STORY_VIDEO_RESOLUTION", "720p")
    # Story clips are made with Gemini Omni (sound, speech and extension in
    # one model). Spoken scenes in a row continue one Omni thread, which keeps
    # the person's voice; a thread is cut after STORY_TAKE_MAX_SECONDS.
    STORY_VIDEO_MODEL: str = os.environ.get(
        "STORY_VIDEO_MODEL", os.environ.get("OMNI_MODEL_ID", "gemini-omni-1.2-flash")
    )
    # Omni on Agent Platform returns up to 40 s per extension but reads only the last
    # 30 s of its input, so a take keeps growing while it is at most
    # STORY_TAKE_CONTEXT_SECONDS long and stays within STORY_TAKE_MAX_SECONDS.
    # A one-take film is planned in takes of STORY_TAKE_CONTEXT_SECONDS, the
    # documented 30 s chain.
    STORY_TAKE_MAX_SECONDS: int = int(os.environ.get("STORY_TAKE_MAX_SECONDS", 40))
    STORY_TAKE_CONTEXT_SECONDS: int = int(
        os.environ.get("STORY_TAKE_CONTEXT_SECONDS", 30)
    )
    # Longer takes roll on: each extension overlaps the last by the context,
    # and the film crossfades between files for STORY_ROLL_CROSSFADE seconds
    # inside the overlap (the same moment in both files).
    STORY_TAKE_ROLLING_MAX_SECONDS: int = int(
        os.environ.get("STORY_TAKE_ROLLING_MAX_SECONDS", 300)
    )
    STORY_ROLL_CROSSFADE: float = float(os.environ.get("STORY_ROLL_CROSSFADE", 0.17))
    # Seamless joins (bridges, rolling takes) that still show a jump after
    # stitching are made again this many times.
    STORY_SEAM_RETRIES: int = int(os.environ.get("STORY_SEAM_RETRIES", 1))
    # A cut Omni put inside a take: make that turn again, at most this many
    # times per take in one render.
    STORY_TURN_REDOS: int = int(os.environ.get("STORY_TURN_REDOS", 1))
    # Longest scene. Past the video model's single-clip limit (15 s for Omni
    # 1.2 Flash) a scene is one clip plus extensions in the same Omni thread
    # (3 to 10 s each); Omni extends up to 30 s in all.
    STORY_MAX_SCENE_SECONDS: int = int(os.environ.get("STORY_MAX_SCENE_SECONDS", 30))
    # Small model that reads the film settings out of the idea while the user
    # types (after the free rules pass). Empty turns the live model off.
    STORY_LIVE_SETTINGS_MODEL: str = os.environ.get(
        "STORY_LIVE_SETTINGS_MODEL", "gemini-3.5-flash-lite"
    )
    STORY_SCENARIO_MODEL_ID: str = os.environ.get("STORY_SCENARIO_MODEL_ID", MODEL_ID)
    STORY_TTS_MODEL: str = os.environ.get("STORY_TTS_MODEL", "gemini-2.5-flash-tts")
    STORY_CROSSFADE_SECONDS: float = float(
        os.environ.get("STORY_CROSSFADE_SECONDS", 0.5)
    )
    # Parallel model calls per film (storyboard frames, clips).
    STORY_MAX_PARALLEL: int = int(os.environ.get("STORY_MAX_PARALLEL", 3))
    # Most reference images per clip with a set (the storyboard frame, cast
    # faces and fronts, location plate, props). Also capped by the video
    # model's max_reference_images; Omni's real cap is unconfirmed.
    STORY_MAX_CLIP_REFERENCES: int = int(os.environ.get("STORY_MAX_CLIP_REFERENCES", 6))

    image_modifiers: list[str] = field(
        default_factory=lambda: [
            "aspect_ratio",
            "content_type",
            "color_tone",
            "lighting",
            "composition",
        ],
    )


def get_config_path(rel_path: str) -> str:
    """Returns the path to a configuration file, respecting GMCS_OVERRIDE_PATH."""
    override_base = os.environ.get("GMCS_OVERRIDE_PATH")
    if override_base:
        override_path = os.path.join(override_base, rel_path)
        if os.path.exists(override_path):
            return override_path
    return rel_path


import importlib.metadata


def load_package_version() -> None:
    try:
        Default.VERSION = importlib.metadata.version(
            "genmedia-creative-studio",
        )
    except importlib.metadata.PackageNotFoundError:
        pass  # Keep default


def load_build_info() -> None:
    """Loads build information from config/build.json if it exists."""
    path = get_config_path("config/build.json")
    if os.path.exists(path):
        try:
            with open(path) as f:
                data = json.load(f)
                Default.BUILD_COMMIT = data.get("commit", "unknown")
                Default.BUILD_DATE = data.get("date", "unknown")
        except (FileNotFoundError, json.JSONDecodeError):
            pass


load_package_version()
load_build_info()

# Fail fast at startup on a misconfigured deployed env (AUTH_MODE=iap with no
# IAP_JWT_AUDIENCE). No-op in local mode.
validate_identity_config()


def get_welcome_page_config():
    """Visible nav pages, sorted by id.

    Cached: the side nav calls this on every UI event, and the file and the
    feature flags do not change while the server runs. Returns a shallow copy
    of each item dict so callers can't mutate the cache.
    """
    return [dict(item) for item in _load_welcome_page_config()]


@functools.lru_cache(maxsize=1)
def _load_welcome_page_config():
    path = get_config_path("config/navigation.json")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)

    # This will raise a validation error if the JSON is malformed
    config = NavConfig(**data)

    def is_feature_enabled(page: NavItem):
        if page.feature_flag:
            return bool(getattr(Default, page.feature_flag, False))
        if page.feature_flag_not:
            return not bool(getattr(Default, page.feature_flag_not, False))
        return True

    filtered_pages = [
        page.model_dump(exclude_none=True)
        for page in config.pages
        if is_feature_enabled(page)
    ]

    return sorted(filtered_pages, key=lambda x: x["id"])


def load_about_page_config():
    config_path = get_config_path("config/about_content.json")
    if not os.path.exists(config_path):
        return None

    try:
        with open(config_path, encoding="utf-8") as f:
            content = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None

    # The rest of the function that processes GCS URLs remains the same
    bucket_name = Default.GCS_ASSETS_BUCKET
    if not bucket_name:
        return content

    base_url = f"https://storage.googleapis.com/{bucket_name}"

    for section in content.get("sections", []):
        if section.get("image"):
            section["image"] = f"{base_url}/{section['image']}"
        if section.get("video"):
            section["video"] = f"{base_url}/{section['video']}"

    return content


ABOUT_PAGE_CONTENT = load_about_page_config()
