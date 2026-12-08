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
"""Brands page (/brand): a grid of the person's brands, and an editor.

Works like the Library: the page opens on a grid of brand cards (or an
empty state), and a card or "Add brand" opens the editor full width with
Save and Cancel at the bottom. Each brand has a name, colours, tone of voice
and a logo; one is the default. Saved with common/brand_kit.py.
"""

from __future__ import annotations

import json
import logging
import uuid
from contextlib import nullcontext

import mesop as me

from common import brand_kit
from common.i18n import tx
from common.storage import store_to_gcs
from common.utils import create_display_url
from components.color_picker.color_picker import color_picker, picked_value
from components.header import header
from components.icon_action.icon_action import clicked_value, icon_action
from components.page_scaffold import page_frame, page_scaffold
from state.state import AppState

logger = logging.getLogger(__name__)

LOGO_TYPES = ["image/png", "image/webp", "image/jpeg"]
CORNER_LABELS = {
    "auto": "Auto",
    "br": "Bottom right",
    "bl": "Bottom left",
    "tr": "Top right",
    "tl": "Top left",
}
SIZE_LABELS = {"s": "Small", "m": "Medium", "l": "Large"}
NEW = "new"


def _label(text: str, cls: str) -> None:
    """Text with a CSS class (me.text itself takes no classes)."""
    with me.box(classes=cls):
        me.text(text)


@me.stateclass
class BrandState:
    brands_json: str = "[]"
    editing: str = ""  # brand id being edited, NEW, or "" (the grid)
    kit_json: str = ""  # the editor's draft
    loaded: bool = False
    saved: bool = False
    error: str = ""
    confirm_delete: str = ""
    form_key: int = 0  # re-mounts the inputs after a load
    logo_colors_json: str = "[]"  # swatches from the logo, for the picker
    website: str = ""  # "From website" on Add brand
    importing: bool = False


def _owner() -> str:
    return me.state(AppState).user_email


def _brands(s: BrandState) -> list[dict]:
    try:
        rows = json.loads(s.brands_json or "[]")
    except ValueError:
        return []
    return [brand_kit.clean_brand(r) for r in rows if isinstance(r, dict)]


def _kit(s: BrandState) -> dict:
    return brand_kit.from_json(s.kit_json)


def _set(s: BrandState, kit: dict) -> None:
    s.kit_json = json.dumps(brand_kit.clean(kit))
    s.saved = False


def _refresh(s: BrandState) -> None:
    s.brands_json = json.dumps(brand_kit.list_brands(_owner()))


def _logo_bytes(uri: str) -> bytes:
    if uri.startswith("local://"):
        from services.story_service import local_path

        with open(local_path(uri), "rb") as f:
            return f.read()
    if uri.startswith("gs://"):
        from common.storage import download_from_gcs

        return download_from_gcs(uri)
    return b""


def _swatches(uri: str, data: bytes = b"") -> str:
    """The logo's main colours as JSON, for the picker ("[]" on any failure)."""
    if not uri and not data:
        return "[]"
    try:
        return json.dumps(brand_kit.logo_colors(data or _logo_bytes(uri)))
    except Exception:  # pylint: disable=broad-except
        logger.info("Brands: could not read logo colours", exc_info=True)
        return "[]"


def _open(s: BrandState, brand_id: str) -> None:
    brand = next((b for b in _brands(s) if b["id"] == brand_id), None)
    s.editing = brand["id"] if brand else NEW
    s.kit_json = json.dumps(brand_kit.clean(brand))
    s.logo_colors_json = _swatches(brand["logo_uri"] if brand else "")
    s.saved = False
    s.error = ""
    s.confirm_delete = ""
    s.form_key += 1


def on_load(e: me.LoadEvent):  # pylint: disable=unused-argument
    s = me.state(BrandState)
    _refresh(s)
    rows = _brands(s)
    wanted = me.query_params.get("id", "") if hasattr(me, "query_params") else ""
    if wanted == NEW:
        _open(s, "")
    elif wanted and any(b["id"] == wanted for b in rows):
        _open(s, wanted)
    else:
        _close(s)
    s.loaded = True


def _close(s: BrandState) -> None:
    """Back to the grid; the draft is dropped."""
    s.editing = ""
    s.kit_json = ""
    s.error = ""
    s.confirm_delete = ""
    s.logo_colors_json = "[]"
    s.website = ""
    s.importing = False


def on_pick(e: me.ClickEvent):
    _open(me.state(BrandState), e.key.split("-", 1)[1])


def on_new(e: me.ClickEvent):  # pylint: disable=unused-argument
    _open(me.state(BrandState), "")


