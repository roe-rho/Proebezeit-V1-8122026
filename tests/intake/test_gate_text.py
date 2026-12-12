"""File gate, text normalisation and flags (S2-S4: what never reaches the model)."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

import pytest

from proebezeit.intake import gate, normalize, pipeline
from proebezeit.models.intake import LineFlag

GOOD_TXT = ("Berufserfahrung\n\n09/2018 – 02/2021 QA-Tester\n" + "Wort " * 40).encode()


def _png(w: int, h: int) -> bytes:
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    chunk = b"IHDR" + ihdr
    return (b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + chunk
            + struct.pack(">I", zlib.crc32(chunk)))  # fmt: skip


def _code(data: bytes, name: str) -> str:
    with pytest.raises(gate.GateError) as e:
        gate.check(data, name)
    return e.value.code


def test_accepts_text_and_sample_pdf(samples: Path) -> None:
    assert gate.check(GOOD_TXT, "cv.txt").kind == "text"
    pdf = (samples / "sample_twocol_hidden.pdf").read_bytes()
    assert gate.check(pdf, "cv.pdf").kind == "pdf"


def test_rejects_by_content_not_by_name() -> None:
    assert _code(b"MZ\x90\x00" + b"\x00" * 64, "cv.pdf") == "E_FILE_TYPE"  # a PE file named .pdf
    assert _code(b"%PDF-1.7\n", "cv.txt") == "E_FILE_TYPE"  # extension must agree
    assert _code(b"plain text", "cv.docx") == "E_FILE_TYPE"
    assert _code(b"", "cv.txt") == "E_TEXT_EMPTY"
    assert _code(b"a\x00b", "cv.txt") == "E_FILE_TYPE"  # NUL byte: not a text file
    assert _code(b"\xff\xfe\x00", "cv.txt") == "E_FILE_TYPE"  # not UTF-8
    assert _code(b"x" * (gate.MAX_BYTES + 1), "cv.txt") == "E_FILE_SIZE"


@pytest.mark.parametrize(
    "token", [b"/JavaScript", b"/JS", b"/OpenAction", b"/Launch", b"/EmbeddedFile", b"/AA"]
)
def test_rejects_active_pdf(token: bytes) -> None:
    data = b"%PDF-1.7\n1 0 obj << " + token + b" (x) >> endobj\n%%EOF"
    assert _code(data, "cv.pdf") == "E_PDF_ACTIVE"


def test_rejects_hex_escaped_names_and_encryption() -> None:
    assert _code(b"%PDF-1.7\n<< /J#61vaScript (x) >>", "cv.pdf") == "E_PDF_ACTIVE"
    assert _code(b"%PDF-1.7\n<< /Encrypt 5 0 R >>", "cv.pdf") == "E_PDF_ENCRYPTED"
    gate.check(b"%PDF-1.7\n<< /JSomething 1 >>", "cv.pdf")  # a longer name is not /JS


def test_image_size_limits() -> None:
    assert gate.check(_png(1200, 1600), "cv.png").pixels == (1200, 1600)
    assert _code(_png(600, 800), "cv.png") == "E_IMG_SMALL"
    assert _code(_png(9000, 100), "cv.png") == "E_IMG_LARGE"


def test_invisible_characters_removed_and_flagged() -> None:
    text, suspicious = normalize.clean("QA​-Tes‮ter­")
    assert text == "QA-Tester"
    assert suspicious


@pytest.mark.parametrize(
    "line",
    ["sam.muster@example.net", "Telefon: +49 89 5550100", "Geburtsdatum: 01.01.1990",
     "Musterstraße 12", "80331 München", "linkedin.com/in/sam-muster", "geboren am 3. Mai"],
)  # fmt: skip
def test_personal_lines(line: str) -> None:
    assert normalize.is_personal(line)


@pytest.mark.parametrize(
    "line", ["Mobile App Developer", "Telecom Support Engineer", "QA-Tester bei Example GmbH"]
)
def test_not_personal(line: str) -> None:
    assert not normalize.is_personal(line)


@pytest.mark.parametrize("line", ["Python ●●●●○", "Englisch: 90 %", "Excel 4/5", "SQL – Expert"])
def test_self_rating(line: str) -> None:
    assert normalize.is_self_rating(line)


def test_word_limits() -> None:
    with pytest.raises(gate.GateError) as e:
        normalize.build(normalize.from_text("zu kurz"), "text")
    assert e.value.code == "E_TEXT_EMPTY"
    with pytest.raises(gate.GateError) as e:
        normalize.build(normalize.from_text("wort " * 2801), "text")
    assert e.value.code == "E_TOO_LONG"


def test_pdf_hidden_lines_are_withheld(samples: Path) -> None:
    data = (samples / "sample_twocol_hidden.pdf").read_bytes()
    _, t = pipeline.read(data, "sample_twocol_hidden.pdf")
    by_n = {ln.n: ln for ln in t.lines}
    assert {LineFlag.HIDDEN_COLOR, LineFlag.TINY} <= set(by_n[15].flags)
    assert LineFlag.OFF_PAGE in by_n[22].flags
    assert by_n[15].withheld and by_n[22].withheld
    assert not by_n[2].withheld  # the heading KONTAKT itself is harmless
    assert by_n[3].withheld and LineFlag.PERSONAL in by_n[3].flags  # e-mail line
    # two columns are read left column first, then right column
    texts = [ln.text for ln in t.lines]
    assert texts.index("KENNTNISSE") < texts.index("BERUFSERFAHRUNG")
