# Copyright 2024 Google LLC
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

"""Configuration page for the application."""

import json
from dataclasses import dataclass
from typing import Callable

import mesop as me
import pandas as pd

from common.prompt_template_service import prompt_template_service
from components.header import header
from components.page_scaffold import page_frame, page_scaffold
from components.prompt_template_form_dialog.prompt_template_form_dialog import (
    prompt_template_form_dialog,
)
from config.default import Default
from state.state import AppState


# Adapted from components/tab_nav.py and pages/pixie_compositor.py
@dataclass
class Tab:
    key: str
    label: str
    icon: str | None = None


def on_tab_change(e: me.ClickEvent):
    state = me.state(PageState)
    state.active_tab = e.key
    yield


@me.component
def _tab_group(tabs: list[Tab], on_tab_click: Callable, selected_tab_key: str):
    with me.box(
        style=me.Style(
            display="flex",
            border=me.Border(
                bottom=me.BorderSide(
                    width=1, style="solid", color=me.theme_var("outline-variant"),
                ),
            ),
        ),
    ):
        for tab in tabs:
            is_selected = tab.key == selected_tab_key
            with me.box(
                key=tab.key,
                on_click=on_tab_click,
                style=_make_tab_style(is_selected),
            ):
                if tab.icon:
                    me.icon(tab.icon)
                me.text(tab.label)


def _make_tab_style(selected: bool) -> me.Style:
    style = me.Style(
        align_items="center",
        color=me.theme_var("on-surface"),
        display="flex",
        cursor="pointer",
        flex_grow=1,
        justify_content="center",
        line_height=1,
        font_size=14,
        font_weight="medium",
        padding=me.Padding.all(16),
        text_align="center",
        gap=5,
    )
    if selected:
        style.background = me.theme_var("surface-container")
        style.border = me.Border(
            bottom=me.BorderSide(width=2, style="solid", color=me.theme_var("primary")),
        )
        style.cursor = "default"
    return style


@me.stateclass
class PageState:
    templates_json: str = "[]"
    is_loading: bool = False
    active_tab: str = "details"
    show_template_dialog: bool = False
    selected_template_key: str | None = None
    # Models tab: the family picked for each unrecognised model (id -> family).
    add_family_json: str = "{}"
    models_note: str = ""


def on_load(e: me.LoadEvent):
    """Loads all prompt templates on page load."""
    state = me.state(PageState)
    state.is_loading = True
    yield

    import json

    all_templates = prompt_template_service.load_all_templates()
    templates = sorted(
        [t.model_dump() for t in all_templates],
        key=lambda x: (x["category"], x["label"]),
    )
    state.templates_json = json.dumps(templates, default=str)
    state.is_loading = False
    yield


def on_row_click(e: me.ClickEvent):
    state = me.state(PageState)
    # The key of the box is the template key
    state.selected_template_key = e.key
    state.show_template_dialog = True
    yield


def on_close_dialog(e: me.ClickEvent):
    state = me.state(PageState)
    state.show_template_dialog = False
    state.selected_template_key = None
    yield


def on_update_template(template_id: str, updates: dict):
    state = me.state(PageState)
    try:
        prompt_template_service.update_template(template_id, updates)
        import json

        # Reload all templates to reflect the change
        all_templates = prompt_template_service.load_all_templates()
        templates = sorted(
            [t.model_dump() for t in all_templates],
            key=lambda x: (x["category"], x["label"]),
        )
        state.templates_json = json.dumps(templates, default=str)
        # Close the dialog
        state.show_template_dialog = False
        state.selected_template_key = None
    except Exception as e:
        print(f"Error updating template: {e}")
        # Optionally, show an error dialog
    yield


