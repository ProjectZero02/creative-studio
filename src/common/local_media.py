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
"""Library items in a local JSON file, for local mock runs only.

A local mock run (APP_ENV local or dev with GENMEDIA_MOCK_GENERATION or
STORY_STUDIO_MOCK on) has no Firestore, so the Library would stay empty.
common.metadata stores and reads items here instead, under the gitignored
``.local/`` folder. A deployed studio never uses this file.
"""

import datetime
import json
import os
import threading
import uuid

_LOCK = threading.Lock()
_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".local", "media.json")
_ON = ("1", "true", "yes", "on")


def enabled() -> bool:
    """True only on a local or dev run with a mock flag on."""
    if os.environ.get("APP_ENV", "").lower() not in ("local", "dev"):
        return False
    return any(
        os.environ.get(flag, "").strip().lower() in _ON
        for flag in ("GENMEDIA_MOCK_GENERATION", "STORY_STUDIO_MOCK")
    )


def _load(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(path: str, data: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, default=str)
    os.replace(tmp, path)


def save(data: dict, item_id: str | None = None, path: str = "") -> str:
    """Add an item, or merge into an existing one; returns its id."""
    path = path or _PATH
    row = {k: v for k, v in data.items() if k != "id"}
    ts = row.get("timestamp")
    if isinstance(ts, datetime.datetime):
        row["timestamp"] = ts.isoformat()
    elif not ts:
        row["timestamp"] = datetime.datetime.now(datetime.UTC).isoformat()
    with _LOCK:
        items = _load(path)
        if item_id and item_id in items:
            items[item_id] = {**items[item_id], **row}
        else:
            item_id = item_id or "local-" + uuid.uuid4().hex[:12]
            items[item_id] = row
        _write(path, items)
    return item_id


def rows(path: str = "") -> list[tuple[str, dict]]:
    """Every item as (id, data), newest first."""
    with _LOCK:
        items = _load(path or _PATH)
    return sorted(items.items(), key=lambda kv: str(kv[1].get("timestamp") or ""), reverse=True)


def get(item_id: str, path: str = "") -> dict | None:
    with _LOCK:
        row = _load(path or _PATH).get(item_id)
    return dict(row) if isinstance(row, dict) else None
