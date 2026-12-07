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
"""Python API for <gm-color-picker>: "Add colour" with a real picker (audit B2)."""

import typing

import mesop as me

from common.i18n import tx


def picked_value(e: me.WebEvent) -> str:
    """The colour from a pick event ('#rrggbb')."""
    value = e.value
    if isinstance(value, dict):
        value = value.get("value", "")
    return str(value or "")


@me.web_component(path="./color_picker.js")
def color_picker(
    *,
    on_pick: typing.Callable[[me.WebEvent], typing.Any],
    swatches: list[str] | None = None,
    disabled: bool = False,
    key: str | None = None,
):
    """An "Add colour" button; the colour is sent only when the person presses Add."""
    return me.insert_web_component(
        name="gm-color-picker",
        key=key,
        events={"pickEvent": on_pick},
        properties={
            "label": tx("Add colour"),
            "addLabel": tx("Add"),
            "cancelLabel": tx("Cancel"),
            "hexLabel": tx("Hex colour"),
            "pickLabel": tx("Pick from screen"),
            "logoLabel": tx("From your logo"),
            "swatches": list(swatches or []),
            "disabled": disabled,
        },
    )