@me.page(path="/config", title="Configuration", on_load=on_load)
def page():
    """Renders the configuration page."""
    state = me.state(PageState)
    app_state = me.state(AppState)

    import json

    templates = json.loads(state.templates_json) if state.templates_json else []

    # Find the template to display at render time
    selected_template = None
    if state.selected_template_key:
        selected_template = next(
            (t for t in templates if t["key"] == state.selected_template_key),
            None,
        )

    with page_scaffold(page_name="config"):
        with page_frame():
            header("Configuration", icon="settings")

            tabs = [
                Tab(key="details", label="Config Details", icon="list_alt"),
                Tab(key="templates", label="Prompt Templates", icon="pattern"),
                Tab(key="models", label="Model list", icon="model_training"),
            ]
            _tab_group(
                tabs=tabs,
                on_tab_click=on_tab_change,
                selected_tab_key=state.active_tab,
            )

            if state.active_tab == "details":
                _render_config_details_tab(app_state=app_state)
            elif state.active_tab == "templates":
                _render_prompt_templates_list(app_state=app_state)
            elif state.active_tab == "models":
                _render_models_tab()

            # Conditionally render the dialog, passing the derived template dict
            if state.show_template_dialog and selected_template:
                is_editable = selected_template["attribution"] == app_state.user_email
                prompt_template_form_dialog(
                    template=selected_template,
                    # Use the new mode parameter instead of is_editable
                    mode="edit" if is_editable else "view",
                    is_open=state.show_template_dialog,
                    on_close=on_close_dialog,
                    on_update=on_update_template,
                    on_save=None,  # Not used on this page
                )


def get_config_table(app_state: AppState):
    """Construct a table of the Defaults, including optional new attributes"""
    config_data = {
        "Config": [
            "Username",
            "Gemini Enterprise Agent Platform enabled",
            "Project ID",
            "Location",
            "Default Model ID",
            "Media bucket",
            "Firestore DB / Collection",
            "Veo Project ID",
            "Veo Model ID",
            "Veo Experimental Model ID",
            "Use Media Proxy",
        ],
        "Value": [
            app_state.user_email if app_state.user_email else "Anonymous",
            str(Default.INIT_VERTEX),
            Default.PROJECT_ID,
            Default.LOCATION,
            Default.MODEL_ID,
            f"gs://{Default.GENMEDIA_BUCKET}" if Default.GENMEDIA_BUCKET else "Not Set",
            f"{Default.GENMEDIA_FIREBASE_DB} / {Default.GENMEDIA_COLLECTION_NAME}"
            if Default.GENMEDIA_FIREBASE_DB and Default.GENMEDIA_COLLECTION_NAME
            else "Not Set",
            Default.VEO_PROJECT_ID,
            Default.VEO_MODEL_ID,
            Default.VEO_EXP_MODEL_ID,
            str(Default.USE_MEDIA_PROXY),
        ],
    }

    if hasattr(Default, "LYRIA_PROJECT_ID"):
        lyria_project_id_val = getattr(Default, "LYRIA_PROJECT_ID")
        if lyria_project_id_val is not None and lyria_project_id_val != "":
            config_data["Config"].append("Lyria Project ID")
            config_data["Value"].append(lyria_project_id_val)
        config_data["Config"].append("Lyria Model Version")
        config_data["Value"].append(Default.LYRIA_MODEL_VERSION)

    if hasattr(Default, "GEMINI_WRITERS_WORKSHOP_MODELS"):
        config_data["Config"].append("Writers Workshop Models")
        config_data["Value"].append(", ".join(Default.GEMINI_WRITERS_WORKSHOP_MODELS))
        config_data["Config"].append("Writers Workshop Default Model")
        config_data["Value"].append(Default.GEMINI_WRITERS_WORKSHOP_MODEL_ID)

    if hasattr(Default, "GEMINI_STORYBOARDER_NARRATIVE_MODELS"):
        config_data["Config"].append("Storyboarder Narrative Models")
        config_data["Value"].append(
            ", ".join(Default.GEMINI_STORYBOARDER_NARRATIVE_MODELS)
        )
        config_data["Config"].append("Storyboarder Narrative Default Model")
        config_data["Value"].append(Default.GEMINI_STORYBOARDER_NARRATIVE_MODEL_ID)

    if hasattr(Default, "GEMINI_CRITIQUE_MODEL_ID"):
        config_data["Config"].append("Critique Model ID")
        config_data["Value"].append(Default.GEMINI_CRITIQUE_MODEL_ID)
        config_data["Config"].append("Critique Location")
        config_data["Value"].append(Default.GEMINI_CRITIQUE_LOCATION)

    if hasattr(Default, "CHARACTER_CONSISTENCY_GEMINI_MODEL"):
        config_data["Config"].append("Character Consistency Gemini Model")
        config_data["Value"].append(Default.CHARACTER_CONSISTENCY_GEMINI_MODEL)
        config_data["Config"].append("Character Consistency Gemini Location")
        config_data["Value"].append(Default.CHARACTER_CONSISTENCY_GEMINI_LOCATION)

    config_data["Config"].append("Application Version")
    config_data["Value"].append(f"{Default.VERSION} {Default.APP_ENV}")

    if Default.BUILD_COMMIT:
        config_data["Config"].append("Git Commit")
        config_data["Value"].append(Default.BUILD_COMMIT)

    if Default.BUILD_DATE:
        config_data["Config"].append("Build Date")
        config_data["Value"].append(Default.BUILD_DATE)

    df = pd.DataFrame(data=config_data)
    return df


