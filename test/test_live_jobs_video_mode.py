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
"""Which video mode a Home job runs in (audit C2: Animate on a picture)."""

import pytest

from services.live_jobs import LiveJob, _video_mode

PIC = "gs://bucket/pic.png"
CLIP = "gs://bucket/clip.mp4"


def _job(inputs: dict | None = None, source: str = "") -> LiveJob:
    return LiveJob(
        id="v",
        owner="mode@example.com",
        kind="video",
        handle="video 1",
        prompt="Make a video",
        params={"inputs": inputs or {}},
        source_uri=source,
    )


def test_text_only_stays_text_to_video() -> None:
    """A prompt with no picture stays text to video."""
    assert _video_mode(_job(), {}) == "t2v"


def test_text_job_with_a_picture_becomes_image_to_video() -> None:
    """A picture turns a text-to-video job into image to video."""
    assert _video_mode(_job({"first_frame": [{"uri": PIC}]}), {"mode": "t2v"}) == "i2v"
    assert _video_mode(_job(source=PIC), {}) == "i2v"


@pytest.mark.parametrize("mode", ["edit", "extend", "upscale"])
def test_saved_edit_mode_with_a_picture_and_no_video_animates_it(mode: str) -> None:
    """A saved edit mode with only a picture animates the picture."""
    job = _job({"first_frame": [{"uri": PIC}]})
    assert _video_mode(job, {"mode": mode}) == "i2v"
    assert _video_mode(_job(source=PIC), {"mode": mode}) == "i2v"


def test_edit_with_a_base_video_stays_edit() -> None:
    """Edit keeps its mode when a base video is given."""
    job = _job({"video": [{"uri": CLIP}], "first_frame": [{"uri": PIC}]})
    assert _video_mode(job, {"mode": "edit"}) == "edit"


def test_a_video_source_is_not_a_picture() -> None:
    """A video source does not count as a picture."""
    assert _video_mode(_job(source=CLIP), {"mode": "t2v"}) == "t2v"


def test_other_modes_are_kept() -> None:
    """Modes that take a picture anyway are left alone."""
    job = _job({"first_frame": [{"uri": PIC}]})
    assert _video_mode(job, {"mode": "interpolation"}) == "interpolation"
    assert _video_mode(job, {"mode": "r2v"}) == "r2v"
