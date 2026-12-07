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
"""The model list keeps itself current: new models in, retired models out.

Once a day (the first request after 24 hours, in a background thread, so no
scheduler is needed) :func:`refresh` asks the project which models it can
call (``client.models.list`` with ``query_base``, in each region the app
uses) and stores the answer in Firestore (``app_settings/model_catalog``;
a JSON file under ``.local/`` in demo mode).

* **Retired:** a registry model the API no longer lists is hidden from every
  picker, but only when the listing worked and its family still shows up in
  it (so a partial listing never hides a whole family). If it was the
  default, the next model by the ranking rule takes over.
* **New, known family** (Nano Banana, Omni, Veo, Lyria, Gemini TTS): looked
  up once (a Gemini call with Google Search grounding and a JSON schema) for
  its release date, tier and list price. It copies its settings (shapes,
  sizes, lengths) from the closest model of its family and joins the
  pickers. A model much older than its family's newest is noted, not added.
* **No confirmed price:** not offered, so the Usage page stays accurate. A
  price is confirmed by the price book (config/pricing.py), or by a Cloud
  Billing catalog SKU that names the model plus the looked-up list price.
* **Unknown family:** never offered; listed on System details > Models,
  where an admin can add it to a family.

The default is worked out again after every refresh (config/model_rank.py)
and a short history of changes is kept. Any error keeps the last good list,
and with no list at all the static registry is used: a picker is never
emptied. In mock mode nothing is called.
"""

from __future__ import annotations

import copy
import dataclasses
import datetime
import json
import logging
import os
import re
import threading
import time
from collections.abc import Callable

logger = logging.getLogger(__name__)

REFRESH_SECONDS = 24 * 60 * 60
RETRY_SECONDS = 60 * 60  # after a failed refresh
LEASE_SECONDS = 15 * 60  # one instance refreshes at a time
CACHE_SECONDS = 10 * 60
OLDER_GRACE_DAYS = 90  # older than the family's newest by more: not added
HISTORY_KEEP = 20
COLLECTION = "app_settings"
DOC_ID = "model_catalog"
LOCAL_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), ".local", "model_catalog.json"
)

# Family -> (kind, pattern on the bare model id).
FAMILIES: dict[str, tuple[str, re.Pattern]] = {
    "nano-banana": (
        "image",
        re.compile(r"^gemini-(nano-banana-[\d.]+|[\d.]+-[a-z-]*image)(-preview)?$"),
    ),
    "omni": ("video", re.compile(r"^gemini-omni-")),
    "veo": ("video", re.compile(r"^veo-")),
    "lyria": ("music", re.compile(r"^lyria-")),
    "gemini-tts": ("voice", re.compile(r"^gemini-[\d.]+-[a-z-]*tts(-preview)?$")),
}
# Google media models that match no family: shown to admins, never offered.
_UNKNOWN_MEDIA = re.compile(
    r"^(gemini|imagen|chirp)-.*(image|video|music|audio|speech|tts|voice|omni)"
    r"|^(imagen|chirp)-"
)

# What one "standard unit" is per kind, for the price lookup (config/model_rank.py).
_UNITS = {
    "image": "one 1K (1024 px) output image",
    "video": "8 seconds of 720p output video with audio",
    "music": "one generated music track",
    "voice": "1,000 characters of input text turned into speech (about one minute of audio)",
}

_lock = threading.Lock()
_cache: tuple[float, dict] | None = None
_running = threading.Event()


# ------------------------------------------------------------------ helpers


def today() -> str:
    return datetime.datetime.now(datetime.UTC).date().isoformat()


def bare(model_id: str) -> str:
    """'publishers/google/models/veo-3.1-generate-001' -> 'veo-3.1-generate-001'."""
    return (model_id or "").strip().lower().rsplit("/", 1)[-1]


def key(model_id: str) -> str:
    """One name for a model and its aliases (-preview, -001, dated previews)."""
    from config.pricing import model_key

    return model_key(bare(model_id))


def family_of(model_id: str) -> str:
    """The family a model id belongs to ('' when none matches)."""
    name = bare(model_id)
    for family, (_kind, pattern) in FAMILIES.items():
        if pattern.search(name):
            return family
    return ""


