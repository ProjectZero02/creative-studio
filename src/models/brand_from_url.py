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
"""Start a brand from a company website (audit B4).

The server fetches the page itself, with guards against reaching inside the
network (SSRF): http(s) only, every address the host resolves to must be
public, redirects are checked hop by hop, and each response is capped in
size and time. The logo comes from the page (an ``<img>`` that says "logo",
the apple-touch-icon, the largest icon, then ``og:image``) and is turned into
a PNG. Gemini reads the page with the URL context tool and returns the name,
up to five colours and the tone as JSON. Nothing is saved here: the Brands
editor is filled in and the person reviews and saves.
"""

from __future__ import annotations

import io
import ipaddress
import json
import logging
import re
import socket
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from common import brand_kit

logger = logging.getLogger(__name__)

MAX_BYTES = 5 * 1024 * 1024
TIMEOUT = 8  # seconds per request
MAX_REDIRECTS = 4
USER_AGENT = "CreativeStudio-BrandImport/1.0"


class BrandImportError(ValueError):
    """Shown to the person as-is."""


# --------------------------------------------------------------------------- #
# Safe fetching                                                               #
# --------------------------------------------------------------------------- #
def _public(ip: str) -> bool:
    addr = ipaddress.ip_address(ip)
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
        addr = addr.ipv4_mapped
    return addr.is_global and not addr.is_multicast


def check_url(url: str, resolve=socket.getaddrinfo) -> str:
    """The URL, normalised, if it is http(s) on a public host; raises otherwise."""
    url = (url or "").strip()
    if url and "://" not in url:
        url = "https://" + url
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise BrandImportError("Enter a website address that starts with http or https.")
    if parts.username or parts.password:
        raise BrandImportError("Enter the address without a user name or password.")
    try:
        port = parts.port or (443 if parts.scheme == "https" else 80)
    except ValueError as exc:
        raise BrandImportError("Enter a website address that starts with http or https.") from exc
    try:
        infos = resolve(parts.hostname, port)
    except (socket.gaierror, UnicodeError) as exc:
        raise BrandImportError("That website could not be found.") from exc
    ips = {info[4][0] for info in infos}
    if not ips or not all(_public(ip) for ip in ips):
        raise BrandImportError("That address is not a public website.")
    return url


def fetch(url: str, *, session=None, resolve=socket.getaddrinfo) -> tuple[bytes, str, str]:
    """GET a public URL: (body, content type, final URL). Each redirect is
    checked again; the body stops at MAX_BYTES."""
    import requests

    http = session or requests
    for _ in range(MAX_REDIRECTS + 1):
        url = check_url(url, resolve)
        try:
            resp = http.get(
                url,
                timeout=TIMEOUT,
                allow_redirects=False,
                stream=True,
                headers={"User-Agent": USER_AGENT, "Accept": "*/*"},
            )
        except requests.RequestException as exc:
            raise BrandImportError("That website did not answer. Try again.") from exc
        try:
            if resp.status_code in (301, 302, 303, 307, 308) and resp.headers.get("Location"):
                url = urljoin(url, resp.headers["Location"])
                continue
            if resp.status_code >= 400:
                raise BrandImportError(f"That website answered with an error ({resp.status_code}).")
            if int(resp.headers.get("Content-Length") or 0) > MAX_BYTES:
                raise BrandImportError("That page is too large to read.")
            body = bytearray()
            for chunk in resp.iter_content(64 * 1024):
                body.extend(chunk)
                if len(body) > MAX_BYTES:
                    raise BrandImportError("That page is too large to read.")
            return bytes(body), resp.headers.get("Content-Type", ""), url
        finally:
            resp.close()
    raise BrandImportError("That website redirects too many times.")


# --------------------------------------------------------------------------- #
# Reading the page                                                            #
# --------------------------------------------------------------------------- #
class _Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.site_name = ""
        self.theme_color = ""
        self.logos: list[str] = []  # <img> that says "logo"
        self.touch: list[str] = []
        self.icons: list[tuple[int, str]] = []
        self.og: list[str] = []
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "title":
            self._in_title = True
        elif tag == "link" and a.get("href"):
            rel = a.get("rel", "").lower().split()
            if "apple-touch-icon" in rel or "apple-touch-icon-precomposed" in rel:
                self.touch.append(a["href"])
            elif "icon" in rel:
                size = max((int(n) for n in re.findall(r"(\d+)x\d+", a.get("sizes", ""))), default=0)
                self.icons.append((size, a["href"]))
        elif tag == "meta":
            name = (a.get("property") or a.get("name") or "").lower()
            if name in ("og:image", "og:image:url", "twitter:image") and a.get("content"):
                self.og.append(a["content"])
            elif name == "og:site_name":
                self.site_name = a.get("content", "")
            elif name == "theme-color":
                self.theme_color = a.get("content", "")
        elif tag == "img":
            src = a.get("src") or a.get("data-src") or ""
            hint = " ".join((src, a.get("alt", ""), a.get("class", ""), a.get("id", ""))).lower()
            if src and "logo" in hint:
                self.logos.append(src)

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data


