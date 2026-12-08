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

"""Consolidated configuration for Gemini TTS models, voices, and languages."""

# "api" says how a model is called:
#   "cloud_tts"        Cloud Text-to-Speech synthesize_speech (model_name in
#                      VoiceSelectionParams, style in SynthesisInput.prompt).
#   "generate_content" Gemini GenerateContent with an AUDIO response modality
#                      and speech_config (Gemini 3.8 Flash TTS; its model card
#                      lists only GenerateContent).
# "multi_speaker" marks models that can voice a two-person dialogue.
# "released", "tier" and "family" rank the models (services/studio_options.py
# model_choices): the default is the newest "standard" model with a price.
GEMINI_TTS_MODELS = {
    "gemini-3.8-flash-tts": {
        "id": "gemini-3.8-flash-tts",
        "released": "2026-11-15",
        "tier": "standard",
        "family": "gemini-tts",
        "label": "Gemini 3.8 Flash TTS",
        "description": "Newest Gemini speech model: 30 voices, 132 languages, dialogue.",
        "tags": ["TTS", "Gemini 3.8 Flash", "GA"],
        "version": "3.8-flash",
        "api": "generate_content",
        "multi_speaker": True,
    },
    "gemini-3.1-flash-tts-preview": {
        "id": "gemini-3.1-flash-tts-preview",
        "released": "2026-04-15",
        "tier": "standard",
        "family": "gemini-tts",
        "label": "Gemini 3.1 Flash TTS Preview",
        "description": "New Gemini 3.1 Flash Text-to-Speech preview model (Global).",
        "tags": ["TTS", "Gemini 3.1 Flash"],
        "version": "3.1-flash-preview",
        "api": "cloud_tts",
        "multi_speaker": False,
    },
    "gemini-2.5-flash-tts": {
        "id": "gemini-2.5-flash-tts",
        "released": "2025-10-03",
        "tier": "standard",
        "family": "gemini-tts",
        "label": "Gemini 2.5 Flash TTS",
        "description": "Fast, high-quality text-to-speech model.",
        "tags": ["TTS", "Gemini 2.5 Flash"],
        "version": "2.5-flash",
        "api": "cloud_tts",
        "multi_speaker": True,
    },
    "gemini-2.5-pro-tts": {
        "id": "gemini-2.5-pro-tts",
        "released": "2025-10-03",
        "tier": "premium",
        "family": "gemini-tts",
        "label": "Gemini 2.5 Pro TTS",
        "description": "Highest-quality text-to-speech model.",
        "tags": ["TTS", "Gemini 2.5 Pro"],
        "version": "2.5-pro",
        "api": "cloud_tts",
        "multi_speaker": True,
    },
    "gemini-2.5-flash-lite-preview-tts": {
        "id": "gemini-2.5-flash-lite-preview-tts",
        "released": "2025-12-13",
        "tier": "budget",
        "family": "gemini-tts",
        "label": "Gemini 2.5 Flash Lite TTS",
        "description": "Lightweight, low-latency text-to-speech model.",
        "tags": ["TTS", "Gemini 2.5 Flash Lite"],
        "version": "2.5-flash-lite",
        "api": "cloud_tts",
        "multi_speaker": False,
    },
}

GEMINI_TTS_MODEL_NAMES = list(GEMINI_TTS_MODELS.keys())

DEFAULT_GEMINI_TTS_MODEL = "gemini-3.8-flash-tts"


def gemini_tts_api(model_name: str) -> str:
    """How to call a model: "generate_content" or "cloud_tts" (the default)."""
    return GEMINI_TTS_MODELS.get(model_name, {}).get("api", "cloud_tts")


def supports_multi_speaker(model_name: str) -> bool:
    """True when the model can voice a two-speaker dialogue."""
    return bool(GEMINI_TTS_MODELS.get(model_name, {}).get("multi_speaker"))

GEMINI_TTS_VOICES = [
    "Achernar", "Achird", "Algenib", "Algieba", "Alnilam", "Aoede", "Autonoe",
    "Callirrhoe", "Charon", "Despina", "Enceladus", "Erinome", "Fenrir",
    "Gacrux", "Iapetus", "Kore", "Laomedeia", "Leda", "Orus", "Pulcherrima",
    "Puck", "Rasalgethi", "Sadachbia", "Sadaltager", "Schedar", "Sulafat",
    "Umbriel", "Vindemiatrix", "Zephyr", "Zubenelgenubi",
]