def _registry_rows() -> list[tuple[str, str, str, str, str]]:
    """(kind, value, model_name, family, released) for every registry model,
    hidden ones included (Veo, Omni previews)."""
    from config.gemini_image_models import GEMINI_IMAGE_MODELS
    from config.gemini_tts import GEMINI_TTS_MODELS
    from config.lyria_models import LYRIA_MODELS
    from config.omni_models import OMNI_MODELS
    from config.veo_models import VEO_MODELS

    rows = [("image", m.model_name, m.model_name, m.family, m.released) for m in GEMINI_IMAGE_MODELS]
    rows += [("video", m.version_id, m.model_name, m.family, m.released) for m in OMNI_MODELS]
    rows += [("video", m.version_id, m.model_name, m.family, m.released) for m in VEO_MODELS]
    rows += [("music", m.model_name, m.model_name, m.family, m.released) for m in LYRIA_MODELS]
    rows += [
        ("voice", mid, mid, m.get("family", "gemini-tts"), m.get("released", ""))
        for mid, m in GEMINI_TTS_MODELS.items()
    ]
    return rows


def _empty() -> dict:
    return {
        "refreshed_at": "",
        "refreshed_ts": 0.0,
        "ok": False,
        "error": "",
        "available": [],
        "seen": {},
        "models": {},
        "manual": {},
        "defaults": {},
        "history": [],
        "refreshing_until": 0.0,
    }


# ------------------------------------------------------------------ storage


def _local() -> bool:
    try:
        from services.story_service import is_mock_mode

        return is_mock_mode()
    except Exception:  # pylint: disable=broad-except
        return True


def _doc():
    from config.default import Default
    from config.firebase_config import FirebaseClient

    db = FirebaseClient(database_id=Default().GENMEDIA_FIREBASE_DB).get_client()
    return db.collection(COLLECTION).document(DOC_ID)


def _read_store() -> dict:
    if _local():
        try:
            with open(LOCAL_PATH, encoding="utf-8") as f:
                return {**_empty(), **(json.load(f) or {})}
        except (OSError, ValueError):
            return _empty()
    snap = _doc().get()
    return {**_empty(), **((snap.to_dict() or {}) if snap.exists else {})}


def _write_store(state: dict) -> None:
    if _local():
        os.makedirs(os.path.dirname(LOCAL_PATH), exist_ok=True)
        with open(LOCAL_PATH, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=1)
    else:
        _doc().set(state)


# Swappable in tests.
read_store: Callable[[], dict] = _read_store
write_store: Callable[[dict], None] = _write_store


def load(fresh: bool = False) -> dict:
    """The stored catalog (cached for a few minutes); empty on any error."""
    global _cache
    with _lock:
        if not fresh and _cache and time.monotonic() - _cache[0] < CACHE_SECONDS:
            return _cache[1]
    try:
        state = read_store()
    except Exception:  # pylint: disable=broad-except
        logger.warning("model_catalog: read failed, using the registry", exc_info=True)
        state = _empty()
    with _lock:
        _cache = (time.monotonic(), state)
    return state


def clear_cache() -> None:
    global _cache
    with _lock:
        _cache = None


# ------------------------------------------------------------------ listing


def list_available() -> list[str]:
    """Base model ids the project can call, across the app's regions."""
    from google import genai

    from config.default import Default

    cfg = Default()
    regions = {"global", cfg.LOCATION, cfg.VEO_LOCATION, cfg.LYRIA_LOCATION}
    found: set[str] = set()
    errors = []
    for region in sorted(r for r in regions if r):
        try:
            client = genai.Client(vertexai=True, project=cfg.PROJECT_ID, location=region)
            for m in client.models.list(config={"query_base": True, "page_size": 200}):
                found.add(bare(m.name))
        except Exception as e:  # pylint: disable=broad-except
            errors.append(f"{region}: {e}")
    if not found:
        raise RuntimeError("; ".join(errors) or "the model list was empty")
    return sorted(found)


# ------------------------------------------------------------------ research

_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "released": {"type": "STRING", "description": "Release date, YYYY-MM-DD"},
        "tier": {"type": "STRING", "enum": ["budget", "standard", "premium"]},
        "display_name": {"type": "STRING"},
        "list_price_usd": {"type": "NUMBER", "description": "USD per standard unit; 0 if unknown"},
        "limits": {"type": "STRING", "description": "Main limits in one line"},
        "sources": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": ["released", "tier", "list_price_usd"],
}


