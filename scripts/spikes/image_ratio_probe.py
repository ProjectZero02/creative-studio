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

"""Spike: which image shapes does a Gemini image model really return? (audit M4)

One billable 1K call per ratio, made the way models/gemini.py makes it
(global endpoint, IMAGE + TEXT, image_config.aspect_ratio). For each ratio it
prints whether an image came back, its pixel size, the finish reason and any
text the model sent instead.

Usage:
  python scripts/spikes/image_ratio_probe.py --project PROJECT \
      --model gemini-3.1-flash-lite-image --ratios 1:8 8:1 1:4 4:1 [--search] [--out DIR]
"""

import argparse
import io
import os
import time

from google import genai
from google.genai import types

PROMPT = "A red lighthouse on a rocky coast at sunset, photo."


def probe(client, model: str, ratio: str, size: str, search: bool, out: str) -> dict:
    config = types.GenerateContentConfig(
        response_modalities=["IMAGE", "TEXT"],
        image_config=types.ImageConfig(aspect_ratio=ratio, image_size=size),
        tools=[types.Tool(google_search=types.GoogleSearch())] if search else None,
    )
    started = time.time()
    row = {"model": model, "ratio": ratio, "search": search}
    try:
        response = client.models.generate_content(model=model, contents=PROMPT, config=config)
    except Exception as err:  # noqa: BLE001 - report every failure
        row.update(ok=False, error=f"{type(err).__name__}: {str(err)[:300]}")
        return row
    row["seconds"] = round(time.time() - started, 1)
    candidate = (response.candidates or [None])[0]
    row["finish_reason"] = str(getattr(candidate, "finish_reason", "") or "")
    texts, images = [], []
    for part in (candidate.content.parts if candidate and candidate.content else []) or []:
        if getattr(part, "thought", False):
            continue
        if part.text:
            texts.append(part.text.strip())
        if part.inline_data and part.inline_data.data:
            images.append(part.inline_data.data)
    row["ok"] = bool(images)
    row["text"] = " ".join(texts)[:300]
    if images:
        try:
            from PIL import Image

            with Image.open(io.BytesIO(images[0])) as img:
                row["size"] = f"{img.width}x{img.height}"
        except Exception:  # noqa: BLE001 - size is a nice-to-have
            pass
        if out:
            os.makedirs(out, exist_ok=True)
            name = f"{model}_{ratio.replace(':', 'x')}{'_search' if search else ''}.png"
            with open(os.path.join(out, name), "wb") as f:
                f.write(images[0])
    feedback = getattr(response, "prompt_feedback", None)
    if feedback and getattr(feedback, "block_reason", None):
        row["block_reason"] = str(feedback.block_reason)
    return row


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--location", default="global")
    parser.add_argument("--model", required=True)
    parser.add_argument("--ratios", nargs="+", required=True)
    parser.add_argument("--size", default="1K")
    parser.add_argument("--search", action="store_true", help="with Google Search grounding")
    parser.add_argument("--out", default="")
    args = parser.parse_args()
    client = genai.Client(vertexai=True, project=args.project, location=args.location)
    for ratio in args.ratios:
        print(probe(client, args.model, ratio, args.size, args.search, args.out), flush=True)


if __name__ == "__main__":
    main()