# Google's published one-word style for each voice (Gemini TTS voice list),
# shown beside the name in every voice picker ("Aoede · Breezy").
GEMINI_TTS_VOICE_STYLES = {
    "Achernar": "Soft",
    "Achird": "Friendly",
    "Algenib": "Gravelly",
    "Algieba": "Smooth",
    "Alnilam": "Firm",
    "Aoede": "Breezy",
    "Autonoe": "Bright",
    "Callirrhoe": "Easy-going",
    "Charon": "Informative",
    "Despina": "Smooth",
    "Enceladus": "Breathy",
    "Erinome": "Clear",
    "Fenrir": "Excitable",
    "Gacrux": "Mature",
    "Iapetus": "Clear",
    "Kore": "Firm",
    "Laomedeia": "Upbeat",
    "Leda": "Youthful",
    "Orus": "Firm",
    "Pulcherrima": "Forward",
    "Puck": "Upbeat",
    "Rasalgethi": "Informative",
    "Sadachbia": "Lively",
    "Sadaltager": "Knowledgeable",
    "Schedar": "Even",
    "Sulafat": "Warm",
    "Umbriel": "Easy-going",
    "Vindemiatrix": "Gentle",
    "Zephyr": "Bright",
    "Zubenelgenubi": "Casual",
}

# Google's published gender for each voice (Gemini TTS and Chirp 3 HD voice
# lists), shown in every voice picker so people can tell them apart.
GEMINI_TTS_VOICE_GENDERS = {
    **dict.fromkeys(
        (
            "Achernar", "Aoede", "Autonoe", "Callirrhoe", "Despina", "Erinome",
            "Gacrux", "Kore", "Laomedeia", "Leda", "Pulcherrima", "Sulafat",
            "Vindemiatrix", "Zephyr",
        ),
        "Female",
    ),
    **dict.fromkeys(
        (
            "Achird", "Algenib", "Algieba", "Alnilam", "Charon", "Enceladus",
            "Fenrir", "Iapetus", "Orus", "Puck", "Rasalgethi", "Sadachbia",
            "Sadaltager", "Schedar", "Umbriel", "Zubenelgenubi",
        ),
        "Male",
    ),
}

GEMINI_TTS_ENCODINGS = {
    "X-SAMPA": "PHONETIC_ENCODING_X_SAMPA",
    "IPA": "PHONETIC_ENCODING_IPA",
    "Pinyin": "PHONETIC_ENCODING_PINYIN",
    "Japanese": "PHONETIC_ENCODING_JAPANESE_YOMIGANA",
}

CHIRP3_HD_LANGUAGES = {
    "Arabic (Generic)": "ar-XA",
    "Bengali (India)": "bn-IN",
    "Danish (Denmark)": "da-DK",
    "Dutch (Belgium)": "nl-BE",
    "Dutch (Netherlands)": "nl-NL",
    "English (Australia)": "en-AU",
    "English (India)": "en-IN",
    "English (United Kingdom)": "en-GB",
    "English (United States)": "en-US",
    "Finnish (Finland)": "fi-FI",
    "French (Canada)": "fr-CA",
    "French (France)": "fr-FR",
    "German (Germany)": "de-DE",
    "Gujarati (India)": "gu-IN",
    "Hindi (India)": "hi-IN",
    "Indonesian (Indonesia)": "id-ID",
    "Italian (Italy)": "it-IT",
    "Japanese (Japan)": "ja-JP",
    "Kannada (India)": "kn-IN",
    "Korean (South Korea)": "ko-KR",
    "Malayalam (India)": "ml-IN",
    "Mandarin Chinese (China)": "cmn-CN",
    "Marathi (India)": "mr-IN",
    "Norwegian Bokmål (Norway)": "nb-NO",
    "Polish (Poland)": "pl-PL",
    "Portuguese (Brazil)": "pt-BR",
    "Russian (Russia)": "ru-RU",
    "Spanish (Spain)": "es-ES",
    "Spanish (United States)": "es-US",
    "Swahili (Kenya)": "sw-KE",
    "Swedish (Sweden)": "sv-SE",
    "Tamil (India)": "ta-IN",
    "Telugu (India)": "te-IN",
    "Thai (Thailand)": "th-TH",
    "Turkish (Turkey)": "tr-TR",
    "Ukrainian (Ukraine)": "uk-UA",
    "Urdu (India)": "ur-IN",
    "Vietnamese (Vietnam)": "vi-VN",
}

