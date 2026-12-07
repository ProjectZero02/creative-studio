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
"""Usage and cost page (/usage).

What the signed-in person generated and what it cost, priced by
config/pricing.py from each call's billing units. Top to bottom: the period
(7 days, 30 days, all time or custom dates) and, for admins, whose usage (me,
everyone or chosen people); four totals; cost over time; then per product,
per model and (admins) per person. Data comes from common/usage.py. People
who are not admins only ever load their own events (enforced in _owners).
"""

from __future__ import annotations

import datetime
import json
import logging
from contextlib import nullcontext
from dataclasses import field

import mesop as me

from common import usage
from common.i18n import format_date, tx
from components.header import header
from components.page_scaffold import page_frame, page_scaffold
from config import pricing
from state.state import AppState

logger = logging.getLogger(__name__)

KIND_LABELS = {
    "video": "Video",
    "image": "Image",
    "music": "Music",
    "speech": "Speech",
    "text": "Gemini text",
}
# Every product (usage "feature") the app records, by name.
FEATURE_LABELS = {
    "home_chat": "Home chat",
    "live": "Live",
    "story": "Film",
    "product_360": "Product 360",
    "fashion": "Fashion",
    "interior_design": "Interior Design",
    "shop_the_look": "Shop the Look",
    "virtual_try_on": "Virtual Try-On",
    "model_catalog": "Model list check",
}
RANGES = ("7", "30", "all", "custom")


def _label(text: str, cls: str) -> None:
    """Text with a CSS class (me.text itself takes no classes)."""
    with me.box(classes=cls):
        me.text(text)


@me.stateclass
class UsageState:
    range: str = "7"  # 7 / 30 / all / custom
    start_date: str = ""  # custom range, ISO dates (inclusive)
    end_date: str = ""
    scope: str = "me"  # admins: me / everyone / people
    people: list[str] = field(default_factory=list)
    people_options: list[str] = field(default_factory=list)
    summary_json: str = ""
    alerts_json: str = ""  # admins: price book drift and unpriced models
    error: str = ""
    loading: bool = False
    loaded_for: list[str] = field(default_factory=list)


def _is_admin() -> bool:
    return me.state(AppState).user_role == "admin"


def money(value: float | None) -> str:
    if value is None:
        return tx("Unavailable")
    if value and value < 0.01:
        return "< $0.01"
    return f"${value:,.2f}"


def feature_label(key: str) -> str:
    return FEATURE_LABELS.get(key, key.replace("_", " ").replace("-", " ").title())


def period(s: UsageState) -> dict:
    """``load``/``summarize`` arguments for the chosen range."""
    if s.range in ("7", "30"):
        return {"days": int(s.range)}
    if s.range == "custom" and s.start_date and s.end_date:
        start = datetime.datetime.fromisoformat(s.start_date).replace(tzinfo=datetime.UTC)
        end = datetime.datetime.fromisoformat(s.end_date).replace(tzinfo=datetime.UTC)
        return {"start": start.timestamp(), "end": end.timestamp() + 86399}
    return {}  # all time


def _owners(s: UsageState) -> str | list[str] | None:
    """Whose events to load. Not an admin: always only your own."""
    me_email = me.state(AppState).user_email
    if not _is_admin():
        s.scope = "me"
        return me_email
    if s.scope == "everyone":
        return None
    if s.scope == "people":
        return list(s.people)
    return me_email


def _people_options(summary: dict | None) -> list[str]:
    """Admins: everyone with an account, plus anyone seen in the usage."""
    emails: set[str] = set()
    try:
        from common.user_store import get_user_store

        emails |= {u.get("email", "") for u in get_user_store().list_users()}
    except Exception:  # pylint: disable=broad-except
        logger.warning("Usage: could not list users", exc_info=True)
    if summary:
        emails |= {o["owner"] for o in summary.get("owners") or []}
    return sorted(e for e in emails if e and e != "unknown")


def _load(s: UsageState) -> None:
    try:
        owners = _owners(s)
        when = period(s)
        events = [] if owners == [] else usage.load(owners, **when)
        summary = usage.summarize(events, **when)
        s.summary_json = json.dumps(summary)
        if _is_admin():
            s.alerts_json = json.dumps(_alerts(summary))
            if owners is None:
                s.people_options = _people_options(summary)
            elif not s.people_options:  # first time: who used it in the period
                s.people_options = _people_options(usage.summarize(usage.load(None, **when), **when))
        else:
            s.alerts_json = ""
        s.error = ""
    except Exception:  # pylint: disable=broad-except
        logger.exception("Usage: could not load events")
        s.summary_json = ""
        # The details go to the log; people see a plain line.
        s.error = "Usage could not be loaded. Try again later."


def _alerts(summary: dict) -> dict:
    """What an admin should fix: book SKUs the catalog lacks or prices
    differently, and models seen in the period that still have no price
    (after re-pricing), with the products they came from."""
    drift = pricing.price_drift()
    return {
        "missing": sorted(d["sku"] for d in drift if d["issue"] == "missing"),
        "changed": [
            {"sku": d["sku"], "book": d["book"], "catalog": d["catalog"]}
            for d in drift
            if d["issue"] == "price"
        ],
        "unpriced": [
            {"model": m["model"], "features": m.get("features") or []}
            for m in sorted(summary["models"], key=lambda m: m["model"])
            if m.get("unpriced")
        ],
    }


