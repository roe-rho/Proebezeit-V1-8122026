"""Render docs/06_roadmap.md and docs/08_learning_list.md to print-ready HTML, then PDF via headless Chrome.

Usage: python scripts/build_doc_pdfs.py [path-to-chrome]
The Mermaid Gantt block is replaced by an HTML/CSS Gantt computed from the phase dates.
"""

from __future__ import annotations

import re
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "pdf"
CHROME = (
    sys.argv[1] if len(sys.argv) > 1 else r"C:\Program Files\Google\Chrome\Application\chrome.exe"
)

START, END = date(2026, 12, 9), date(2027, 4, 9)
PHASES = [  # (label, start, days, critical) — February plan, docs/06_roadmap.md
    ("P0 Setup", date(2026, 12, 9), 3, False),
    ("P1 Pilot A", date(2026, 12, 12), 5, True),
    ("P2 Engine complete", date(2026, 12, 17), 18, True),
    ("P3 Experiments", date(2027, 1, 4), 5, True),
    ("P4 Data layer", date(2027, 1, 9), 5, True),
    ("P5 CV intake", date(2027, 1, 14), 14, True),
    ("P6 UI + export", date(2027, 1, 28), 11, True),
    ("P7 Evaluation", date(2027, 2, 1), 19, True),
    ("Build buffer", date(2027, 2, 20), 7, False),
    ("P8 Writing", date(2027, 2, 27), 28, True),
    ("Writing buffer", date(2027, 3, 27), 14, False),
    ("Synthetic gold set", date(2027, 1, 4), 10, False),
    ("Chapters as you go", date(2026, 12, 17), 58, False),
]

CSS = """
@page { size: A4; margin: 16mm 14mm 18mm; }
body { font: 10pt/1.45 "Segoe UI", system-ui, sans-serif; color: #1E1B18; }
h1 { font: 600 22pt/1.15 Georgia, serif; margin: 0 0 4pt; }
h2 { font: 600 14pt/1.2 Georgia, serif; margin: 16pt 0 6pt; border-bottom: 1.5pt solid #6B123C; padding-bottom: 2pt; }
h3 { font: 600 11.5pt/1.2 Georgia, serif; margin: 12pt 0 4pt; break-after: avoid; }
p, li { margin: 3pt 0; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0; font-size: 8.8pt; break-inside: auto; }
th { text-align: left; background: #F6F1E6; border-bottom: 1pt solid #1E1B18; padding: 3pt 4pt; }
td { border-bottom: 0.5pt solid #E2DACB; padding: 3pt 4pt; vertical-align: top; }
tr { break-inside: avoid; }
code { font: 8.5pt "Cascadia Mono", Consolas, monospace; background: #F6F1E6; padding: 0 2pt; }
.gantt { margin: 8pt 0 4pt; font-size: 8pt; }
.row { display: flex; align-items: center; height: 15pt; }
.lab { width: 32mm; flex: none; }
.track { position: relative; flex: 1; height: 9pt; background: #F6F1E6; }
.bar { position: absolute; top: 0; height: 9pt; background: #8A837C; }
.bar.crit { background: #6B123C; }
.axis { display: flex; margin-left: 32mm; font-size: 7.5pt; color: #5A5048; position: relative; height: 11pt; }
.axis span { position: absolute; }
.legend { font-size: 8pt; color: #5A5048; }
.sw { display: inline-block; width: 10pt; height: 7pt; vertical-align: middle; margin: 0 3pt 0 8pt; }
.foot { margin-top: 14pt; font-size: 8pt; color: #5A5048; }
"""


def gantt() -> str:
    total = (END - START).days + 1
    rows = []
    for label, start, days, crit in PHASES:
        left = (start - START).days / total * 100
        width = days / total * 100
        cls = "bar crit" if crit else "bar"
        end = start + timedelta(days=days - 1)
        rows.append(
            f'<div class="row"><div class="lab">{label}</div><div class="track">'
            f'<div class="{cls}" style="left:{left:.2f}%;width:{width:.2f}%" '
            f'title="{start} → {end}"></div></div></div>'
        )
    ticks = []
    d = date(START.year, START.month, 1)
    while d <= END:
        if d >= START:
            pos = (d - START).days / total * 100
            ticks.append(f'<span style="left:{pos:.2f}%">{d:%b %Y}</span>')
        d = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    legend = (
        '<p class="legend"><span class="sw" style="background:#6B123C"></span>critical path'
        '<span class="sw" style="background:#8A837C"></span>other work · code freeze 2027-02-26 · submission 2027-04-09</p>'
    )
    return (
        f'<div class="gantt">{"".join(rows)}<div class="axis">{"".join(ticks)}</div>{legend}</div>'
    )


def render(md_path: Path, title: str, out_stem: str) -> Path:
    text = md_path.read_text(encoding="utf-8")
    text = re.sub(r"```mermaid.*?```", "GANTT_PLACEHOLDER", text, flags=re.S)
    body = markdown.markdown(text, extensions=["tables", "sane_lists"])
    body = body.replace("<p>GANTT_PLACEHOLDER</p>", gantt())
    html = (
        f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{title}</title>'
        f"<style>{CSS}</style></head><body>{body}"
        f'<p class="foot">Proebezeit · generated from {md_path.name}</p></body></html>'
    )
    OUT.mkdir(parents=True, exist_ok=True)
    html_path = OUT / f"{out_stem}.html"
    html_path.write_text(html, encoding="utf-8")
    pdf_path = OUT / f"{out_stem}.pdf"
    subprocess.run(
        [
            CHROME,
            "--headless=new",
            "--disable-gpu",
            "--no-pdf-header-footer",
            f"--print-to-pdf={pdf_path}",
            html_path.as_uri(),
        ],
        check=True,
        capture_output=True,
        timeout=120,
    )
    return pdf_path


if __name__ == "__main__":
    for md, title, stem in [
        (ROOT / "docs" / "06_roadmap.md", "Proebezeit — Roadmap", "Proebezeit_Roadmap"),
        (
            ROOT / "docs" / "08_learning_list.md",
            "Proebezeit — Learning list",
            "Proebezeit_Learning_List",
        ),
    ]:
        print(render(md, title, stem))
