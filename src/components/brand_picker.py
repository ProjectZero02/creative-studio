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
"""One brand picker for every asset type (audit B5).

Pages keep the choice in a ``brand_id`` string ("" for the default brand,
``brand_kit.NO_BRAND`` for none, else a brand id) and, when they generate,
add the brand with ``brand_kit.apply(prompt, resolve(owner, brand_id))``.
:func:`brand_chip` is the composer chip (Image, Video); :func:`brand_select`
is a select for form pages (Fashion, Product 360). Both draw nothing for
someone with no brands.
"""

from __future__ import annotations

import typing

import mesop as me

from common import brand_kit
from common.i18n import tx

NONE = brand_kit.NO_BRAND
resolve = brand_kit.choose


def picked_value(e) -> str:
    """The value from a chip change or a select change event."""
    value = getattr(e, "value", "")
    if isinstance(value, dict):
        value = value.get("value", "")
    if isinstance(value, list):
        value = value[0] if value else ""
    return str(value or "")


def brand_chip(
    *,
    owner: str,
    choice: str,
    on_change: typing.Callable[[me.WebEvent], typing.Any],
    key: str,
) -> None:
    """A composer chip showing the brand ("Acme" or "No brand")."""
    if not brand_kit.cached_brands(owner):
        return
    from components.studio_chips import chip_menu, chip_options

    chip_menu(
        key=key,
        label="Brand",
        icon="style",
        value=brand_kit.choice_id(owner, choice),
        options=chip_options(brand_kit.choice_options(owner)),
        on_change=on_change,
        tip="Adds the brand's colours and tone to the prompt",
    )


def brand_select(
    *,
    owner: str,
    choice: str,
    on_change: typing.Callable[[me.SelectSelectionChangeEvent], typing.Any],
    key: str,
    style: me.Style | None = None,
) -> None:
    """A select for form pages."""
    if not brand_kit.cached_brands(owner):
        return
    me.select(
        label=tx("Brand"),
        options=[
            me.SelectOption(label=tx(text), value=value)
            for value, text in brand_kit.choice_options(owner)
        ],
        value=brand_kit.choice_id(owner, choice),
        on_selection_change=on_change,
        appearance="outline",
        key=key,
        style=style,
    )