def on_cancel(e: me.ClickEvent):  # pylint: disable=unused-argument
    s = me.state(BrandState)
    _close(s)
    s.saved = False


def on_make_default(e: me.ClickEvent):
    s = me.state(BrandState)
    brand_kit.set_default(_owner(), s.editing)
    _refresh(s)


def on_ask_delete(e: me.ClickEvent):  # pylint: disable=unused-argument
    s = me.state(BrandState)
    s.confirm_delete = s.editing


def on_cancel_delete(e: me.ClickEvent):  # pylint: disable=unused-argument
    me.state(BrandState).confirm_delete = ""


def on_delete(e: me.ClickEvent):  # pylint: disable=unused-argument
    s = me.state(BrandState)
    brand_kit.delete_brand(_owner(), s.confirm_delete)
    _refresh(s)
    _close(s)
    s.saved = False


def on_name(e: me.InputBlurEvent):
    s = me.state(BrandState)
    _set(s, {**_kit(s), "name": e.value})


def on_tone(e: me.InputBlurEvent):
    s = me.state(BrandState)
    _set(s, {**_kit(s), "tone": e.value})


def on_color(e: me.InputBlurEvent):
    s = me.state(BrandState)
    kit = _kit(s)
    index = int(e.key.rsplit("-", 1)[-1])
    colors = list(kit["colors"])
    value = brand_kit.clean_color(e.value)
    if value and index < len(colors):
        colors[index] = value
    _set(s, {**kit, "colors": colors})


def on_pick_color(e: me.WebEvent):
    """The picker's Add: only now is the colour added (up to MAX_COLORS)."""
    s = me.state(BrandState)
    kit = _kit(s)
    value = brand_kit.clean_color(picked_value(e))
    if value and value not in kit["colors"] and len(kit["colors"]) < brand_kit.MAX_COLORS:
        _set(s, {**kit, "colors": [*kit["colors"], value]})
    s.form_key += 1


def on_remove_color(e: me.WebEvent):
    s = me.state(BrandState)
    kit = _kit(s)
    try:
        index = int(clicked_value(e))
    except ValueError:
        return
    colors = [c for i, c in enumerate(kit["colors"]) if i != index]
    _set(s, {**kit, "colors": colors})
    s.form_key += 1


def on_corner(e: me.SelectSelectionChangeEvent):
    s = me.state(BrandState)
    _set(s, {**_kit(s), "corner": e.value})


def on_logo_size(e: me.SelectSelectionChangeEvent):
    s = me.state(BrandState)
    _set(s, {**_kit(s), "logo_size": e.value})


def on_logo(e: me.UploadEvent):
    s = me.state(BrandState)
    f = e.file
    if f.mime_type not in LOGO_TYPES:
        s.error = "Use a PNG, WebP or JPEG logo."
        return
    data = f.getvalue()
    if len(data) > 5 * 1024 * 1024:
        s.error = "The logo is over 5 MB. Use a smaller file."
        return
    try:
        uri = _store_logo(data, f.mime_type)
    except Exception as exc:
        logger.exception("Brands: logo upload failed")
        s.error = f"Could not upload the logo: {str(exc)[:160]}"
        return
    s.error = ""
    _set(s, {**_kit(s), "logo_uri": uri})
    s.logo_colors_json = _swatches(uri, data)


def _store_logo(data: bytes, mime_type: str) -> str:
    """Store a logo file: a local file in demo mode, else Cloud Storage."""
    from services.story_service import get_backend, is_mock_mode

    if is_mock_mode():
        return get_backend().save_upload(data, mime_type)
    ext = {"image/png": "png", "image/webp": "webp", "image/jpeg": "jpg"}[mime_type]
    return store_to_gcs("brand_kits", f"logo_{uuid.uuid4().hex[:12]}.{ext}", mime_type, data)


def on_remove_logo(e: me.ClickEvent):  # pylint: disable=unused-argument
    s = me.state(BrandState)
    _set(s, {**_kit(s), "logo_uri": ""})
    s.logo_colors_json = "[]"


def on_website(e: me.InputBlurEvent):
    me.state(BrandState).website = e.value


def on_website_enter(e: me.InputEnterEvent):
    me.state(BrandState).website = e.value
    yield from _import_website()


def on_import(e: me.ClickEvent):  # pylint: disable=unused-argument
    yield from _import_website()