GEMINI_TTS_LANGUAGES = {
    "Arabic (Egypt)": "ar-EG",
    "Dutch (Netherlands)": "nl-NL",
    "English (India)": "en-IN",
    "English (United States)": "en-US",
    "French (France)": "fr-FR",
    "German (Germany)": "de-DE",
    "Hindi (India)": "hi-IN",
    "Indonesian (Indonesia)": "id-ID",
    "Italian (Italy)": "it-IT",
    "Japanese (Japan)": "ja-JP",
    "Korean (South Korea)": "ko-KR",
    "Marathi (India)": "mr-IN",
    "Polish (Poland)": "pl-PL",
    "Portuguese (Brazil)": "pt-BR",
    "Romanian (Romania)": "ro-RO",
    "Russian (Russia)": "ru-RU",
    "Spanish (Spain)": "es-ES",
    "Tamil (India)": "ta-IN",
    "Telugu (India)": "te-IN",
    "Thai (Thailand)": "th-TH",
    "Turkish (Turkey)": "tr-TR",
    "Ukrainian (Ukraine)": "uk-UA",
    "Vietnamese (Vietnam)": "vi-VN",
    "Afrikaans (South Africa)": "af-ZA",
    "Albanian (Albania)": "sq-AL",
    "Amharic (Ethiopia)": "am-ET",
    "Arabic (World)": "ar-001",
    "Armenian (Armenia)": "hy-AM",
    "Azerbaijani (Azerbaijan)": "az-AZ",
    "Bangla (Bangladesh)": "bn-bd",
    "Basque (Spain)": "eu-ES",
    "Belarusian (Belarus)": "be-BY",
    "Bulgarian (Bulgaria)": "bg-BG",
    "Burmese (Myanmar)": "my-MM",
    "Catalan (Spain)": "ca-ES",
    "Cebuano (Philippines)": "ceb-PH",
    "Chinese, Mandarin (China)": "cmn-cn",
    "Chinese, Mandarin (Taiwan)": "cmn-tw",
    "Croatian (Croatia)": "hr-HR",
    "Czech (Czech Republic)": "cs-CZ",
    "Danish (Denmark)": "da-DK",
    "English (Australia)": "en-AU",
    "English (United Kingdom)": "en-GB",
    "Estonian (Estonia)": "et-EE",
    "Filipino (Philippines)": "fil-PH",
    "Finnish (Finland)": "fi-FI",
    "French (Canada)": "fr-CA",
    "Galician (Spain)": "gl-ES",
    "Georgian (Georgia)": "ka-GE",
    "Greek (Greece)": "el-GR",
    "Gujarati (India)": "gu-IN",
    "Haitian Creole (Haiti)": "ht-HT",
    "Hebrew (Israel)": "he-IL",
    "Hungarian (Hungary)": "hu-HU",
    "Icelandic (Iceland)": "is-IS",
    "Javanese (Java)": "jv-JV",
    "Kannada (India)": "kn-IN",
    "Konkani (India)": "kok-in",
    "Lao (Laos)": "lo-LA",
    "Latin (Vatican City)": "la-VA",
    "Latvian (Latvia)": "lv-LV",
    "Lithuanian (Lithuania)": "lt-IT",
    "Luxembourgish (Luxembourg)": "lb-LU",
    "Macedonian (North Macedonia)": "mk-MK",
    "Maithili (India)": "mai-IN",
    "Malagasy (Madagascar)": "mg-MG",
    "Malay (Malaysia)": "ms-MY",
    "Malayalam (India)": "ml-IN",
    "Mongolian (Mongolia)": "mn-MN",
    "Nepali (Nepal)": "ne-NP",
    "Norwegian, Bokmål (Norway)": "nb-NO",
    "Norwegian, Nynorsk (Norway)": "nn-NO",
    "Odia (India)": "or-IN",
    "Pashto (Afghanistan)": "ps-AF",
    "Persian (Iran)": "fa-IR",
    "Portuguese (Portugal)": "pt-PT",
    "Punjabi (India)": "pa-IN",
    "Serbian (Serbia)": "sr-RS",
    "Sindhi (India)": "sd-IN",
    "Sinhala (Sri Lanka)": "si-LK",
    "Slovak (Slovakia)": "sk-SK",
    "Slovenian (Slovenia)": "sl-SI",
    "Spanish (Latin America)": "es-419",
    "Spanish (Mexico)": "es-MX",
    "Swahili (Kenya)": "sw-KE",
    "Swedish (Sweden)": "sv-SE",
    "Urdu (Pakistan)": "ur-PK",
}
