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
"""The About page lists only real pages and today's models, in English and Arabic (audit A4)."""

import json

from common import demos

with open("config/about_content.json", encoding="utf-8") as f:
    CONTENT = json.load(f)
with open("config/navigation.json", encoding="utf-8") as f:
    NAV = {p["route"]: p for p in json.load(f)["pages"] if p.get("route")}
OVERVIEW = CONTENT["overview"]


def test_every_entry_is_a_page_in_the_menu_that_is_not_legacy():
    for section in OVERVIEW["sections"]:
        page = NAV.get(section["route"])
        assert page, section["route"]
        assert page.get("feature_flag") != "SHOW_LEGACY_PAGES", section["route"]


def test_demo_entries_are_marked_admin_only():
    for section in OVERVIEW["sections"]:
        assert bool(section.get("admin")) == (section["route"] in demos.routes()), section["route"]


def test_everything_has_arabic():
    for field in ("title", "introduction"):
        assert OVERVIEW.get(f"{field}_ar")
    for section in OVERVIEW["sections"]:
        assert section.get("title_ar") and section.get("description_ar"), section["route"]


def test_no_old_models_or_pages_are_named():
    text = json.dumps(OVERVIEW, ensure_ascii=False)
    for old in ("Imagen", "Chirp", "Retro Games", "Motion Portraits", "Vertex AI", "\u2014"):
        assert old not in text, old


def test_users_do_not_see_the_demos():
    from pages import about

    shown = {s["route"] for s in about.overview_sections(OVERVIEW, is_admin=False)}
    assert not shown & demos.routes()
    everything = {s["route"] for s in about.overview_sections(OVERVIEW, is_admin=True)}
    assert {"/fashion", "/object-rotation"} <= everything