def _alert_banner(alerts: dict) -> None:
    if not any(alerts.get(k) for k in ("missing", "changed", "unpriced")):
        return
    with me.box(classes="gm-usage-card gm-usage-alert"):
        _label("Price check", "gm-usage-title")
        if alerts.get("unpriced"):
            _label("No price for", "gm-usage-th")
            for raw in alerts["unpriced"]:
                # an older saved state holds bare model names
                row = {"model": raw, "features": []} if isinstance(raw, str) else raw
                where = ", ".join(tx(feature_label(f)) for f in row["features"])
                me.text(f"{row['model']} ({where})" if where else row["model"])
        if alerts.get("changed"):
            _label("Price changed in the catalog", "gm-usage-th")
            for row in alerts["changed"]:
                me.text(f"{row['sku']}: {row['book']:g} → {row['catalog']:g}")
        if alerts.get("missing"):
            _label("Not in the catalog (list price used)", "gm-usage-th")
            me.text(", ".join(alerts["missing"]))


def on_load(e: me.LoadEvent):  # pylint: disable=unused-argument
    s = me.state(UsageState)
    s.loading = True
    yield
    _load(s)
    s.loading = False
    yield


def on_range(e: me.ButtonToggleChangeEvent):
    s = me.state(UsageState)
    s.range = e.value if e.value in RANGES else "7"
    if s.range == "custom" and not (s.start_date and s.end_date):
        today = datetime.datetime.now(datetime.UTC).date()
        s.start_date = (today - datetime.timedelta(days=29)).isoformat()
        s.end_date = today.isoformat()
    _load(s)


def on_dates(e: me.DateRangePickerChangeEvent):
    s = me.state(UsageState)
    if not (e.start_date and e.end_date):
        return  # wait for both ends
    start, end = sorted((e.start_date, e.end_date))
    s.start_date, s.end_date = start.isoformat(), end.isoformat()
    _load(s)


def on_scope(e: me.ButtonToggleChangeEvent):
    s = me.state(UsageState)
    s.scope = e.value if e.value in ("me", "everyone", "people") else "me"
    _load(s)


def on_people(e: me.SelectSelectionChangeEvent):
    s = me.state(UsageState)
    s.people = [v for v in (e.values or []) if v]
    _load(s)


@me.page(path="/usage", title="Usage | Creative Studio", on_load=on_load)
def page():
    with page_scaffold(page_name="usage"):  # pylint: disable=not-context-manager
        usage_content()


def _stat(label: str, value: str, warn: bool = False) -> None:
    with me.box(classes="gm-usage-stat" + (" is-warn" if warn else "")):
        _label(label, "gm-usage-stat-label")
        _label(value, "gm-usage-stat-value")


def _bucket_label(key: str, bucket: str) -> str:
    try:
        day = datetime.date.fromisoformat(key)
    except ValueError:
        return key
    if bucket == "month":
        return format_date(day, "%b %Y")
    if bucket == "week":
        return tx(f"Week of {format_date(day, '%d %b')}")
    return format_date(day, "%a %d %b")


CHART_TITLES = {
    "day": "Estimated cost per day",
    "week": "Estimated cost per week",
    "month": "Estimated cost per month",
}


def _chart(points: list[dict], bucket: str, ends_today: bool) -> None:
    peak = max((d["cost"] for d in points), default=0) or 1
    with me.box(classes="gm-usage-chart", style=me.Style(height=160)):
        for d in points:
            pct = max(0.0, d["cost"] / peak)
            with me.tooltip(message=f"{_bucket_label(d['day'], bucket)}: {money(d['cost'])}"):
                with me.box(classes="gm-usage-col"):
                    me.box(
                        classes="gm-usage-bar" + (" is-zero" if not d["cost"] else ""),
                        style=me.Style(height=f"{max(2, round(pct * 140))}px"),
                    )
    with me.box(classes="gm-usage-axis"):
        me.text(_bucket_label(points[0]["day"], bucket) if points else "")
        if points:
            me.text("Today" if ends_today else _bucket_label(points[-1]["day"], bucket))


def _table(columns: tuple[str, ...], rows: list[tuple], cls: str) -> None:
    """A grid table: the first column is a name, the rest are figures."""
    numeric = [i > 0 and col != "Type" for i, col in enumerate(columns)]
    with me.box(classes=f"gm-usage-table {cls}"):
        for i, col in enumerate(columns):
            _label(col, "gm-usage-th" + (" is-num" if numeric[i] else ""))
        for row in rows:
            _label(row[0], "gm-usage-model")
            for i, cell in enumerate(row[1:], start=1):
                _label(cell, "gm-usage-td" + (" is-num" if numeric[i] else ""))


