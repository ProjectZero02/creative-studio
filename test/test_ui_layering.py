"""Popups stay above page content: CSS stacking rules in the built studio.css."""

import pathlib
import re

CSS = pathlib.Path("assets/ui/studio.css").read_text(encoding="utf-8")


def _rule(selector_pattern: str) -> str:
    match = re.search(selector_pattern + r"[^{]*\{([^}]*)\}", CSS)
    assert match, selector_pattern
    return match.group(1)


def test_open_avatar_menu_sits_above_page_body():
    """While open, the avatar menu's wrapper must out-rank the page body (z 1)."""
    body = _rule(r"\.gm-page > :has\(user-menu\[data-open\]\)")
    z = int(re.search(r"z-index:\s*(\d+)", body).group(1))
    assert z > 1


def test_user_menu_marks_itself_open():
    js = pathlib.Path("components/user_menu/user_menu.js").read_text(encoding="utf-8")
    assert "toggleAttribute('data-open', this._open)" in js


def test_composer_sits_above_results():
    """Chip menus live inside the composer, so the composer must out-rank results."""
    body = _rule(r"html body \.gm-composer ")
    assert "position: relative" in body
    assert int(re.search(r"z-index:\s*(\d+)", body).group(1)) > 1



def test_dropdowns_open_downwards_without_scrolling_the_page():
    """Chip menus, Home's setting menus and selects never flip above their
    button, and moving focus in them never scrolls the page."""
    chip = pathlib.Path("components/composer/chip_menu.js").read_text(encoding="utf-8")
    assert "_placeVertically(menu)" in chip and "menu.style.bottom" not in chip
    assert ".scrollIntoView(" not in chip and "preventScroll: true" in chip
    home = pathlib.Path("components/home_chat/home_chat.js").read_text(encoding="utf-8")
    assert "m.up" not in home and ".scrollIntoView(" not in home
    assert "_showItem(" in home and "preventScroll: true" in home
    lang = pathlib.Path("components/lang_manager/lang_manager.js").read_text(encoding="utf-8")
    assert "mat-mdc-select-panel-above" in lang and "placeSelectBelow" in lang
    # Near the bottom of a short window the list stays on screen: never taller
    # than the window, and slid up over its button rather than past the edge.
    assert "window.innerHeight - 2 * margin" in chip and "menu.style.top" in chip
    assert "window.innerHeight - 16" in home and "this._menu.y - over" in home
    assert "window.innerHeight - 2 * margin" in lang and "window.innerHeight - margin - height" in lang


def test_phone_pages_leave_room_for_the_mic_button():
    body = _rule(r"html body:has\(\[data-gm-live\]\) \.gm-page")
    assert "padding-bottom" in body
    js = pathlib.Path("components/live_agent/live_agent.js").read_text(encoding="utf-8")
    assert "@media (max-width: 600px)" in js
    assert ".gml-launch span { display: none; }" in js
