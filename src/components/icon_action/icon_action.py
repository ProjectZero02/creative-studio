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
"""<gm-icon-action>: a quiet icon button with an aria-label (audit B3)."""

import typing

import mesop as me

from common.i18n import tx


def clicked_value(e: me.WebEvent) -> str:
    value = e.value
    if isinstance(value, dict):
        value = value.get("value", "")
    return str(value or "")


@me.web_component(path="./icon_action.js")
def icon_action(
    *,
    label: str,
    on_click: typing.Callable[[me.WebEvent], typing.Any],
    value: str = "",
    icon: str = "close",
    key: str | None = None,
):
    """A round icon button; `value` comes back in the click event."""
    return me.insert_web_component(
        name="gm-icon-action",
        key=key,
        events={"clickEvent": on_click},
        properties={"icon": icon, "label": tx(label), "value": value},
    )
