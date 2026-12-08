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
"""Omni videos save complete Library data (audit S2)."""

import pytest

from models.requests import APIReferenceImage, OmniVideoGenerationRequest
from services import omni_library


@pytest.fixture(autouse=True)
def no_downloads(monkeypatch):
    monkeypatch.setattr(omni_library, "first_frame", lambda uri: "gs://b/thumb.png")
    monkeypatch.setattr(omni_library, "clip_length", lambda uri: 7.5)


def _request(**kw):
    base = dict(
        prompt="a fox\n\nBrand: Acme.",
        duration_seconds=8,
        aspect_ratio="16:9",
        resolution="720p",
        omni_mode="ref2v",
        model_version_id="omni-1",
        reference_image_gcs="gs://b/first.png",
        r2v_references=[APIReferenceImage(gcs_uri="gs://b/r1.png", mime_type="image/png")],
    )
    base.update(kw)
    return OmniVideoGenerationRequest(**base)


def test_item_has_every_raw_field():
    item = omni_library.omni_media_item(
        _request(), "gs://b/out.mp4", "pat@example.com",
        model_name="gemini-omni", generation_time=41.234, prompt="a fox", mode="r2v",
    )
    for name in (
        "gcsuri", "original_prompt", "rewritten_prompt", "thumbnail_uri",
        "generation_time", "media_type", "mode", "duration",
    ):
        assert getattr(item, name) not in (None, ""), name
    assert item.gcsuri == "gs://b/out.mp4" and item.gcs_uris == ["gs://b/out.mp4"]
    assert item.prompt == item.original_prompt == "a fox"
    assert item.rewritten_prompt == "a fox\n\nBrand: Acme."
    assert item.thumbnail_uri == "gs://b/thumb.png"
    assert item.generation_time == 41.23 and item.duration == 8.0
    assert item.media_type == "video" and item.mode == "r2v"
    assert item.reference_image == "gs://b/first.png"
    assert item.r2v_reference_images == ["gs://b/r1.png"]
    assert item.status == "complete" and item.timestamp is not None


def test_video_input_clip_takes_its_real_length_and_source():
    item = omni_library.omni_media_item(
        _request(omni_mode="edit", prompt="make it night", r2v_references=None,
                 reference_video_gcs="gs://b/in.mp4"),
        "gs://b/out.mp4", "pat@example.com", model_name="m", generation_time=3,
    )
    assert item.duration == 7.5
    assert item.source_uris == ["gs://b/in.mp4"]
    assert item.rewritten_prompt is None  # nothing was added to the prompt
    assert item.mode == "edit"


def test_no_thumbnail_for_non_gcs_uris(monkeypatch):
    monkeypatch.undo()
    assert omni_library.first_frame("https://x/v.mp4") == ""
    assert omni_library.clip_length("https://x/v.mp4") is None
