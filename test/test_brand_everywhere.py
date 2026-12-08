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
"""A brand on every asset type (audit B5): the choice, Home's Brand field,
the job prompts and the video logo overlay."""

import pytest

from common import brand_kit as bk

OWNER = "pat@example.com"


@pytest.fixture
def store(monkeypatch):
    monkeypatch.setattr(bk, "_store", bk.MemoryBrandStore())
    bk.forget()
    yield bk._store
    bk.forget()


def test_choice_defaults_to_the_default_brand(store):
    assert bk.choose(OWNER, "") is None  # no brands yet
    assert bk.choice_id(OWNER, "") == bk.NO_BRAND
    acme = bk.save_brand(OWNER, {"name": "Acme", "colors": ["#ff0000"]})
    zed = bk.save_brand(OWNER, {"name": "Zed"})
    assert bk.choice_id(OWNER, "") == acme["id"]  # the first brand is the default
    assert bk.choose(OWNER, "")["name"] == "Acme"
    assert bk.choose(OWNER, zed["id"])["name"] == "Zed"
    assert bk.choose(OWNER, bk.NO_BRAND) is None
    assert bk.choice_id(OWNER, "gone") == acme["id"]  # a deleted brand falls back
    assert bk.choice_options(OWNER) == [
        (bk.NO_BRAND, "No brand"), (acme["id"], "Acme"), (zed["id"], "Zed"),
    ]


def test_cache_is_dropped_on_change(store):
    acme = bk.save_brand(OWNER, {"name": "Acme"})
    assert [b["name"] for b in bk.cached_brands(OWNER)] == ["Acme"]
    zed = bk.save_brand(OWNER, {"name": "Zed"})
    assert len(bk.cached_brands(OWNER)) == 2
    bk.set_default(OWNER, zed["id"])
    assert bk.choice_id(OWNER, "") == zed["id"]
    bk.delete_brand(OWNER, acme["id"])
    assert [b["name"] for b in bk.cached_brands(OWNER)] == ["Zed"]


def test_someone_elses_brand_is_never_used(store):
    theirs = bk.save_brand("other@example.com", {"name": "Theirs"})
    mine = bk.save_brand(OWNER, {"name": "Mine"})
    assert bk.choose(OWNER, theirs["id"])["id"] == mine["id"]


def test_home_brand_field_lists_the_persons_brands(store):
    from services import studio_options as so

    acme = bk.save_brand(OWNER, {"name": "Acme"})

    def brand_field(kind):
        return next(f for f in so.fields(kind) if f["name"] == "brand")

    anon = brand_field("image")
    assert anon["default"] == bk.NO_BRAND and len(anon["options"]) == 1
    with so.for_owner(OWNER):
        for kind in ("image", "video", "film"):
            field = brand_field(kind)
            assert field["default"] == acme["id"]
            assert [o["value"] for o in field["options"]] == [bk.NO_BRAND, acme["id"]]
        assert so.clean("image", {})["brand"] == acme["id"]
        assert so.clean("image", {"brand": "none"})["brand"] == "none"
        assert so.clean("image", {"brand": "on"})["brand"] == acme["id"]  # old toggle
    assert so.clean("image", {"brand": acme["id"]})["brand"] == "none"  # no owner


def test_home_jobs_add_the_brand(store):
    from services import live_jobs
    from services.live_jobs import LiveJob

    acme = bk.save_brand(OWNER, {"name": "Acme", "tone": "bold"})
    job = LiveJob(id="v", owner=OWNER, kind="video", handle="video 1", prompt="a fox")
    assert "Brand: Acme." in live_jobs._brand_prompt(job, "a fox", {"brand": acme["id"]})
    assert live_jobs._brand_prompt(job, "a fox", {"brand": "none"}) == "a fox"
    assert live_jobs._brand_prompt(job, "", {"brand": acme["id"]}) == ""
    assert live_jobs.job_settings(job)["brand"] == acme["id"]


def test_home_film_keeps_a_copy_of_the_brand(store, monkeypatch):
    from services import live_story, story_jobs

    saved = []

    class Store:
        def save(self, story, owner):
            saved.append(story)
            return story

    monkeypatch.setattr(story_jobs, "get_store", lambda: Store())
    acme = bk.save_brand(OWNER, {"name": "Acme", "colors": ["#123456"]})
    story = live_story.create_story_record(OWNER, "A bakery at dawn")
    assert story.brand_id == acme["id"] and "#123456" in story.brand_json
    none = live_story.create_story_record(OWNER, "A bakery at dawn", brand="none")
    assert none.brand_id == "" and none.brand_json == ""


def test_rotation_video_prompt_carries_the_brand(monkeypatch):
    from models import object_rotation

    seen = {}

    def fake(**kw):
        seen.update(kw)
        return "gs://b/out.mp4"

    monkeypatch.setattr(object_rotation, "generate_workflow_reference_video", fake)
    views = {"front": "gs://b/f.png", "back": "gs://b/b.png", "left": "gs://b/l.png"}
    object_rotation.generate_rotation_video(views, "veo", brand={"name": "Acme"})
    assert "Brand: Acme." in seen["prompt"]
    object_rotation.generate_rotation_video(views, "veo")
    assert "Brand:" not in seen["prompt"]


def test_logo_overlay_args_and_skips():
    from services import brand_video

    args = brand_video.overlay_args("ffmpeg", "in.mp4", "logo.png", "out.mp4")
    assert args[0] == "ffmpeg" and args[-1] == "out.mp4"
    assert "[0:v][1:v]overlay=0:0:format=auto[v]" in args
    assert "0:a?" in args  # silent clips still work
    # No logo, or not a stored clip: the original comes back untouched.
    assert brand_video.burn_logo("gs://b/v.mp4", {"name": "Acme"}) == "gs://b/v.mp4"
    assert brand_video.burn_logo("https://x/v.mp4", {"logo_uri": "gs://b/l.png"}) == "https://x/v.mp4"
