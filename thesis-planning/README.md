# Planning documents

Sources for `Thesis_Expose_Revised.pdf` and `Thesis_Implementation_Plan.pdf` (one folder up).
Baseline frozen on 17 December 2026. From here on, change them only because of experiment results or real build problems.

| File | What it is |
|---|---|
| `expose.md` | Exposé text. Cite with `[@key]`; numbers are added in order of first use. `@@LAYS@@` marks Figure 2. |
| `references.json` | One IEEE entry per key. The build stops if a key is missing or never cited. |
| `layouts_figure.html` | The drawing of layouts A to D (Figure 2). |
| `plan.md` | Implementation plan text. |
| `build.py` | Turns both files into PDFs with headless Chrome. |

## Rebuild

Needs Python with the `markdown` package and Google Chrome at its default path.

```powershell
python planning\build.py
```

Run it from the Proebezeit V1 folder. It overwrites both PDFs there. To build somewhere else instead, add a folder: `python planning\build.py C:\path\to\folder`.

After a rebuild, open both PDFs and check that no table, code block or figure is cut badly across pages.

`sample_size_check.py` (one folder up) recreates the sample-size table in the exposé. It needs NumPy and takes a few minutes.