def research(model_id: str, family: str, kind: str) -> dict:
    """Release date, tier, list price and limits of a new model, looked up
    with Google Search grounding (one call per model, ever)."""
    from google import genai
    from google.genai import types

    from config.default import Default

    cfg = Default()
    client = genai.Client(
        vertexai=True,
        project=cfg.PROJECT_ID,
        location=getattr(cfg, "GEMINI_LOCATION", "") or "global",
    )
    prompt = (
        f"Google model id: {model_id} (family: {family}, used for {kind}). "
        "From Google's official model and pricing pages, give: its release date; "
        "its tier within its family (budget, standard or premium); its display name; "
        f"Google's list price in USD for {_UNITS[kind]}; its main limits; and the "
        "page URLs you used. Use 0 for a price you cannot confirm."
    )
    search = [types.Tool(google_search=types.GoogleSearch())]
    started = time.time()
    try:
        response = client.models.generate_content(
            model=cfg.MODEL_ID,
            contents=prompt,
            config=types.GenerateContentConfig(
                tools=search,
                response_mime_type="application/json",
                response_schema=_SCHEMA,
                temperature=0,
            ),
        )
    except Exception:  # pylint: disable=broad-except
        # A model that cannot combine search with a schema: ask for JSON.
        response = client.models.generate_content(
            model=cfg.MODEL_ID,
            contents=prompt
            + " Reply with only a JSON object with the keys released, tier, "
            "display_name, list_price_usd, limits and sources.",
            config=types.GenerateContentConfig(tools=search, temperature=0),
        )
    _record_usage(cfg.MODEL_ID, response, time.time() - started)
    data = _json_object(response.text or "")
    sources = list(data.get("sources") or [])
    try:
        chunks = response.candidates[0].grounding_metadata.grounding_chunks or []
        sources += [c.web.uri for c in chunks if getattr(c, "web", None)]
    except (AttributeError, IndexError, TypeError):
        pass
    data["sources"] = list(dict.fromkeys(s for s in sources if s))[:8]
    return data


def _json_object(text: str) -> dict:
    """The first JSON object in a reply (fenced or not); {} when none."""
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        return {}
    try:
        value = json.loads(match.group(0))
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def _record_usage(model: str, response, seconds: float) -> None:
    """Count the lookup on the Usage page (owner "system")."""
    try:
        from common import usage

        meta = getattr(response, "usage_metadata", None)
        queries = 0
        try:
            queries = len(response.candidates[0].grounding_metadata.web_search_queries or [])
        except (AttributeError, IndexError, TypeError):
            pass
        usage.record(
            "system",
            model,
            "success",
            {
                "prompt_tokens": getattr(meta, "prompt_token_count", 0) or 0,
                "candidates_tokens": getattr(meta, "candidates_token_count", 0) or 0,
                "thoughts_tokens": getattr(meta, "thoughts_token_count", 0) or 0,
                "web_search_queries": queries,
                "seconds": round(seconds, 1),
            },
            page="system",
            feature="model_catalog",
        )
    except Exception:  # pylint: disable=broad-except
        logger.debug("model_catalog: usage not recorded", exc_info=True)


def catalog_names_model(model_id: str) -> bool:
    """True when a Cloud Billing catalog SKU names this model (it is billed)."""
    from config import pricing

    words = " ".join(re.sub(r"[^a-z0-9.]+", " ", key(model_id).replace("-", " ")).split())
    words = words.replace(".", " ")
    wanted = " ".join(words.split())
    for service in (pricing.VERTEX_SERVICE, pricing.TTS_SERVICE):
        try:
            for sku in pricing._get_catalog_skus(service):  # pylint: disable=protected-access
                if wanted in pricing._normalise(sku.get("description", "")):  # pylint: disable=protected-access
                    return True
        except Exception:  # pylint: disable=broad-except
            continue
    return False


# ------------------------------------------------------------------ refresh


def _sibling(rows: list[tuple], family: str, model_id: str) -> tuple | None:
    """The closest registry model of a family: shares the most name words,
    then has the fewest extra ones ("flash" over "flash-lite"), then newest."""
    words = set(re.split(r"[-.]", bare(model_id)))
    same = [r for r in rows if r[3] == family]
    if not same:
        return None

    def score(row: tuple) -> tuple:
        theirs = set(re.split(r"[-.]", row[2]))
        return (len(words & theirs), -len(theirs - words), row[4])

    return max(same, key=score)


def _older(released: str, rows: list[tuple], family: str) -> bool:
    newest = max((r[4] for r in rows if r[3] == family and r[4]), default="")
    if not released or not newest:
        return False
    try:
        gap = datetime.date.fromisoformat(newest) - datetime.date.fromisoformat(released[:10])
    except ValueError:
        return False
    return gap.days > OLDER_GRACE_DAYS