def _import_website():
    """Fill the editor from a company website (nothing is saved)."""
    from common.mock_generation import mock_enabled
    from models.brand_from_url import BrandImportError, brand_from_url

    s = me.state(BrandState)
    if not s.website.strip() or s.importing:
        return
    s.importing = True
    s.error = ""
    yield
    try:
        draft = brand_from_url(s.website, use_model=not mock_enabled())
        logo_uri = _store_logo(draft["logo_png"], "image/png") if draft["logo_png"] else ""
    except BrandImportError as exc:
        s.error = str(exc)
    except Exception:  # pylint: disable=broad-except
        logger.exception("Brands: website import failed")
        s.error = "Could not read that website. Try again."
    else:
        kit = _kit(s)
        _set(
            s,
            {
                **kit,
                "name": draft["name"] or kit["name"],
                "colors": draft["colors"] or kit["colors"],
                "tone": draft["tone"] or kit["tone"],
                "logo_uri": logo_uri or kit["logo_uri"],
            },
        )
        if logo_uri:
            s.logo_colors_json = json.dumps(draft["logo_colors"])
        s.form_key += 1
    s.importing = False
    yield


def on_save(e: me.ClickEvent):  # pylint: disable=unused-argument
    s = me.state(BrandState)
    kit = _kit(s)
    if brand_kit.is_empty(kit):
        s.error = "Add a name, a colour, a tone or a logo first."
        return
    try:
        brand = brand_kit.save_brand(
            _owner(), {**kit, "id": "" if s.editing == NEW else s.editing}
        )
    except Exception as exc:
        logger.exception("Brands: save failed")
        s.error = f"Could not save: {str(exc)[:160]}"
        return
    _refresh(s)
    _close(s)
    s.saved = bool(brand)


def _media_url(uri: str) -> str:
    if uri.startswith("local://"):
        from services.story_service import display_url

        return display_url(uri)
    return create_display_url(uri)


@me.page(path="/brand", title="Brands | Creative Studio", on_load=on_load)
def page():
    with page_scaffold(page_name="brand"):  # pylint: disable=not-context-manager
        brand_content()


def _brand_tile(brand: dict) -> None:
    with me.box(
        classes="gm-brand-tile",
        on_click=on_pick,
        key=f"brandpick-{brand['id']}",
    ):
        with me.box(classes="gm-brand-tile-logo"):
            if brand["logo_uri"]:
                me.image(src=_media_url(brand["logo_uri"]), alt="")
            else:
                me.icon("palette")
        with me.box(classes="gm-brand-tile-text"):
            _label(brand_kit.label(brand), "gm-brand-card-name")
            with me.box(classes="gm-brand-dots"):
                for c in brand["colors"]:
                    me.box(classes="gm-brand-dot", style=me.Style(background=c))
                if brand["is_default"]:
                    _label("Default", "gm-brand-default")


def _grid(s: BrandState, rows: list[dict]) -> None:
    if not rows:
        with me.box(classes="gm-empty gm-brand-empty"):
            with me.box(classes="gm-empty-icon"):
                me.icon("palette")
            _label("No brands yet", "gm-brand-empty-title")
            _label(
                "Add a logo, colours and tone to use on images, videos and films.",
                "gm-brand-hint",
            )
            with me.box(classes="gm-brand-actions"):
                me.button(
                    "Add brand", type="flat", color="primary", on_click=on_new, key="brand-new"
                )
        return
    with me.box(classes="gm-brand-bar"):
        me.button("Add brand", type="flat", color="primary", on_click=on_new, key="brand-new")
        if s.saved:
            _label("Saved.", "gm-brand-hint")
    with me.box(classes="gm-brand-grid"):
        for b in rows:
            _brand_tile(b)


def brand_content(embedded: bool = False):
    """The Brands body; `embedded` drops the frame and title (Settings)."""
    s = me.state(BrandState)
    rows = _brands(s)
    frame = nullcontext() if embedded else page_frame()
    with frame:  # pylint: disable=not-context-manager
        if not embedded:
            header(
                "Brands",
                "palette",
                description="Logos, colours and tone for images, videos, films and demos.",
            )
        if not s.loaded:
            me.progress_spinner()
            return
        with me.box(classes="gm-brand-page"):
            if s.editing:
                _editor(s, _kit(s), rows)
            else:
                _grid(s, rows)


