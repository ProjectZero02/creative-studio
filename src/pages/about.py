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

from contextlib import nullcontext

import mesop as me

from common import demos
from components.header import header
from components.page_scaffold import page_frame, page_scaffold
from components.pill import pill
from config.default import ABOUT_PAGE_CONTENT
from state.state import AppState


def render_section(section_data: dict):
    """Render a single section with text and media."""
    with me.box(
        style=me.Style(
            display="flex",
            flex_direction="row",
            gap=24,
            align_items="center",
            margin=me.Margin(top=24, bottom=24),
            border=me.Border.all(
                me.BorderSide(
                    style="solid", width=1, color=me.theme_var("outline-variant")
                )
            ),
            padding=me.Padding.all(16),
            border_radius=12,
        )
    ):
        # Text content on the left
        with me.box(style=me.Style(flex_grow=1)):
            with me.box(
                style=me.Style(
                    display="flex",
                    flex_direction="row",
                    gap=5,
                ),
            ):
                me.text(section_data["title"], type="headline-5")
                if section_data.get("stage"):
                    pill(section_data["stage"], "stage")
            me.markdown(section_data["description"])

        # Media content on the right
        with me.box(style=me.Style(width="300px")):
            if section_data.get("image"):
                me.image(
                    src=section_data["image"],
                    style=me.Style(width="100%", border_radius=8),
                )
            elif section_data.get("video"):
                me.video(
                    src=section_data["video"],
                    style=me.Style(width="100%", border_radius=8),
                )


def _pick(item: dict, field: str, lang: str) -> str:
    """The Arabic text when the page is in Arabic and there is one."""
    return (lang == "ar" and item.get(f"{field}_ar")) or item.get(field, "")


def overview_sections(overview: dict, is_admin: bool) -> list[dict]:
    """Today's pages; the industry demos only for admins (audit A3, A4)."""
    return [s for s in overview.get("sections", []) if is_admin or not s.get("admin")]


def _open_page(e: me.ClickEvent):
    me.navigate(e.key or "/home")
    yield


def _overview_card(section: dict, lang: str):
    with me.box(
        key=section.get("route", ""),
        on_click=_open_page if section.get("route") else None,
        style=me.Style(
            cursor="pointer" if section.get("route") else "default",
            padding=me.Padding.all(16),
            border_radius=12,
            background=me.theme_var("surface-container-low"),
            border=me.Border.all(
                me.BorderSide(style="solid", width=1, color=me.theme_var("outline-variant")),
            ),
        ),
    ):
        me.text(_pick(section, "title", lang), type="subtitle-1", style=me.Style(font_weight=600))
        me.markdown(_pick(section, "description", lang))


def _overview(overview: dict, embedded: bool):
    lang = me.state(AppState).lang
    if not embedded:
        me.text(_pick(overview, "title", lang), type="headline-5")
    me.markdown(_pick(overview, "introduction", lang))
    with me.box(
        style=me.Style(
            display="grid",
            grid_template_columns="repeat(auto-fill, minmax(260px, 1fr))",
            gap=12,
            margin=me.Margin(top=16),
        ),
    ):
        for section in overview_sections(overview, demos.viewer_is_admin()):
            _overview_card(section, lang)


def about_page_content(embedded: bool = False):
    """About page; `embedded` drops the frame and title (Settings > About)."""
    frame = nullcontext() if embedded else page_frame()
    with frame:  # pylint: disable=E1129:not-context-manager
        if not embedded:
            header("About", "info")

        if ABOUT_PAGE_CONTENT and ABOUT_PAGE_CONTENT.get("overview"):
            _overview(ABOUT_PAGE_CONTENT["overview"], embedded)
        elif ABOUT_PAGE_CONTENT:
            # Render header (in Settings the section heading already says About)
            if not embedded:
                me.text(ABOUT_PAGE_CONTENT["header"]["title"], type="headline-4")
            me.markdown(ABOUT_PAGE_CONTENT["header"]["introduction"])
            if not embedded:
                me.divider()

            # Render each section
            for section in ABOUT_PAGE_CONTENT.get("sections", []):
                render_section(section)
        else:
            me.text(
                "Could not load the About page content. Please ensure 'config/about_content.json' is valid."
            )


@me.page(
    path="/about",
    title="About - Creative Studio",
)
def page():
    with page_scaffold(page_name="about"):  # pylint: disable=E1129:not-context-manager
        about_page_content()
