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
"""Brand from a website (audit B4): SSRF guards, page reading, the answer."""

import io
import socket

import pytest
from PIL import Image

from common import brand_kit as bk
from models import brand_from_url as bfu


def _resolver(table):
    """A getaddrinfo stand-in: host -> list of IPs."""

    def resolve(host, port):
        if host not in table:
            raise socket.gaierror("not found")
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port)) for ip in table[host]]

    return resolve


PUBLIC = _resolver({"acme.example": ["93.184.216.34"], "cdn.example": ["93.184.216.35"]})


class _Resp:
    def __init__(self, status=200, body=b"", ctype="text/html", headers=None):
        self.status_code = status
        self._body = body
        self.headers = {"Content-Type": ctype, **(headers or {})}

    def iter_content(self, size):
        for i in range(0, len(self._body), size):
            yield self._body[i : i + size]

    def close(self):
        pass


class _Session:
    def __init__(self, routes):
        self.routes = routes
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append(url)
        assert kwargs["allow_redirects"] is False
        assert kwargs["timeout"] == bfu.TIMEOUT
        return self.routes.get(url) or _Resp(404)


def _png(color=(26, 115, 232), size=64):
    out = io.BytesIO()
    Image.new("RGBA", (size, size), color + (255,)).save(out, format="PNG")
    return out.getvalue()


# --------------------------------------------------------------------------- #
# SSRF guards                                                                 #
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "url",
    ["file:///etc/passwd", "ftp://acme.example/", "gopher://x", "javascript:alert(1)", "http://"],
)
def test_only_http(url):
    with pytest.raises(bfu.BrandImportError):
        bfu.check_url(url, PUBLIC)


@pytest.mark.parametrize(
    "ip",
    ["127.0.0.1", "10.0.0.5", "192.168.1.1", "172.16.0.1", "169.254.169.254",
     "0.0.0.0", "::1", "fc00::1", "fe80::1", "::ffff:127.0.0.1", "224.0.0.1", "100.64.0.1"],
)
def test_private_addresses_refused(ip):
    with pytest.raises(bfu.BrandImportError, match="not a public website"):
        bfu.check_url("http://inside.example/", _resolver({"inside.example": [ip]}))


def test_any_private_answer_refuses():
    resolve = _resolver({"mixed.example": ["93.184.216.34", "10.0.0.1"]})
    with pytest.raises(bfu.BrandImportError):
        bfu.check_url("https://mixed.example", resolve)


def test_credentials_and_unknown_hosts_refused():
    with pytest.raises(bfu.BrandImportError, match="user name"):
        bfu.check_url("https://me:pw@acme.example/", PUBLIC)
    with pytest.raises(bfu.BrandImportError, match="could not be found"):
        bfu.check_url("https://nowhere.example/", PUBLIC)


def test_bare_host_gets_https():
    assert bfu.check_url("acme.example", PUBLIC) == "https://acme.example"


def test_redirect_to_private_is_refused():
    resolve = _resolver({"acme.example": ["93.184.216.34"], "meta.internal": ["169.254.169.254"]})
    session = _Session({
        "https://acme.example/": _Resp(302, headers={"Location": "http://meta.internal/latest"}),
    })
    with pytest.raises(bfu.BrandImportError, match="not a public website"):
        bfu.fetch("https://acme.example/", session=session, resolve=resolve)
    assert session.calls == ["https://acme.example/"]


def test_redirect_loop_stops():
    session = _Session({"https://acme.example/": _Resp(301, headers={"Location": "/"})})
    with pytest.raises(bfu.BrandImportError, match="too many"):
        bfu.fetch("https://acme.example/", session=session, resolve=PUBLIC)
    assert len(session.calls) == bfu.MAX_REDIRECTS + 1


def test_size_cap(monkeypatch):
    monkeypatch.setattr(bfu, "MAX_BYTES", 1000)
    big = _Session({"https://acme.example/": _Resp(body=b"x" * 2000)})
    with pytest.raises(bfu.BrandImportError, match="too large"):
        bfu.fetch("https://acme.example/", session=big, resolve=PUBLIC)
    declared = _Session({"https://acme.example/": _Resp(headers={"Content-Length": "5000"})})
    with pytest.raises(bfu.BrandImportError, match="too large"):
        bfu.fetch("https://acme.example/", session=declared, resolve=PUBLIC)


# --------------------------------------------------------------------------- #
# Reading the page                                                            #
# --------------------------------------------------------------------------- #
PAGE = b"""<!doctype html><html><head>
<title>Acme Labs | Rockets for everyone</title>
<meta name="theme-color" content="#E8453C">
<meta property="og:image" content="https://cdn.example/share.jpg">
<link rel="icon" sizes="16x16" href="/fav16.png">
<link rel="icon" sizes="192x192" href="/fav192.png">
<link rel="apple-touch-icon" href="/touch.png">
</head><body><img class="site-logo" src="/img/logo.svg"><img alt="Acme logo" src="/img/logo.png">
</body></html>"""


def test_read_page_ranks_logos():
    info = bfu.read_page(PAGE.decode(), "https://acme.example/")
    assert info["title"] == "Acme Labs | Rockets for everyone"
    assert info["theme_color"] == "#e8453c"
    assert info["logos"][:4] == [
        "https://acme.example/img/logo.png",  # svg skipped
        "https://acme.example/touch.png",
        "https://acme.example/fav192.png",
        "https://acme.example/fav16.png",
    ]