def refresh(
    lister: Callable[[], list[str]] | None = None,
    researcher: Callable[[str, str, str], dict] | None = None,
    priced: Callable[[str, str], float | None] | None = None,
    billed: Callable[[str], bool] | None = None,
    now: str = "",
) -> dict:
    """Read the model list, look up new models once, save, and return the
    catalog. On a listing error the last good catalog is kept."""
    from config import model_rank

    lister = lister or list_available
    researcher = researcher or research
    priced = priced or model_rank.unit_cost
    billed = billed or catalog_names_model
    now = now or today()
    state = copy.deepcopy(load(fresh=True))
    rows = _registry_rows()
    known = {key(r[2]): r for r in rows}

    try:
        available = [bare(m) for m in lister()]
        if not available:
            raise RuntimeError("the model list was empty")
    except Exception as e:  # pylint: disable=broad-except
        logger.warning("model_catalog: listing failed, keeping the last list: %s", e)
        state["error"] = str(e)[:300]
        state["failed_ts"] = time.time()
        state["refreshing_until"] = 0.0
        _save(state)
        return state

    state.update(ok=True, error="", available=available)
    state["refreshed_at"] = now
    state["refreshed_ts"] = time.time()
    for model_id in available:
        state["seen"].setdefault(key(model_id), now)

    listed_keys = {key(m) for m in available}
    for model_id in available:
        k = key(model_id)
        entry = state["models"].get(k)
        if k in known or (entry and entry.get("status") != "lookup_failed"):
            continue  # one lookup per model; a failed one is tried again
        family = state["manual"].get(model_id) or family_of(model_id)
        if not family:
            if _UNKNOWN_MEDIA.search(model_id):
                state["models"][k] = {"id": model_id, "status": "unknown", "checked": now}
            continue
        state["models"][k] = _look_up(model_id, family, rows, researcher, priced, billed, now)
    # An admin's "Add" on an unknown model: look it up now.
    for model_id, family in state["manual"].items():
        k = key(model_id)
        entry = state["models"].get(k)
        if k in listed_keys and (entry is None or entry.get("status") == "unknown"):
            state["models"][k] = _look_up(model_id, family, rows, researcher, priced, billed, now)

    _record_defaults(state, now)
    state["refreshing_until"] = 0.0
    _save(state)
    return state


def _look_up(model_id, family, rows, researcher, priced, billed, now) -> dict:
    kind = FAMILIES[family][0] if family in FAMILIES else ""
    entry = {"id": model_id, "family": family, "kind": kind, "checked": now}
    if not kind:
        return {**entry, "status": "unknown"}
    sibling = _sibling(rows, family, model_id)
    entry["based_on"] = sibling[1] if sibling else ""
    try:
        facts = researcher(model_id, family, kind) or {}
    except Exception as e:  # pylint: disable=broad-except
        logger.warning("model_catalog: lookup failed for %s: %s", model_id, e)
        return {**entry, "status": "lookup_failed", "error": str(e)[:200]}
    tier = facts.get("tier") if facts.get("tier") in ("budget", "standard", "premium") else "standard"
    released = str(facts.get("released") or now)[:10]
    entry.update(
        released=released,
        tier=tier,
        label=str(facts.get("display_name") or model_id),
        limits=str(facts.get("limits") or "")[:300],
        sources=list(facts.get("sources") or [])[:8],
    )
    if _older(released, rows, family):
        return {**entry, "status": "older"}
    book = priced(kind, model_id)
    if book:
        return {**entry, "status": "added", "unit_cost": book, "price_source": "price book"}
    looked_up = float(facts.get("list_price_usd") or 0)
    if looked_up > 0 and billed(model_id):
        return {
            **entry,
            "status": "added",
            "unit_cost": looked_up,
            "price_source": "list price, billing catalog SKU found",
        }
    return {**entry, "status": "no_price"}


def _record_defaults(state: dict, now: str) -> None:
    from config import model_rank

    for kind in model_rank.KINDS:
        models = apply(kind, model_rank.registry(kind), state=state, trigger=False)
        found = model_rank.default_for(kind, models)
        new = found.value if found else ""
        old = state["defaults"].get(kind, "")
        if new and new != old:
            if old:
                state["history"].insert(0, {"date": now, "kind": kind, "old": old, "new": new})
            state["defaults"][kind] = new
    state["history"] = state["history"][:HISTORY_KEEP]


