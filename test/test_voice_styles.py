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
"""Every voice shows its one-word style, in English and Arabic (audit M5)."""

from common import i18n
from config.gemini_tts import GEMINI_TTS_VOICE_STYLES, GEMINI_TTS_VOICES
from config.voice import voice_hint
from services import studio_options as so


def test_every_voice_has_a_style() -> None:
    assert set(GEMINI_TTS_VOICE_STYLES) == set(GEMINI_TTS_VOICES)
    assert GEMINI_TTS_VOICE_STYLES["Aoede"] == "Breezy"


def test_every_style_is_translated() -> None:
    for style in set(GEMINI_TTS_VOICE_STYLES.values()):
        assert i18n.tl("ar", f"voice.style.{style.lower()}") != style


def test_the_home_voice_list_has_the_style_as_hint() -> None:
    voice = next(f for f in so.fields("voice") if f["name"] == "voice")
    aoede = next(o for o in voice["options"] if o["value"] == "Aoede")
    assert aoede == {"value": "Aoede", "label": "Aoede", "hint": "Female · Breezy"}


def test_clear_is_a_voice_style_not_the_erase_button(monkeypatch) -> None:
    monkeypatch.setattr(i18n, "current_lang", lambda: "ar")
    assert voice_hint("Iapetus") == "ذكر · واضح"