def test_to_png_refuses_tiny_and_junk():
    assert bfu.to_png(b"not an image") is None
    assert bfu.to_png(_png(size=8)) is None
    assert bfu.to_png(_png()).startswith(b"\x89PNG")


# --------------------------------------------------------------------------- #
# The answer                                                                  #
# --------------------------------------------------------------------------- #
def test_parse_answer_cleans():
    text = '```json\n{"name": "  Acme   Labs ", "colors": ["#1A73E8", "red", "fff", "#1a73e8", "#000", "#111", "#222", "#333"], "tone": " Bold. "}\n```'
    out = bfu.parse_answer(text)
    assert out["name"] == "Acme Labs"
    assert out["colors"] == ["#1a73e8", "#ffffff", "#000000", "#111111", "#222222"]
    assert len(out["colors"]) == bk.MAX_COLORS
    assert out["tone"] == "Bold."


@pytest.mark.parametrize("text", ["", "no json here", "[1, 2]", "{broken"])
def test_parse_answer_bad_input(text):
    assert bfu.parse_answer(text) == {"name": "", "colors": [], "tone": ""}


def test_schema_shape():
    assert set(bfu.SCHEMA["properties"]) == {"name", "colors", "tone"}
    assert bfu.SCHEMA["properties"]["colors"]["type"] == "ARRAY"


class _Models:
    def __init__(self, text, fail_first=False):
        self.text = text
        self.fail_first = fail_first
        self.configs = []

    def generate_content(self, model, contents, config):
        self.configs.append(config)
        if self.fail_first and len(self.configs) == 1:
            raise ValueError("schema with tools not supported")
        return type("R", (), {"text": self.text, "usage_metadata": None})()


class _Client:
    def __init__(self, models):
        self.models = models


def test_ask_gemini_uses_url_context_and_schema():
    models = _Models('{"name": "Acme", "colors": ["#123456"], "tone": "Calm."}')
    out = bfu.ask_gemini("https://acme.example/", client=_Client(models), model="gemini-test")
    assert out == {"name": "Acme", "colors": ["#123456"], "tone": "Calm."}
    cfg = models.configs[0]
    assert cfg.tools[0].url_context is not None
    assert cfg.response_mime_type == "application/json"


def test_ask_gemini_retries_without_schema():
    models = _Models('Sure: {"name": "Acme", "colors": [], "tone": ""}', fail_first=True)
    out = bfu.ask_gemini("https://acme.example/", client=_Client(models), model="gemini-test")
    assert out["name"] == "Acme"
    assert len(models.configs) == 2
    assert models.configs[1].response_schema is None


def test_brand_from_url_end_to_end_without_model():
    session = _Session({
        "https://acme.example/": _Resp(body=PAGE),
        "https://acme.example/img/logo.png": _Resp(body=b"broken", ctype="image/png"),
        "https://acme.example/touch.png": _Resp(body=_png((26, 115, 232)), ctype="image/png"),
    })
    out = bfu.brand_from_url("https://acme.example/", use_model=False, session=session, resolve=PUBLIC)
    assert out["name"] == "Acme Labs"
    assert out["logo_png"].startswith(b"\x89PNG")
    assert out["logo_colors"] and out["logo_colors"][0].startswith("#")
    assert out["colors"][0] == "#e8453c"  # theme colour first
    assert out["tone"] == ""


def test_brand_from_url_with_model():
    session = _Session({"https://acme.example/": _Resp(body=PAGE)})
    models = _Models('{"name": "ACME", "colors": ["#ff0000"], "tone": "Loud."}')
    out = bfu.brand_from_url(
        "https://acme.example/", session=session, resolve=PUBLIC, client=_Client(models),
    )
    assert (out["name"], out["colors"], out["tone"]) == ("ACME", ["#ff0000"], "Loud.")
    assert out["logo_png"] is None


def test_brand_from_url_refuses_non_html():
    session = _Session({"https://acme.example/": _Resp(body=b"%PDF-1.4", ctype="application/pdf")})
    with pytest.raises(bfu.BrandImportError, match="not a web page"):
        bfu.brand_from_url("https://acme.example/", use_model=False, session=session, resolve=PUBLIC)


# --------------------------------------------------------------------------- #
# brand_kit helpers used here                                                 #
# --------------------------------------------------------------------------- #
def test_logo_colors():
    img = Image.new("RGBA", (40, 20), (255, 255, 255, 255))
    for x in range(20):
        for y in range(20):
            img.putpixel((x, y), (26, 115, 232, 255))
    for x in range(20, 30):
        for y in range(20):
            img.putpixel((x, y), (232, 69, 60, 255))
    out = io.BytesIO()
    img.save(out, format="PNG")
    colors = bk.logo_colors(out.getvalue())
    assert colors[0] == "#1a73e8"
    assert "#e8453c" in colors
    assert "#ffffff" not in colors
    assert bk.logo_colors(b"junk") == []


def test_apply():
    brand = {"name": "Acme", "colors": ["#1a73e8"], "tone": "warm"}
    out = bk.apply("A cat on a sofa", brand)
    assert out.startswith("A cat on a sofa\n\n")
    assert bk.prompt_line(brand) in out
    assert bk.apply(out, brand) == out  # not twice
    assert bk.apply("A cat", None) == "A cat"
    assert bk.apply("A cat", {}) == "A cat"
    assert bk.apply("", brand) == bk.prompt_line(brand)
