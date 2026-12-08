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
"""Refuse the industry demo pages to people who aren't admins (audit A3).

The sign-in gate already refuses a page load of a demo URL; this covers
navigation inside the app, which never reaches that gate. Call it first in a
demo page: ``if refused("fashion"): return``.
"""

import mesop as me

from common import demos
from components.header import header
from components.page_scaffold import page_frame, page_scaffold


def _go_home(e: me.ClickEvent):  # pylint: disable=unused-argument
    me.navigate("/home")
    yield


def refused(page_name: str) -> bool:
    """Render a short refusal and return True when the viewer isn't an admin."""
    if demos.viewer_is_admin():
        return False
    with page_scaffold(page_name=page_name):  # pylint: disable=not-context-manager
        with page_frame():  # pylint: disable=not-context-manager
            header(
                "Demos",
                "storefront",
                description="Only admins can open the industry demos.",
                centered=True,
            )
            with me.box(style=me.Style(display="flex", justify_content="center")):
                me.button("Go home", on_click=_go_home, type="flat")
    return True
