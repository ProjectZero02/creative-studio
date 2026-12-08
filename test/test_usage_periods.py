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
"""Usage over any period, for chosen people, with every call priced (audit U1 to U3)."""

import datetime

import pytest

from common import usage
from config import (
    gemini_image_models,
    gemini_tts,
    lyria_models,
    omni_models,
    pricing,
    veo_models,
)

DAY = 86400
NOW = datetime.datetime(2026, 12, 7, 12, tzinfo=datetime.UTC).timestamp()


class _Doc:
    def __init__(self, d):
        self._d = d

    def to_dict(self):
        return self._d


class _Query:
    """Firestore enough for load(): where at >= / <=, order_by, pages."""

    def __init__(self, rows, log, lo=None, hi=None, after=None, n=None):
        self.rows, self.log, self.lo, self.hi, self.after, self.n = rows, log, lo, hi, after, n

    def _with(self, **kw):
        args = {"lo": self.lo, "hi": self.hi, "after": self.after, "n": self.n, **kw}
        return _Query(self.rows, self.log, **args)

    def where(self, field, op, value):
        self.log.append((field, op))
        return self._with(**({"lo": value} if op == ">=" else {"hi": value}))

    def order_by(self, _field):
        return self

    def start_after(self, doc):
        return self._with(after=doc.to_dict()["at"])

    def limit(self, n):
        return self._with(n=n)

    def stream(self):
        rows = sorted(self.rows, key=lambda r: r["at"])
        rows = [
            r
            for r in rows
            if (self.lo is None or r["at"] >= self.lo)
            and (self.hi is None or r["at"] <= self.hi)
            and (self.after is None or r["at"] > self.after)
        ]
        return [_Doc(r) for r in rows[: self.n]]


@pytest.fixture
def rows(monkeypatch):
    data = [
        {"owner": "a@x", "at": NOW - 1 * DAY},
        {"owner": "b@x", "at": NOW - 2 * DAY},
        {"owner": "c@x", "at": NOW - 3 * DAY},
        {"owner": "a@x", "at": NOW - 200 * DAY},
    ]
    log: list = []

    class DB:
        def collection(self, _name):
            return _Query(data, log)

    monkeypatch.setattr(usage, "_db", lambda: DB())
    return log


def test_all_time_has_no_time_bound(rows) -> None:
    assert len(usage.load(None)) == 4
    assert rows == []


def test_a_custom_range_bounds_both_ends(rows) -> None:
    got = usage.load(None, start=NOW - 2.5 * DAY, end=NOW - 1.5 * DAY)
    assert [r["owner"] for r in got] == ["b@x"]
    assert ("at", ">=") in rows and ("at", "<=") in rows


def test_chosen_people_only(rows) -> None:
    got = usage.load(["a@x", "c@x"])
    assert sorted(r["owner"] for r in got) == ["a@x", "a@x", "c@x"]
    assert usage.load([]) == []


def _event(day_offset: int, cost=0.1, **extra) -> dict:
    at = NOW - day_offset * DAY
    return {
        "owner": "a@x",
        "model": "gemini-3.1-flash-image",
        "status": "success",
        "cost": cost,
        "at": at,
        "day": datetime.datetime.fromtimestamp(at, datetime.UTC).date().isoformat(),
        **extra,
    }


def test_a_custom_range_lists_every_day_in_it() -> None:
    start = datetime.datetime(2026, 12, 1, tzinfo=datetime.UTC).timestamp()
    end = datetime.datetime(2026, 12, 3, 23, 59, tzinfo=datetime.UTC).timestamp()
    out = usage.summarize([_event(5)], now=NOW, start=start, end=end)
    assert out["bucket"] == "day"
    assert [d["day"] for d in out["days"]] == ["2026-12-01", "2026-12-02", "2026-12-03"]
    assert out["days"][1]["cost"] == pytest.approx(0.1)


def test_all_time_starts_at_the_first_event_and_goes_by_week_then_month() -> None:
    weekly = usage.summarize([_event(1), _event(200)], now=NOW)
    assert weekly["bucket"] == "week"
    assert weekly["days"][0]["day"] <= _event(200)["day"]
    assert sum(d["cost"] for d in weekly["days"]) == pytest.approx(0.2)
    monthly = usage.summarize([_event(1), _event(800)], now=NOW)
    assert monthly["bucket"] == "month"
    assert all(d["day"].endswith("-01") for d in monthly["days"])


def test_an_event_stored_without_a_price_is_priced_again() -> None:
    old = _event(1, cost=None, pricing_status="unavailable", billing_units={"image_size": "1K", "sample_count": 1})
    out = usage.summarize([old], days=7, now=NOW)
    assert out["total"]["unpriced"] == 0
    assert out["total"]["cost"] == pytest.approx(pricing.image_cost("gemini-3.1-flash-image", "1k", fetch=False))


def test_a_real_gap_names_the_product_it_came_from() -> None:
    odd = _event(1, cost=None, model="no-such-model", feature="home_chat")
    out = usage.summarize([odd], days=7, now=NOW)
    assert out["total"]["unpriced"] == 1
    assert out["models"][0]["features"] == ["home_chat"]


def test_failed_calls_are_counted_per_person() -> None:
    out = usage.summarize([_event(1, status="failure")], days=7, now=NOW)
    assert out["owners"][0]["failed"] == 1


def test_every_registry_model_has_a_price() -> None:
    """A new model can't slip into a picker unpriced (audit U3)."""
    from config.default import Default

    cfg = Default()
    ids = {m.model_name for m in gemini_image_models.GEMINI_IMAGE_MODELS}
    ids |= {m.model_name for m in omni_models.OMNI_MODELS}
    ids |= {m.model_name for m in veo_models.VEO_MODELS}
    ids |= {m.model_name for m in lyria_models.LYRIA_MODELS}
    ids |= set(gemini_tts.GEMINI_TTS_MODELS)
    ids |= {cfg.MODEL_ID, cfg.VTO_MODEL_ID} - {""}
    units = {  # a bit of every billing unit, as in test_usage_price_coverage
        "video_seconds_generated": 1,
        "prompt_tokens": 1000,
        "candidates_tokens": 1000,
        "sample_count": 1,
        "images_generated": 1,
        "characters_synthesized": 100,
        "audio_seconds": 1,
    }
    missing = sorted(m for m in ids if not pricing.estimate_details(m, units, fetch=False)[0])
    assert not missing, missing