@me.component
def _render_config_details_tab(app_state: AppState):
    with me.box(style=me.Style(padding=me.Padding(top=24, left=24, right=24))):
        me.table(
            get_config_table(app_state=app_state),
            header=me.TableHeader(sticky=True),
            columns={
                "Config": me.TableColumn(sticky=True),
                "Value": me.TableColumn(sticky=True),
            },
        )


@me.component
def _render_prompt_templates_list(app_state: AppState):
    """Renders the list of prompt templates."""
    state = me.state(PageState)

    if state.is_loading:
        me.progress_spinner()
        return

    with me.box(style=me.Style(padding=me.Padding(top=24, left=24, right=24))):
        me.text("Prompt Templates", type="headline-5")
        with me.box(style=me.Style(margin=me.Margin(top=16))):
            # Header Row
            with me.box(
                style=me.Style(
                    display="grid",
                    grid_template_columns="2fr 2fr 1fr 1fr 2fr 1fr",
                    gap=16,
                    padding=me.Padding(bottom=8),
                    border=me.Border(
                        bottom=me.BorderSide(
                            width=1, style="solid", color=me.theme_var("outline"),
                        ),
                    ),
                ),
            ):
                me.text("Label", style=me.Style(font_weight="bold"))
                me.text("Key", style=me.Style(font_weight="bold"))
                me.text("Category", style=me.Style(font_weight="bold"))
                me.text("Type", style=me.Style(font_weight="bold"))
                me.text("Attribution", style=me.Style(font_weight="bold"))
                me.text("Actions", style=me.Style(font_weight="bold"))

            import json

            templates = json.loads(state.templates_json) if state.templates_json else []

            # Data Rows
            for template in templates:
                with me.box(
                    key=template["key"],
                    on_click=on_row_click,
                    style=me.Style(
                        display="grid",
                        grid_template_columns="2fr 2fr 1fr 1fr 2fr 1fr",
                        gap=16,
                        padding=me.Padding(top=8, bottom=8),
                        border=me.Border(
                            bottom=me.BorderSide(
                                width=1,
                                style="solid",
                                color=me.theme_var("outline-variant"),
                            ),
                        ),
                        align_items="center",
                        cursor="pointer",
                    ),
                ):
                    me.text(template["label"])
                    me.text(template["key"])
                    me.text(template["category"])
                    me.text(template["template_type"])
                    me.text(template["attribution"])
                    with me.content_button(
                        type="icon",
                        disabled=template["is_default"],
                        # on_click=... # To be implemented later
                    ):
                        me.icon("delete")


# ---------------------------------------------------------------- models tab
#
# The daily model list (services/model_catalog.py, audit M2): when it last ran,
# each mode's default and its history, new models (added or not), retired
# ones, and unrecognised models an admin can add to a family.

_KIND_NAMES = {"image": "Image", "video": "Video", "music": "Music", "voice": "Voice"}
_FAMILY_NAMES = {
    "nano-banana": "Nano Banana (image)",
    "omni": "Gemini Omni (video)",
    "veo": "Veo (video)",
    "lyria": "Lyria (music)",
    "gemini-tts": "Gemini TTS (voice)",
}


def _muted(text: str) -> None:
    me.text(text, style=me.Style(color=me.theme_var("on-surface-variant"), font_size=13))


def _heading(text: str) -> None:
    me.text(text, style=me.Style(font_weight=600, font_size=15, margin=me.Margin(top=20, bottom=6)))