def _filters(s: UsageState) -> None:
    with me.box(classes="gm-usage-filters"):
        with me.box(classes="gm-segmented gm-filter-row"):
            me.button_toggle(
                value=s.range,
                buttons=[
                    me.ButtonToggleButton(label="Last 7 days", value="7"),
                    me.ButtonToggleButton(label="Last 30 days", value="30"),
                    me.ButtonToggleButton(label="All time", value="all"),
                    me.ButtonToggleButton(label="Custom", value="custom"),
                ],
                hide_selection_indicator=True,
                on_change=on_range,
                key="usage-range",
            )
            if s.range == "custom":
                me.date_range_picker(
                    label=tx("Dates"),
                    start_date=datetime.date.fromisoformat(s.start_date) if s.start_date else None,
                    end_date=datetime.date.fromisoformat(s.end_date) if s.end_date else None,
                    on_change=on_dates,
                    appearance="outline",
                    subscript_sizing="dynamic",
                    key="usage-dates",
                    style=me.Style(width=260),
                )
        if _is_admin():
            with me.box(classes="gm-segmented gm-filter-row"):
                me.button_toggle(
                    value=s.scope,
                    buttons=[
                        me.ButtonToggleButton(label="Me", value="me"),
                        me.ButtonToggleButton(label="Everyone", value="everyone"),
                        me.ButtonToggleButton(label="People", value="people"),
                    ],
                    hide_selection_indicator=True,
                    on_change=on_scope,
                    key="usage-scope",
                )
                if s.scope == "people":
                    me.select(
                        label=tx("People"),
                        multiple=True,
                        value=list(s.people),
                        options=[me.SelectOption(label=e, value=e) for e in s.people_options],
                        on_selection_change=on_people,
                        appearance="outline",
                        key="usage-people",
                        style=me.Style(min_width=260),
                    )


def usage_content(embedded: bool = False):
    """The Usage page body; `embedded` drops the frame and title (Settings)."""
    s = me.state(UsageState)
    try:
        summary = json.loads(s.summary_json) if s.summary_json else None
    except ValueError:
        summary = None
    frame = nullcontext() if embedded else page_frame()
    with frame:  # pylint: disable=not-context-manager
        if not embedded:
            header(
                "Usage",
                "monitoring",
                description="What you generated and an estimate of what it cost.",
            )
        with me.box(classes="gm-usage"):
            _filters(s)
            if s.error:
                me.text(s.error, style=me.Style(color=me.theme_var("error")))
            if s.loading and not summary:
                me.progress_spinner()
                return
            if s.error:
                return
            if _is_admin() and s.scope == "people" and not s.people:
                with me.box(classes="gm-usage-card"):
                    me.text("Pick one or more people.")
                return
            if not summary or not summary["total"]["calls"]:
                with me.box(classes="gm-usage-card"):
                    me.text("Nothing generated in this period yet.")
                return
            total = summary["total"]
            with me.box(classes="gm-usage-stats"):
                _stat("Estimated cost", money(total["cost"]))
                _stat("Generations", f"{total['calls']:,}")
                _stat("Failed", f"{total['failed']:,}")
                _stat("Unpriced", f"{total.get('unpriced', 0):,}", warn=bool(total.get("unpriced")))
            if s.alerts_json:
                _alert_banner(json.loads(s.alerts_json))
            bucket = summary.get("bucket", "day")
            with me.box(classes="gm-usage-card"):
                _label(CHART_TITLES.get(bucket, CHART_TITLES["day"]), "gm-usage-title")
                _chart(summary["days"], bucket, s.range != "custom" or s.end_date >= _today())
            if summary["features"]:
                with me.box(classes="gm-usage-card"):
                    _label("Per product", "gm-usage-title")
                    _table(
                        ("Product", "Calls", "Failed", "Est. cost"),
                        [
                            (tx(feature_label(r["feature"])), f"{r['calls']:,}", f"{r['failed']:,}", money(r["cost"]))
                            for r in summary["features"]
                        ],
                        "gm-usage-table-4",
                    )
            with me.box(classes="gm-usage-card"):
                _label("Per model", "gm-usage-title")
                _table(
                    ("Model", "Type", "Calls", "Failed", "Est. cost"),
                    [
                        (
                            r["model"],
                            tx(KIND_LABELS.get(r["kind"], (r["kind"] or "").title())),
                            f"{r['calls']:,}",
                            f"{r['failed']:,}",
                            money(r["cost"]),
                        )
                        for r in summary["models"]
                    ],
                    "gm-usage-table-5",
                )
            if _is_admin() and s.scope != "me" and summary["owners"]:
                with me.box(classes="gm-usage-card"):
                    _label("Per person", "gm-usage-title")
                    _table(
                        ("Person", "Calls", "Failed", "Est. cost"),
                        [
                            (r["owner"], f"{r['calls']:,}", f"{r.get('failed', 0):,}", money(r["cost"]))
                            for r in summary["owners"]
                        ],
                        "gm-usage-table-4",
                    )
            me.text(
                "Google list prices for what each call made. Not a bill: free "
                "tiers, discounts and credits are not taken off.",
                style=me.Style(font_size=12, color=me.theme_var("on-surface-variant")),
            )


def _today() -> str:
    return datetime.datetime.now(datetime.UTC).date().isoformat()
