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
"""Draw a brand's logo on a generated video (audit B5).

The same corner and size as Film Studio's render (brand_kit.logo_overlay_png):
the clip is fetched, the logo drawn on every frame with ffmpeg, and the copy
stored next to the original. A failure keeps the original clip.
"""

from __future__ import annotations

import logging
import os
import subprocess
import tempfile
import uuid

from common import brand_kit

logger = logging.getLogger(__name__)


def overlay_args(ffmpeg: str, src: str, logo_png: str, out: str) -> list[str]:
    """ffmpeg arguments: the full-frame logo PNG over the clip, sound copied."""
    return [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-i", src, "-i", logo_png,
        "-filter_complex", "[0:v][1:v]overlay=0:0:format=auto[v]",
        "-map", "[v]", "-map", "0:a?",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "copy", "-movflags", "+faststart",
        out,
    ]


def burn_logo(video_uri: str, brand: dict | None) -> str:
    """A copy of the clip with the brand's logo, or `video_uri` unchanged
    when there is no logo or anything goes wrong."""
    kit = brand_kit.clean(brand)
    if not kit["logo_uri"] or not video_uri.startswith("gs://"):
        return video_uri
    from common.storage import store_to_gcs
    from services.story_service import _ffmpeg, fetch_media, video_size

    try:
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "in.mp4")
            fetch_media(video_uri, src)
            size = video_size(src)
            if not size:
                return video_uri
            ext = os.path.splitext(kit["logo_uri"].split("?")[0])[1][:6] or ".png"
            raw = os.path.join(tmp, f"logo_src{ext}")
            fetch_media(kit["logo_uri"], raw)
            logo = brand_kit.logo_overlay_png(
                raw, size[0], size[1], os.path.join(tmp, "logo.png"),
                kit["corner"], size=kit["logo_size"],
            )
            out = os.path.join(tmp, "out.mp4")
            done = subprocess.run(
                overlay_args(_ffmpeg(), src, logo, out),
                capture_output=True, text=True, check=False, timeout=600,
            )
            if done.returncode != 0:
                logger.warning("brand_video: ffmpeg failed: %s", done.stderr[-1000:])
                return video_uri
            with open(out, "rb") as f:
                data = f.read()
        return store_to_gcs("brand_videos", f"logo_{uuid.uuid4().hex[:12]}.mp4", "video/mp4", data)
    except Exception:  # pylint: disable=broad-except
        logger.warning("brand_video: logo skipped", exc_info=True)
        return video_uri
