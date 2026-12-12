"""Static checks on the shipped frontend: no HTML injection sinks, no external requests, safe icons,
and the highlighter maths (run under Node when it is installed)."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FRONT = ROOT / "frontend"
JS = sorted((FRONT / "js").glob("*.js"))
HTML = sorted(FRONT.glob("*.html"))
CSS = sorted((FRONT / "css").glob("*.css"))
ICONS = sorted((FRONT / "icons").glob("*.svg"))

SINKS = re.compile(r"\binnerHTML\b|\bouterHTML\b|insertAdjacentHTML|document\.write|\beval\s*\("
                   r"|new\s+Function\b|setTimeout\(\s*['\"]")  # fmt: skip
URL = re.compile(r"https?://[^\s\"')]+")


def test_no_html_sinks_in_js() -> None:
    assert JS
    for f in JS:
        code = re.sub(r"//[^\n]*|/\*.*?\*/", "", f.read_text("utf-8"), flags=re.S)  # drop comments
        assert not SINKS.search(code), f.name


def test_no_inline_script_or_style_in_html() -> None:
    for f in HTML:
        s = f.read_text("utf-8")
        assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", s), f.name
        assert not re.search(r"\sstyle=", s), f.name
        assert not re.search(r"\son[a-z]+=", s), f.name  # no inline event handlers


def test_no_external_urls() -> None:
    allowed = ("http://www.w3.org/2000/svg",)
    for f in [*JS, *HTML, *CSS, *ICONS]:
        for url in URL.findall(f.read_text("utf-8")):
            assert url.startswith(allowed), f"{f.name}: {url}"


def test_icons_are_inert() -> None:
    assert len(ICONS) >= 30
    assert (FRONT / "icons" / "LICENSE-lucide.txt").is_file()
    for f in ICONS:
        s = f.read_text("utf-8").lower()
        for bad in ("<script", "href", "onload", "onclick", "<foreignobject", "javascript:"):
            assert bad not in s, f"{f.name}: {bad}"


def test_every_icon_class_has_a_file() -> None:
    """The intake page draws Lucide files through CSS masks (the board keeps its inline sprite)."""
    used: set[str] = set()
    for f in (FRONT / "intake.html", FRONT / "js" / "intake.js"):
        used |= set(re.findall(r"\bi-([a-z0-9-]+)", f.read_text("utf-8")))
    css = (FRONT / "css" / "intake.css").read_text("utf-8")
    for name in used:
        assert f".i-{name}{{" in css, name
        assert (FRONT / "icons" / f"{name}.svg").is_file(), name


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_highlighter_unit_tests() -> None:
    r = subprocess.run(["node", "--test", "tests/frontend/highlighter.test.mjs"], cwd=ROOT,
                       capture_output=True, text=True, timeout=60, check=False)  # fmt: skip
    assert r.returncode == 0, r.stdout + r.stderr
