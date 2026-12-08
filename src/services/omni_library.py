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
"""The Library item of a Gemini Omni video (audit S2).

Every place that makes an Omni clip (the Omni page, its chat, Video Studio
and Home) saves it through :func:`omni_media_item`, so the Raw view shows the
same fields a Veo video has: the file, the prompts, the timing, a first-frame
thumbnail, the mode and the references.
"""

import datetime
import logging

from common.metadata import MediaItem
from config.video_studio_models import VIDEO_INPUT_MODES
from models.requests import OmniVideoGenerationRequest

logger = logging.getLogger(__name__)


def first_frame(gcs_uri: str) -> str:
    """A first-frame thumbnail of a stored clip ("" when it can't be made)."""
    if not gcs_uri.startswith("gs://"):
        return ""
    try:
        from models.video_processing import extract_and_upload_thumbnail

        return extract_and_upload_thumbnail(gcs_uri, 0.0) or ""
    except Exception:  # a missing thumbnail must not lose the clip
        logger.exception("No thumbnail for %s", gcs_uri)
        return ""


def clip_length(gcs_uri: str) -> float | None:
    """The real length of a stored clip, or None."""
    if not gcs_uri.startswith("gs://"):
        return None
    try:
        from models.video_processing import get_video_duration

        return get_video_duration(gcs_uri) or None
    except Exception:
        logger.exception("No duration for %s", gcs_uri)
        return None


def omni_media_item(
    request: OmniVideoGenerationRequest,
    gcs_uri: str,
    owner: str,
    *,
    model_name: str,
    generation_time: float,
    prompt: str = "",
    mode: str = "",
    comment: str = "",
    thumbnail: bool = True,
) -> MediaItem:
    """The Library item for an Omni clip. `prompt` is what the person typed
    (the request's prompt may carry extra lines, such as a brand)."""
    typed = prompt or request.prompt or ""
    sent = request.prompt or ""
    # A clip made from a video: its length comes from the result.
    from_video = request.omni_mode in VIDEO_INPUT_MODES
    duration = clip_length(gcs_uri) if from_video else float(request.duration_seconds)
    refs = [r.gcs_uri for r in request.r2v_references or [] if r.gcs_uri]
    return MediaItem(
        user_email=owner,
        timestamp=datetime.datetime.now(datetime.UTC),
        status="complete",
        gcsuri=gcs_uri,
        gcs_uris=[gcs_uri],
        prompt=typed,
        original_prompt=typed,
        rewritten_prompt=sent if sent and sent != typed else None,
        model=model_name,
        mime_type="video/mp4",
        media_type="video",
        mode=mode or request.omni_mode,
        aspect=request.aspect_ratio,
        resolution=request.resolution,
        duration=duration,
        generation_time=round(float(generation_time), 2),
        thumbnail_uri=first_frame(gcs_uri) if thumbnail else None,
        reference_image=request.reference_image_gcs or None,
        last_reference_image=request.last_reference_image_gcs or None,
        source_uris=[request.reference_video_gcs] if request.reference_video_gcs else [],
        r2v_reference_images=refs,
        comment=comment or f"Generated via Gemini Omni mode: {request.omni_mode}",
    )