def _editor(s: BrandState, kit: dict, rows: list[dict]) -> None:
    current = next((b for b in rows if b["id"] == s.editing), None)
    with me.box(classes="gm-brand"):
        with me.box(classes="gm-usage-card"):
            with me.box(classes="gm-brand-head"):
                _label(
                    "New brand" if current is None else brand_kit.label(current),
                    "gm-usage-title",
                )
                if current is not None:
                    with me.box(classes="gm-brand-head-actions"):
                        if not current["is_default"]:
                            me.button(
                                "Make default",
                                on_click=on_make_default,
                                key="brand-default",
                            )
                        me.button("Delete", on_click=on_ask_delete, key="brand-delete")
            if s.confirm_delete and current is not None:
                with me.box(classes="gm-brand-confirm"):
                    _label(
                        f"Delete {brand_kit.label(current)}? Films keep their copy.",
                        "gm-brand-hint",
                    )
                    me.button(
                        "Delete",
                        type="flat",
                        color="warn",
                        on_click=on_delete,
                        key="brand-delete-yes",
                    )
                    me.button(
                        "Cancel", on_click=on_cancel_delete, key="brand-delete-no"
                    )
            if current is None:
                with me.box(classes="gm-brand-web"):
                    me.input(
                        label="From website",
                        type="url",
                        value=s.website,
                        placeholder="example.com",
                        on_blur=on_website,
                        on_enter=on_website_enter,
                        appearance="outline",
                        disabled=s.importing,
                        key=f"brand-web-{s.form_key}",
                    )
                    me.button(
                        "Filling in..." if s.importing else "Fill in",
                        on_click=on_import,
                        disabled=s.importing,
                        key="brand-web-go",
                    )
                if s.importing:
                    me.progress_bar(mode="indeterminate")
            me.input(
                label="Brand name",
                value=kit["name"],
                on_blur=on_name,
                appearance="outline",
                key=f"brand-name-{s.form_key}",
                style=me.Style(width="100%"),
            )
            me.textarea(
                label="Tone of voice",
                value=kit["tone"],
                on_blur=on_tone,
                appearance="outline",
                rows=3,
                placeholder="Warm, confident and plain-spoken; no slang.",
                key=f"brand-tone-{s.form_key}",
                style=me.Style(width="100%"),
            )
        with me.box(classes="gm-usage-card"):
            _label("Colours", "gm-usage-title")
            _label(f"Up to {brand_kit.MAX_COLORS}.", "gm-brand-hint")
            with me.box(classes="gm-brand-colors"):
                for i, color in enumerate(kit["colors"]):
                    with me.box(classes="gm-brand-color"):
                        with me.box(classes="gm-brand-swatch"):
                            me.input(
                                type="color",
                                value=color,
                                on_blur=on_color,
                                appearance="outline",
                                key=f"brand-color-{s.form_key}-{i}",
                            )
                        _label(color, "gm-brand-hex")
                        icon_action(
                            label="Remove colour",
                            on_click=on_remove_color,
                            value=str(i),
                            key=f"brand-rm-{s.form_key}-{i}",
                        )
                if len(kit["colors"]) < brand_kit.MAX_COLORS:
                    color_picker(
                        on_pick=on_pick_color,
                        swatches=json.loads(s.logo_colors_json or "[]"),
                        key=f"brand-add-color-{s.form_key}",
                    )
        with me.box(classes="gm-usage-card"):
            _label("Logo", "gm-usage-title")
            _label("Drawn small in a corner of exported films.", "gm-brand-hint")
            with me.box(classes="gm-brand-logo-row"):
                if kit["logo_uri"]:
                    with me.box(classes="gm-brand-logo"):
                        me.image(src=_media_url(kit["logo_uri"]), alt=tx("Brand logo"))
                    me.button(
                        "Remove logo", on_click=on_remove_logo, key="brand-rm-logo"
                    )
                me.uploader(
                    label="Upload logo" if not kit["logo_uri"] else "Replace logo",
                    accepted_file_types=LOGO_TYPES,
                    on_upload=on_logo,
                    key="brand-logo-upload",
                )
                me.select(
                    label="Corner",
                    options=[
                        me.SelectOption(label=v, value=k)
                        for k, v in CORNER_LABELS.items()
                    ],
                    value=kit["corner"],
                    on_selection_change=on_corner,
                    appearance="outline",
                    key="brand-corner",
                )
                me.select(
                    label="Size",
                    options=[
                        me.SelectOption(label=v, value=k)
                        for k, v in SIZE_LABELS.items()
                    ],
                    value=kit["logo_size"],
                    on_selection_change=on_logo_size,
                    appearance="outline",
                    key="brand-logo-size",
                )
        if s.error:
            me.text(s.error, style=me.Style(color=me.theme_var("error")))
        line = brand_kit.prompt_line(kit)
        if line:
            with me.box(classes="gm-usage-card"):
                _label("Added to prompts", "gm-usage-title")
                _label(line, "gm-brand-hint")
        with me.box(classes="gm-brand-actions"):
            me.button(
                "Save",
                type="flat",
                color="primary",
                on_click=on_save,
                key="brand-save",
            )
            me.button("Cancel", on_click=on_cancel, key="brand-cancel")