def _save(state: dict) -> None:
    try:
        write_store(state)
    except Exception:  # pylint: disable=broad-except
        logger.warning("model_catalog: could not save", exc_info=True)
    global _cache
    with _lock:
        _cache = (time.monotonic(), state)


# ------------------------------------------------------------------ daily run


def _enabled() -> bool:
    if os.environ.get("MODEL_CATALOG_REFRESH", "on").strip().lower() in ("off", "false", "0"):
        return False
    if "PYTEST_CURRENT_TEST" in os.environ:  # never a live listing from tests
        return False
    return not _local()


def due(state: dict, at: float | None = None) -> bool:
    """True when the catalog is older than a day (and no refresh is running)."""
    at = at if at is not None else time.time()
    if float(state.get("refreshing_until") or 0) > at:
        return False
    if at - float(state.get("failed_ts") or 0) < RETRY_SECONDS and not state.get("ok"):
        return False
    return at - float(state.get("refreshed_ts") or 0) >= REFRESH_SECONDS


def maybe_refresh(state: dict | None = None) -> bool:
    """Start the daily refresh in the background when it is due."""
    if not _enabled() or _running.is_set():
        return False
    state = state if state is not None else load()
    if not due(state):
        return False
    _running.set()

    def run() -> None:
        try:
            current = load(fresh=True)
            if not due(current):
                return
            current["refreshing_until"] = time.time() + LEASE_SECONDS
            _save(current)
            refresh()
        except Exception:  # pylint: disable=broad-except
            logger.warning("model_catalog: refresh failed", exc_info=True)
        finally:
            _running.clear()

    threading.Thread(target=run, name="model-catalog", daemon=True).start()
    return True


# ------------------------------------------------------------------ the pickers


def apply(kind: str, models: list, state: dict | None = None, trigger: bool = True) -> list:
    """The registry's models for a mode with the catalog applied: retired
    ones out, new ones in (with their first-seen date). Never empty."""
    from config.model_rank import ModelInfo

    if state is None:
        state = load()
        if trigger:
            maybe_refresh(state)
    if not state.get("ok") or not state.get("available"):
        return models
    listed = {key(m) for m in state["available"]}
    covered = {family_of(m) for m in state["available"]} - {""}
    kept = [
        m
        for m in models
        if key(m.model_name) in listed or m.family not in covered
    ]
    out = kept or list(models)
    have = {key(m.model_name) for m in out}
    for k, entry in (state.get("models") or {}).items():
        if entry.get("status") != "added" or entry.get("kind") != kind or k in have:
            continue
        if k not in listed:
            continue  # added once, retired since
        value = _ensure_registered(entry)
        if not value:
            continue
        out.append(
            ModelInfo(
                kind,
                value,
                entry["id"],
                entry.get("label") or entry["id"],
                entry.get("released", ""),
                entry.get("tier", "standard"),
                entry.get("family", ""),
                entry.get("unit_cost"),
                state["seen"].get(k, ""),
            )
        )
    return out


_registered: set[str] = set()


def _ensure_registered(entry: dict) -> str:
    """Put a catalog model in its family's registry (copied from its closest
    sibling) and in the price book, so pages and job runners can use it.
    Returns the picker value ('' when it cannot be registered)."""
    model_id, family = entry["id"], entry.get("family", "")
    if model_id in _registered:
        return model_id
    try:
        value = _register(entry, model_id, family)
    except Exception:  # pylint: disable=broad-except
        logger.warning("model_catalog: could not register %s", model_id, exc_info=True)
        return ""
    if value:
        _registered.add(model_id)
        _price(entry)
    return value


