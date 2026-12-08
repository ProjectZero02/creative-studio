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
"""The Library's Raw data tab shows the stored document, not the class."""

import datetime
import json

from common import metadata
from common.metadata import MediaItem, raw_view

STORED = {
    "user_email": "a@example.com",
    "timestamp": datetime.datetime(2026, 12, 8, tzinfo=datetime.UTC),
    "prompt": "a red kite",
    "model": "gemini-nano-banana-2.1",
    "mime_type": "image/png",
    "gcs_uris": ["gs://b/kite.png"],
    "aspect": "16:9",
    # What the old save wrote for every field the studio didn't use.
    "voice": None,
    "candidate_images": [],
    "grounding_info": '{"web_search_queries": ["kites"]}',
    # A stored field the MediaItem class has no field for.
    "story_id": "s-1",
}


def test_raw_view_is_the_stored_document():
    item = metadata._create_media_item_from_dict("doc-1", dict(STORED), keep_raw=True)
    view = raw_view(item)
    assert view["id"] == "doc-1"
    assert view["story_id"] == "s-1"  # the class would have dropped it
    # Class defaults that were never stored don't appear.
    assert "status" not in view and "enhanced_prompt_used" not in view
    # Nulls the old save wrote are left out; JSON text is shown as JSON.
    assert "voice" not in view and "candidate_images" not in view
    assert view["grounding_info"] == {"web_search_queries": ["kites"]}
    assert list(view)[:4] == ["id", "timestamp", "user_email", "model"]
    json.dumps(view, default=str)  # the dialog serialises it


def test_lists_do_not_carry_the_stored_document():
    item = metadata._create_media_item_from_dict("doc-1", dict(STORED))
    assert item.raw_data == {}
    view = raw_view(item)  # falls back to the filled class fields
    assert view["prompt"] == "a red kite" and "voice" not in view


def test_new_items_store_only_filled_fields(monkeypatch):
    saved = {}

    def fake_save(data, item_id=None, path=""):
        saved.update(data)
        return "new-id"

    monkeypatch.setattr(metadata.local_media, "enabled", lambda: True)
    monkeypatch.setattr(metadata.local_media, "save", fake_save)
    monkeypatch.setattr(
        "common.studio_history.invalidate_owner_history", lambda owner: None
    )
    metadata.add_media_item_to_firestore(
        MediaItem(user_email="a@example.com", prompt="p", mime_type="image/png")
    )
    assert "voice" not in saved and "raw_data" not in saved
    assert saved["prompt"] == "p"