def _model_row(entry: dict, extra: str = "") -> None:
    bits = [entry.get("tier", ""), entry.get("released", ""), extra]
    with me.box(style=me.Style(display="flex", flex_direction="column", gap=2, padding=me.Padding.symmetric(vertical=6))):
        me.text(entry.get("label") or entry.get("id", ""), style=me.Style(font_weight=500))
        _muted(" · ".join(b for b in [entry.get("id", "")] + bits if b))
        for url in (entry.get("sources") or [])[:3]:
            me.link(text=url, url=url, open_in_new_tab=True, style=me.Style(font_size=12))


def _render_models_tab() -> None:
    from services import model_catalog
    from services.studio_options import model_choices

    state = me.state(PageState)
    info = model_catalog.summary()
    picks = json.loads(state.add_family_json or "{}")
    with me.box(style=me.Style(padding=me.Padding(top=24, left=24, right=24, bottom=40), max_width=880)):
        if info["refreshed_at"]:
            _muted(f"Model list checked on {info['refreshed_at']}. It is checked once a day.")
        elif info["enabled"]:
            _muted("The model list has not been checked yet. It is checked once a day.")
        else:
            _muted("The daily model check is off here (demo mode or MODEL_CATALOG_REFRESH=off).")
        if info["error"]:
            _muted(f"Last check failed: {info['error']}")
        if state.models_note:
            _muted(state.models_note)

        _heading("Defaults")
        for kind, name in _KIND_NAMES.items():
            _models, default = model_choices(kind)
            with me.box(style=me.Style(display="flex", gap=8)):
                me.text(name, style=me.Style(font_weight=500, min_width=60))
                me.text(default.label if default else "-")
        for item in info["history"][:5]:
            _muted(f"{item['date']} · {_KIND_NAMES.get(item['kind'], item['kind'])}: {item['old']} → {item['new']}")

        if info["added"]:
            _heading("New models offered")
            for entry in info["added"]:
                _model_row(entry, entry.get("price_source", ""))
        rest = [(e, "no confirmed price") for e in info["no_price"]]
        rest += [(e, "much older than its family") for e in info["older"]]
        rest += [(e, "lookup failed, tried again tomorrow") for e in info["failed"]]
        if rest:
            _heading("New models not offered")
            for entry, why in rest:
                _model_row(entry, why)
        if info["retired"]:
            _heading("Retired (hidden from the pickers)")
            for model_id in info["retired"]:
                _muted(model_id)
        if info["unknown"]:
            _heading("Not recognised")
            _muted("Pick a family to offer one; it is looked up and priced first.")
            for entry in info["unknown"]:
                model_id = entry.get("id", "")
                with me.box(style=me.Style(display="flex", align_items="center", gap=12, padding=me.Padding.symmetric(vertical=4))):
                    me.text(model_id, style=me.Style(flex_grow=1))
                    me.select(
                        label="Family",
                        key=f"family-{model_id}",
                        value=picks.get(model_id, ""),
                        options=[me.SelectOption(label=v, value=k) for k, v in _FAMILY_NAMES.items()],
                        on_selection_change=on_pick_family,
                        appearance="outline",
                        style=me.Style(width=220),
                    )
                    me.button("Add", key=f"add-{model_id}", on_click=on_add_model, type="stroked", disabled=not picks.get(model_id))


def on_pick_family(e: me.SelectSelectionChangeEvent):
    state = me.state(PageState)
    picks = json.loads(state.add_family_json or "{}")
    picks[e.key.removeprefix("family-")] = e.value
    state.add_family_json = json.dumps(picks)
    yield


def on_add_model(e: me.ClickEvent):
    """Admins only: offer an unrecognised model as part of a family."""
    from pages.settings import _is_admin
    from services import model_catalog

    state = me.state(PageState)
    if not _is_admin():
        state.models_note = "Only admins can add models."
        yield
        return
    model_id = e.key.removeprefix("add-")
    family = json.loads(state.add_family_json or "{}").get(model_id, "")
    try:
        model_catalog.add_to_family(model_id, family)
        state.models_note = f"{model_id} will be looked up and priced, then offered."
    except ValueError as err:
        state.models_note = str(err)
    yield

