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
"""Brand kit: cleaning, prompt lines, the logo overlay and Story use."""

import json

import pytest
from PIL import Image

from common import brand_kit as bk
from services import story_models as sm
from services import story_timeline as st

KIT = {"name": " Acme  Labs ", "colors": ["#1A73E8", "fff", "nope", "#1a73e8"],
       "tone": "warm and plain", "logo_uri": "gs://b/logo.png", "corner": "tl"}


def test_clean():
    k = bk.clean(KIT)
    assert k["name"] == "Acme Labs"
    assert k["colors"] == ["#1a73e8", "#ffffff"]
    assert k["corner"] == "tl" and k["logo_uri"] == "gs://b/logo.png"
    assert bk.clean({"logo_uri": "javascript:x", "corner": "middle"})["logo_uri"] == ""
    assert bk.clean({"corner": "middle"})["corner"] == "auto"
    assert bk.clean({"colors": [f"#00000{i}" for i in range(9)]})["colors"][-1] == "#000004"
    assert bk.is_empty({}) and not bk.is_empty({"tone": "calm"})
    assert bk.from_json("not json") == bk.empty()


def test_prompt_line():
    line = bk.prompt_line(KIT)
    assert line.startswith("Brand: Acme Labs.")
    assert "#1a73e8, #ffffff" in line and "Tone of voice: warm and plain." in line
    assert bk.prompt_line({}) == ""


@pytest.mark.parametrize(
    "prompt, logo, text",
    [
        ("A cat on a sofa", False, False),
        ("A textured wall in context", False, False),
        ("A billboard with our logo", True, False),
        ("Poster with the headline Summer Sale", False, True),
        ("Add our tagline under the bottle", False, True),
        ("A mug, no logo please", False, False),
        ("Product shot without any text", False, False),
        ("Do not add a logo on the shirt", False, False),
        ("A logo-free banner", False, False),
        ("no logo or text", False, False),
        ("Add our logo, no text", True, False),
        ("No text but add our logo", True, False),
        ("No text. Put our logo on the box", True, False),
        ("A poster with our slogan, no logo", False, True),
        ("A poster with our logo and slogan", True, True),
        ("Make sure the logo is not too small", True, False),
        ("كوب قهوة عليه شعارنا", True, False),
        ("صورة منتج بدون شعار", False, False),
        ("ملصق بدون نص مع الشعار", True, False),
        ("ملصق عليه عبارة تخفيضات الصيف", False, True),
        ("بلا شعار ولا كتابة", False, False),
        # Words to show ask for text even without the word "text".
        ("A sign that says OPEN", False, True),
        ('A sign that says "OPEN"', False, True),
        ("A shop sign reading “Fresh Bread”", False, True),
        ("A neon sign that reads 'Late Night'", False, True),
        ("A mug with the words Good Morning", False, True),
        ("A T-shirt with SALE printed on it", False, True),
        ('A poster with "SALE" and our logo', True, True),
        ("لافتة مكتوب عليها «مفتوح»", False, True),
        ("A woman reads a book in a cafe", False, False),
        ("She says hello to a friend", False, False),
        ("A dog in the park, don't make it dark, it's sunny", False, False),
    ],
)
def test_logos_and_text_follow_the_prompt(prompt, logo, text):
    assert bk.wants_logo(prompt) is logo
    assert bk.wants_text(prompt) is text
    assert bk.wants_marks(prompt) is (logo or text)
    line = bk.prompt_line(KIT, prompt)
    assert ("Don't add logos or text." in line) is not (logo or text)
    assert ("uses the Acme Labs name and logo" in line) is (logo and text)
    assert ("is the Acme Labs logo. Don't add other text." in line) is (logo and not text)
    assert ("brand name in the text asked for is Acme Labs. Don't add a logo." in line) is (
        text and not logo
    )


def test_logo_reference_only_when_asked():
    assert bk.logo_reference("A cat", KIT) == ""
    assert bk.logo_reference("A cat with our logo", KIT) == "gs://b/logo.png"
    assert bk.logo_reference("A cat with our logo", {"name": "Acme"}) == ""
    assert bk.logo_reference("A poster with our slogan", KIT) == ""
    assert bk.logo_reference("Add our logo, no text", KIT) == "gs://b/logo.png"
    out = bk.apply("A cat with our logo", KIT, logo_attached=True)
    assert "attached brand logo" in out
    assert "attached" not in bk.apply("A cat with our logo", KIT)


def test_story_prompts_carry_the_brand_only_when_on():
    story = sm.Story(idea="A bakery opens at dawn", scene_count=2)
    scene = sm.Scene(visual="A baker kneads dough.")
    assert "Brand:" not in sm.scenario_prompt(story)
    assert "#1a73e8" not in sm.frame_prompt(story, scene, False)
    story.brand_json = json.dumps(bk.clean(KIT))
    assert "- Brand: Brand: Acme Labs." in sm.scenario_prompt(story)
    assert "never show the brand name or a logo" in sm.scenario_prompt(story)
    assert "#1a73e8" in sm.frame_prompt(story, scene, False)


def test_logo_overlay_sits_in_the_corner(tmp_path):
    logo = tmp_path / "logo.png"
    Image.new("RGBA", (400, 200), (255, 0, 0, 255)).save(logo)
    out = bk.logo_overlay_png(str(logo), 1280, 720, str(tmp_path / "o.png"), "br")
    img = Image.open(out)
    assert img.size == (1280, 720)
    assert img.getpixel((5, 5))[3] == 0  # top left is clear
    bbox = img.getchannel("A").getbbox()
    assert bbox[2] <= 1280 - 28 and bbox[3] <= 720 - 28 and bbox[0] > 1280 / 2
    tl = Image.open(bk.logo_overlay_png(str(logo), 1280, 720, str(tmp_path / "t.png"), "tl"))
    assert tl.getchannel("A").getbbox()[0] == round(720 * 0.05)


def test_render_args_overlay_the_logo_last():
    tl = st.normalize({
        "width": 640, "height": 360, "fps": 24,
        "tracks": [
            {"kind": "video", "clips": [{"id": "a", "src": "a.mp4", "start": 0, "in": 0, "out": 4}]},
        ],
    })
    plain = st.render_args(tl, {"a.mp4": "a.mp4"}, {"a.mp4": False}, {}, "out.mp4")
    with_logo = st.render_args(tl, {"a.mp4": "a.mp4"}, {"a.mp4": False}, {}, "out.mp4",
                               logo_png="logo.png")
    assert "logo.png" not in plain and "logo.png" in with_logo
    graph = with_logo[with_logo.index("-filter_complex") + 1]
    assert "overlay=0:0[logo]" in graph and "[logo]format=yuv420p[vout]" in graph
