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
"""Films always reach the Library (audit S1): a failed save is shown with a
retry, a local mock run keeps Library items in a file, and the Library has
a Films filter."""

import pytest

from common import local_media
from common.error_handling import GenerationError
from services import story_jobs
from services.story_models import Scene, Story
from test_story_setup_v4 import OWNER, _FastMock, _run, jobs_env  # noqa: F401


class _Saving(_FastMock):
    def __init__(self, fail: int = 0):
        super().__init__()
        self.fail = fail
        self.saved = []

    def save_to_library(self, story, final_uri, owner):
        if self.fail:
            self.fail -= 1
            raise GenerationError("The Library is not reachable.")
        self.saved.append(final_uri)
        return story.library_id or "item-1"


def _film(store) -> Story:
    scenes = [Scene(visual="a fox", frame_uri="f0", duration=6)]
    return store.save(
        Story(owner=OWNER, approved=True, music_on=False, voice_on=False, scenes=scenes),
        OWNER,
    )


@pytest.fixture
def saving(jobs_env):
    from services import story_service

    store, _ = jobs_env
    backend = _Saving(fail=1)
    story_service.set_backend(backend)
    yield store, backend


def test_a_failed_save_is_kept_on_the_film_and_can_be_retried(saving):
    store, backend = saving
    story = _film(store)
    job = _run(story_jobs.start_video(story.id, OWNER))
    library = [t for t in job.tasks if t.kind == "library"][0]
    assert library.status == "failed"
    saved = store.get(story.id, OWNER)
    assert saved.final_uri and saved.library_id == ""
    assert "not reachable" in saved.library_error

    story_jobs.save_film_to_library(story.id, OWNER)
    saved = store.get(story.id, OWNER)
    assert saved.library_error == "" and saved.library_id == "item-1"
    assert backend.saved == [saved.final_uri]


def test_retry_needs_a_finished_film(saving):
    store, _ = saving
    story = store.save(Story(owner=OWNER), OWNER)
    with pytest.raises(GenerationError):
        story_jobs.save_film_to_library(story.id, OWNER)


def test_an_empty_item_id_is_an_error():
    from common.metadata import MediaItem
    from services import story_service

    item = MediaItem(user_email=OWNER)
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("common.metadata.add_media_item_to_firestore", lambda it: None)
        with pytest.raises(GenerationError):
            story_service.add_film_item(item)


def test_film_item_fields():
    from services.story_service import film_media_item

    story = Story(
        owner=OWNER,
        idea="A fox at dawn",
        title="Dawn",
        scenes=[
            Scene(duration=6, video_model_used="veo-x", frame_uri="gs://b/f0.png"),
            Scene(duration=4),
        ],
    )
    item = film_media_item(story, "gs://b/film.mp4", OWNER, "veo-default")
    assert item.mode == "story_studio" and item.mime_type == "video/mp4"
    assert item.gcsuri == "gs://b/film.mp4" and item.model == "veo-x"
    assert item.duration == 10.0 and item.thumbnail_uri == story.cover_uri


@pytest.fixture
def local_library(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_ENV", "local")
    monkeypatch.setenv("STORY_STUDIO_MOCK", "true")
    monkeypatch.setattr(local_media, "_PATH", str(tmp_path / "media.json"))
    monkeypatch.setattr("common.authz.get_current_user_email", lambda: OWNER, raising=False)
    yield


def test_local_store_only_on_local_mock_runs(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("GENMEDIA_MOCK_GENERATION", "true")
    assert not local_media.enabled()
    monkeypatch.setenv("APP_ENV", "local")
    assert local_media.enabled()
    monkeypatch.delenv("GENMEDIA_MOCK_GENERATION")
    monkeypatch.delenv("STORY_STUDIO_MOCK", raising=False)
    assert not local_media.enabled()


def test_mock_film_shows_under_videos_and_films(local_library):
    from common import metadata
    from services.story_service import MockStoryBackend

    story = Story(owner=OWNER, idea="A fox", title="Fox", scenes=[Scene(duration=6)])
    item_id = MockStoryBackend().save_to_library(story, "local://films/fox.mp4", OWNER)
    assert item_id.startswith("local-")
    # Saving again updates the same item.
    story.library_id = item_id
    assert MockStoryBackend().save_to_library(story, "local://films/fox2.mp4", OWNER) == item_id

    other = metadata.MediaItem(user_email=OWNER, gcsuri="gs://b/v.mp4", mime_type="video/mp4")
    metadata.add_media_item_to_firestore(other)

    def ids(filters):
        return [i.id for i in metadata.get_media_for_page(1, 20, type_filters=filters)]

    assert set(ids(["videos"])) == {item_id, other.id}
    assert ids(["films"]) == [item_id]
    assert metadata.get_media_item_by_id(item_id).gcsuri == "local://films/fox2.mp4"


def test_library_filter_matches_films():
    from common.metadata import matches_type_filters

    assert matches_type_filters("video/mp4", ["films"], "story_studio")
    assert not matches_type_filters("video/mp4", ["films"], "veo")
    assert matches_type_filters("video/mp4", ["videos", "films"], "veo")


def test_local_film_urls_play():
    from common.utils import create_display_url

    assert create_display_url("local://films/fox.mp4") == "/story-media/films/fox.mp4"