def read_page(html: str, base_url: str) -> dict:
    """Name hints, theme colour and logo candidates (absolute URLs, best first)."""
    page = _Page()
    try:
        page.feed(html)
    except Exception:  # pylint: disable=broad-except
        logger.debug("brand_from_url: HTML parse stopped early", exc_info=True)
    icons = [href for _size, href in sorted(page.icons, key=lambda x: -x[0])]
    seen, logos = set(), []
    for href in [*page.logos, *page.touch, *icons, *page.og, "/favicon.ico"]:
        full = urljoin(base_url, href.strip())
        if full.lower().endswith(".svg") or full in seen or not full.startswith("http"):
            continue  # Pillow can't draw SVG
        seen.add(full)
        logos.append(full)
    return {
        "title": " ".join(page.title.split()),
        "site_name": page.site_name.strip(),
        "theme_color": brand_kit.clean_color(page.theme_color),
        "logos": logos[:6],
    }


def to_png(data: bytes, min_side: int = 32) -> bytes | None:
    """The image as PNG, or None when it isn't one or is too small to use."""
    from PIL import Image

    try:
        with Image.open(io.BytesIO(data)) as img:
            img.load()
            if min(img.size) < min_side:
                return None
            out = io.BytesIO()
            img.convert("RGBA").save(out, format="PNG")
            return out.getvalue()
    except Exception:  # pylint: disable=broad-except
        return None


# --------------------------------------------------------------------------- #
# Gemini                                                                      #
# --------------------------------------------------------------------------- #
SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "name": {"type": "STRING"},
        "colors": {"type": "ARRAY", "items": {"type": "STRING"}},
        "tone": {"type": "STRING"},
    },
    "required": ["name", "colors", "tone"],
}

PROMPT = (
    "Read this company website: {url}\n"
    "Return its brand as JSON with: name (the company or product name, short), "
    "colors (up to 5 brand colours as #rrggbb hex, most used first, taken from the "
    "site's design and logo; no plain white or black unless they are clearly brand "
    "colours), and tone (one or two sentences describing the brand's tone of voice, "
    "written as guidance, for example 'Warm, confident and plain-spoken.')."
)


def parse_answer(text: str) -> dict:
    """The model's JSON as a clean brand kit (name, colours, tone)."""
    match = re.search(r"\{.*\}", text or "", re.S)
    try:
        data = json.loads(match.group(0)) if match else {}
    except ValueError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    kit = brand_kit.clean(
        {"name": data.get("name"), "colors": data.get("colors") or [], "tone": data.get("tone")},
    )
    return {"name": kit["name"], "colors": kit["colors"], "tone": kit["tone"]}


def ask_gemini(url: str, client=None, model: str | None = None) -> dict:
    """Name, colours and tone from Gemini reading the page (URL context tool)."""
    from google.genai import types

    from common.analytics import extract_usage_metadata, track_model_call
    from config.default import Default
    from models.model_setup import GeminiModelSetup

    model = model or Default().MODEL_ID
    client = client or GeminiModelSetup.init()
    tools = [types.Tool(url_context=types.UrlContext())]
    prompt = PROMPT.format(url=url)
    with track_model_call(model_name=model, task="brand_from_url") as ctx:
        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    tools=tools,
                    response_mime_type="application/json",
                    response_schema=SCHEMA,
                    temperature=0.2,
                ),
            )
        except Exception as exc:  # pylint: disable=broad-except
            # Some models refuse a schema together with tools: ask in words.
            logger.info("brand_from_url: retrying without a schema (%s)", type(exc).__name__)
            response = client.models.generate_content(
                model=model,
                contents=prompt + "\nAnswer with the JSON object only.",
                config=types.GenerateContentConfig(tools=tools, temperature=0.2),
            )
        ctx["output_received"] = True
        ctx["billing_units"].update(extract_usage_metadata(response))
    return parse_answer(getattr(response, "text", "") or "")


# --------------------------------------------------------------------------- #
# Everything together                                                         #
# --------------------------------------------------------------------------- #
def _fallback_name(info: dict, url: str) -> str:
    for text in (info.get("site_name"), info.get("title")):
        if text:
            return re.split(r"\s[|\-–:]\s", text)[0].strip()
    host = urlsplit(url).hostname or ""
    host = host.removeprefix("www.")
    return host.split(".")[0].capitalize()


def brand_from_url(url: str, *, use_model: bool = True, session=None, resolve=socket.getaddrinfo, client=None) -> dict:
    """A draft brand from a website.

    Returns ``{name, colors, tone, logo_png, logo_colors, url}``. ``logo_png``
    is PNG bytes or None. Raises :class:`BrandImportError` with a message for
    the person.
    """
    body, ctype, final = fetch(url, session=session, resolve=resolve)
    if "html" not in ctype.lower() and not body.lstrip()[:15].lower().startswith((b"<!doctype", b"<html")):
        raise BrandImportError("That address is not a web page.")
    info = read_page(body.decode("utf-8", errors="replace"), final)

    logo_png = None
    for candidate in info["logos"]:
        try:
            data, _type, _final = fetch(candidate, session=session, resolve=resolve)
        except BrandImportError:
            continue
        logo_png = to_png(data)
        if logo_png:
            break
    logo_colors = brand_kit.logo_colors(logo_png) if logo_png else []

    answer = {"name": "", "colors": [], "tone": ""}
    if use_model:
        try:
            answer = ask_gemini(final, client=client)
        except Exception:  # pylint: disable=broad-except
            logger.exception("brand_from_url: Gemini could not read %s", final)
    colors = answer["colors"] or [c for c in [info["theme_color"], *logo_colors] if c]
    kit = brand_kit.clean(
        {"name": answer["name"] or _fallback_name(info, final), "colors": colors, "tone": answer["tone"]},
    )
    return {
        "name": kit["name"],
        "colors": kit["colors"],
        "tone": kit["tone"],
        "logo_png": logo_png,
        "logo_colors": logo_colors,
        "url": final,
    }