def _register(entry: dict, model_id: str, family: str) -> str:
    base = entry.get("based_on", "")
    facts = {
        "released": entry.get("released", ""),
        "tier": entry.get("tier", "standard"),
        "family": family,
    }
    label = entry.get("label") or model_id
    if family == "nano-banana":
        from config.gemini_image_models import (
            GEMINI_IMAGE_MODELS,
            get_gemini_image_model_config,
        )

        src = get_gemini_image_model_config(base)
        if not src:
            return ""
        if not get_gemini_image_model_config(model_id):
            GEMINI_IMAGE_MODELS.append(
                dataclasses.replace(src, version_id=model_id, model_name=model_id, display_name=label, **facts)
            )
        return model_id
    if family == "omni":
        from config.omni_models import OMNI_MODELS, get_omni_model_config

        src = get_omni_model_config(base)
        if not src:
            return ""
        if not get_omni_model_config(model_id):
            OMNI_MODELS.append(
                dataclasses.replace(src, version_id=model_id, model_name=model_id, display_name=label, **facts)
            )
        return model_id
    if family == "veo":
        from config.veo_models import VEO_MODELS, get_veo_model_config

        src = get_veo_model_config(base)
        if not src:
            return ""
        if not get_veo_model_config(model_id):
            VEO_MODELS.append(
                dataclasses.replace(src, version_id=model_id, model_name=model_id, display_name=label, **facts)
            )
        return model_id
    if family == "lyria":
        from config.lyria_models import LYRIA_MODELS, get_lyria_model_config

        src = get_lyria_model_config(base)
        if not src:
            return ""
        if not get_lyria_model_config(model_id):
            LYRIA_MODELS.append(
                dataclasses.replace(src, version_id=model_id, model_name=model_id, display_name=label, **facts)
            )
        return model_id
    if family == "gemini-tts":
        from config.gemini_tts import GEMINI_TTS_MODELS

        src = GEMINI_TTS_MODELS.get(base)
        if not src:
            return ""
        GEMINI_TTS_MODELS.setdefault(model_id, {**src, "id": model_id, "label": label, **facts})
        return model_id
    return ""


def _price(entry: dict) -> None:
    """A looked-up price into the price book (book prices are left alone)."""
    from config import model_rank, pricing

    kind, model_id, cost = entry.get("kind"), entry["id"], entry.get("unit_cost")
    if not cost or model_rank.unit_cost(kind, model_id):
        return
    k = pricing.model_key(model_id)
    if kind == "music":
        pricing.UNIT_MODELS[k] = (pricing.Price(cost, ""), "track")
    elif kind == "image":
        pricing.TOKEN_MODELS[k] = pricing.TokenModel(
            0.0, 0.0, "", image_output=cost / 1120 * 1e6, image_tokens={"1k": 1120}
        )
    elif kind == "video" and entry.get("family") == "omni":
        per_token = cost / (model_rank.VIDEO_SECONDS * pricing.OMNI_TOKENS_PER_SECOND["720p"])
        pricing.TOKEN_MODELS[k] = pricing.TokenModel(0.0, 0.0, "", video_output=per_token * 1e6)
    elif kind == "voice":
        seconds = model_rank.VOICE_CHARACTERS / model_rank.VOICE_CHARS_PER_SECOND
        per_token = cost / (seconds * pricing.TTS_AUDIO_TOKENS_PER_SECOND)
        pricing.TOKEN_MODELS[k] = pricing.TokenModel(
            0.0, 0.0, "", audio_output=per_token * 1e6, service=pricing.TTS_SERVICE
        )


# ------------------------------------------------------------------ admin


def add_to_family(model_id: str, family: str) -> None:
    """Admin "Add": treat an unrecognised model as part of a family; it is
    looked up and offered on the next refresh (started now)."""
    if family not in FAMILIES:
        raise ValueError(f"Unknown family {family!r}")
    state = copy.deepcopy(load(fresh=True))
    state["manual"][bare(model_id)] = family
    state["refreshed_ts"] = 0.0  # due now
    state["failed_ts"] = 0.0
    _save(state)
    maybe_refresh(state)


def summary() -> dict:
    """What System details > Models shows."""
    state = load()
    by_status: dict[str, list[dict]] = {}
    for entry in (state.get("models") or {}).values():
        by_status.setdefault(entry.get("status", ""), []).append(entry)
    retired = []
    if state.get("ok"):
        listed = {key(m) for m in state.get("available") or []}
        covered = {family_of(m) for m in state.get("available") or []} - {""}
        retired = [
            r[2] for r in _registry_rows() if key(r[2]) not in listed and r[3] in covered
        ]
    return {
        "refreshed_at": state.get("refreshed_at", ""),
        "ok": bool(state.get("ok")),
        "error": state.get("error", ""),
        "enabled": _enabled(),
        "defaults": dict(state.get("defaults") or {}),
        "history": list(state.get("history") or []),
        "added": by_status.get("added", []),
        "no_price": by_status.get("no_price", []),
        "older": by_status.get("older", []),
        "unknown": by_status.get("unknown", []),
        "failed": by_status.get("lookup_failed", []),
        "retired": sorted(set(retired)),
    }
