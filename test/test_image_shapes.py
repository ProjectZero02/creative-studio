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
"""Thin image shapes work, and a missing image says why (audit M4)."""

import contextlib
from unittest.mock import MagicMock, patch

import pytest
from google.genai import types

import models.gemini as gemini
from config.gemini_image_models import GEMINI_IMAGE_MODELS, NO_SEARCH_RATIOS


@contextlib.contextmanager
def _fake_track(**_kwargs):
    yield {"billing_units": {}, "details": {}}


def _run(response, aspect: str, use_search: bool = True):
    client = MagicMock()
    client.models.generate_content.return_value = response
    with (
        patch.object(gemini.GeminiModelSetup, "init", return_value=client),
        patch.object(gemini, "store_to_gcs", return_value="gs://b/x.png"),
        patch.object(gemini, "track_model_call", _fake_track),
    ):
        result = gemini.generate_image_from_prompt_and_images(
            prompt="a lighthouse",
            images=[],
            aspect_ratio=aspect,
            gcs_folder="gemini_image_generations",
            model_name="gemini-nano-banana-2.1",
            use_search=use_search,
        )
    config = client.models.generate_content.call_args.kwargs["config"]
    return result, config


def _no_image(finish: str, text: str = ""):
    parts = [types.Part(text=text)] if text else []
    return types.GenerateContentResponse(
        candidates=[
            types.Candidate(
                content=types.Content(role="model", parts=parts),
                finish_reason=finish,
            )
        ]
    )


def _image():
    blob = types.Blob(data=b"png", mime_type="image/png")
    return types.GenerateContentResponse(
        candidates=[types.Candidate(content=types.Content(role="model", parts=[types.Part(inline_data=blob)]))]
    )


@pytest.mark.parametrize("aspect", sorted(NO_SEARCH_RATIOS))
def test_search_is_off_for_the_thinnest_shapes(aspect: str) -> None:
    _result, config = _run(_image(), aspect)
    assert not config.tools


def test_search_stays_on_for_other_shapes() -> None:
    _result, config = _run(_image(), "16:9")
    assert config.tools


def test_a_missing_image_says_why() -> None:
    (uris, *_), _config = _run(_no_image("MAX_TOKENS"), "1:1")
    assert uris == []
    assert gemini.no_image_reason().startswith("The model ran out of room")


def test_the_reason_clears_after_a_good_call() -> None:
    _run(_no_image("MAX_TOKENS"), "1:1")
    _run(_image(), "1:1")
    assert gemini.no_image_reason() == ""


@pytest.mark.parametrize(
    ("finish", "block", "start"),
    [
        ("FinishReason.MAX_TOKENS", "", "The model ran out of room"),
        ("FinishReason.IMAGE_SAFETY", "", "The model declined this prompt for safety"),
        ("", "BlockedReason.PROHIBITED_CONTENT", "The model declined this prompt for safety"),
        ("FinishReason.RECITATION", "", "The model stopped to avoid copying"),
        ("FinishReason.OTHER", "", "The model returned no image (other)"),
        ("FinishReason.STOP", "", "The model returned no image. Try"),
    ],
)
def test_reasons_in_plain_words(finish: str, block: str, start: str) -> None:
    assert gemini.no_image_message(finish, "", block).startswith(start)


def test_what_the_model_said_is_kept() -> None:
    message = gemini.no_image_message("FinishReason.STOP", "I can only draw   one cat.")
    assert message.endswith('The model said: "I can only draw one cat."')


def test_every_model_still_offers_the_thin_shapes() -> None:
    # The live probe found every shape works with search off: none is dropped.
    for model in GEMINI_IMAGE_MODELS:
        if "1:8" in model.supported_aspect_ratios:
            assert NO_SEARCH_RATIOS <= set(model.supported_aspect_ratios), model.model_name
