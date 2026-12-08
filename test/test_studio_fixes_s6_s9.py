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
"""Audit S6 to S9: Shop the look's Start over, brand kit errors, the
duration dropdown and a style change after going back."""

from types import SimpleNamespace

import pytest

import pages.story_studio as page
from common.error_handling import GenerationError
from services import story_director as sd
from services.story_models import Scene, Story
from services.story_sets import StorySet, get_set_store
from state.story_state import StoryState
from test_story_setup_v4 import OWNER, jobs_env  # noqa: F401


# ---------------------------------------------------------------- S6


def test_shop_start_over_keeps_the_catalog(monkeypatch):
    from models.shop_the_look_models import CatalogRecord
    from pages import fashion
    from state.shop_the_look_state import PageState as LookState

    ls = LookState()
    ls.models = ["m"]
    ls.catalog = ["c"]
    ls.reference_image_gcs_model = "gs://b/model.png"
    ls.look = 2
    ls.result_image_gcs_uri = "gs://b/out.png"
    ls.articles = [CatalogRecord(item_id="1", selected=True),
                   CatalogRecord(item_id="2", available_to_select=False)]
    monkeypatch.setattr(fashion.me, "state", lambda cls: ls)
    list(fashion.on_look_start_over(None))
    assert ls.reference_image_gcs_model == "" and ls.look == 0
    assert ls.result_image_gcs_uri == ""
    assert ls.models == ["m"] and ls.catalog == ["c"]
    assert not any(a.selected for a in ls.articles)
    assert all(a.available_to_select for a in ls.articles)


# ---------------------------------------------------------------- S7


@pytest.mark.parametrize("result", [[], [""]])
def test_an_empty_brand_kit_is_an_error(monkeypatch, result):
    from models import starter_pack

    monkeypatch.setattr(
        starter_pack.gemini,
        "generate_image_from_prompt_and_images",
        lambda **kw: (result, None, None, None, None),
    )
    with pytest.raises(GenerationError):
        starter_pack.generate_starter_pack_from_look("gs://b/look.png")
    with pytest.raises(GenerationError):
        starter_pack.generate_look_from_starter_pack("gs://b/kit.png", "gs://b/m.png")


def test_a_brand_kit_result_is_returned(monkeypatch):
    from models import starter_pack

    monkeypatch.setattr(
        starter_pack.gemini,
        "generate_image_from_prompt_and_images",
        lambda **kw: (["gs://b/kit.png"], None, None, None, None),
    )
    assert starter_pack.generate_starter_pack_from_look("gs://b/look.png") == "gs://b/kit.png"


# ---------------------------------------------------------------- S8


@pytest.mark.parametrize(
    ("text", "choice"),
    [("", ""), ("30s", "30s"), ("2 min", "2 min"), ("1:30", "90s"),
     ("20 seconds", "15s"), ("50s", "45s"), ("10 minutes", "3 min"), ("soon", "")],
)
def test_duration_snaps_to_a_listed_length(text, choice):
    assert sd.duration_choice(text) == choice


def test_every_choice_parses_back():
    for value, secs in sd.DURATION_CHOICES:
        assert sd.parse_duration_text(value) == secs


@pytest.fixture
def state(monkeypatch):
    st = StoryState()
    monkeypatch.setattr(page.me, "state", lambda cls: st)
    monkeypatch.setattr(page, "_owner", lambda: OWNER)
    return st


def test_duration_dropdown_sets_the_target(state):
    page.on_duration_select(SimpleNamespace(value="90s"))
    assert state.duration_text == "90s" and state.target_seconds == 90
    page.on_duration_select(SimpleNamespace(value="auto"))
    assert state.duration_text == "" and state.target_seconds == 0
    page.on_duration_blur(SimpleNamespace(value="25 seconds"))
    assert state.duration_text == "30s" and state.target_seconds == 30


# ---------------------------------------------------------------- S9


@pytest.fixture
def scenario(jobs_env, state, monkeypatch):
    store, _ = jobs_env
    started = []
    monkeypatch.setattr(
        page.story_jobs,
        "start_scenario",
        lambda sid, owner, then_frames=False: started.append(sid) or SimpleNamespace(id="j"),
    )
    for name in ("_watch", "_load_set", "_refresh_sets"):
        monkeypatch.setattr(page, name, lambda *a, **k: None)
    yield store


def _made_story(store, style: str) -> Story:
    old = get_set_store().save(StorySet(owner=OWNER, name="Clay set", style=style), OWNER)
    return store.save(
        Story(
            owner=OWNER,
            idea="A fox walks through a snowy forest at dawn.",
            style=style,
            brief="Claymation brief",
            visual_grammar="stop-motion lens, clay textures",
            set_id=old.id,
            scenes=[Scene(visual="the fox", duration=6)],
        ),
        OWNER,
    )


def _go_back(state, story):
    state.story_id = story.id
    state.idea = story.idea
    state.style = story.style
    state.create_set_id = story.set_id  # the page keeps the built set picked


def test_a_style_change_resets_brief_grammar_and_set(scenario, state):
    store = scenario
    story = _made_story(store, "claymation")
    _go_back(state, story)
    state.style = "photographic"
    list(page.on_generate_scenario(None) or [])
    saved = store.get(story.id, OWNER)
    assert saved.style == "photographic"
    assert saved.brief == "" and saved.visual_grammar == ""
    assert saved.set_id != story.set_id


def test_the_same_style_keeps_them(scenario, state):
    store = scenario
    story = _made_story(store, "claymation")
    _go_back(state, story)
    list(page.on_generate_scenario(None) or [])
    saved = store.get(story.id, OWNER)
    assert saved.brief == "Claymation brief"
    assert saved.visual_grammar == "stop-motion lens, clay textures"
    assert saved.set_id == story.set_id
