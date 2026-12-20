"""Builds Thesis_Expose_Revised.pdf, Thesis_Implementation_Plan.pdf and Praxisprojekt_Audit.pdf. See README.md."""
import json,re,subprocess,sys,tempfile
from pathlib import Path
import markdown
S=Path(__file__).parent
OUT=Path(sys.argv[1]) if len(sys.argv)>1 else S.parent
OUT.mkdir(parents=True,exist_ok=True)
CHROME=r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PROFILE=tempfile.mkdtemp(prefix="thesis-pdf-")


def number_references():
    """Turn [@key] into [1], [2] ... in order of first use, insert the layout figure and append the reference list."""
    refs=json.loads((S/"references.json").read_text(encoding="utf-8"))
    s=(S/"expose.md").read_text(encoding="utf-8")
    lays=(S/"layouts_figure.html").read_text(encoding="utf-8")
    s=s.replace("@@LAYS@@",lays+'<p class="cap">Figure 2. The four layouts. Layout D is never used for tuning, to test whether P1 works on an unfamiliar design.</p>')
    order=[]
    for k in re.findall(r"\[@(\w+)\]",s):
        if k not in order: order.append(k)
    missing=set(order)-set(refs); unused=set(refs)-set(order)
    assert not missing and not unused, f"missing {missing}, unused {unused}"
    s=re.sub(r"\[@(\w+)\]",lambda m:f"[{order.index(m[1])+1}]",s).rstrip()
    s+='\n\n## References\n\n<div class="refs" markdown="1">\n\n'+"\n\n".join(f"[{i+1}] {refs[k]}" for i,k in enumerate(order))+"\n\n</div>\n"
    return s

CSS="""
@page{size:A4;margin:22mm 20mm 20mm;@bottom-left{content:"FOOT";font:8pt Georgia,serif;color:#5b6b7b}@bottom-right{content:counter(page) " / " counter(pages);font:8pt Georgia,serif;color:#5b6b7b}}
body{font:10.5pt/1.45 "Times New Roman",serif;color:#1b2430;margin:0}
h1{font-size:22pt;line-height:1.2;color:#152c45;margin:4pt 0 6pt}h2{font-size:14.5pt;color:#152c45;margin:18pt 0 6pt;break-after:avoid}
h3{font-size:11.5pt;color:#00695c;margin:12pt 0 4pt;break-after:avoid}p{margin:0 0 7pt;orphans:3;widows:3}
.kick{font-size:9pt;font-weight:bold;color:#00695c;border-bottom:1.2pt solid #00695c;padding-bottom:5pt;margin-bottom:12pt}
.meta{color:#4a5b6b;margin-bottom:4pt}
table{border-collapse:collapse;width:100%;margin:6pt 0 11pt;font-size:9.6pt;line-height:1.35}
th{background:#152c45;color:#fff;text-align:left;padding:4.5pt 7pt}td{padding:4.5pt 7pt;vertical-align:top;border-bottom:.5pt solid #d3dbe3}
tr{break-inside:avoid}thead{display:table-header-group}
.box{background:#e4f2ef;border-left:3pt solid #00695c;padding:8pt 11pt;margin:10pt 0;break-inside:avoid}
pre{background:#f3f5f8;padding:8pt 10pt;font:8pt/1.35 Consolas,monospace;white-space:pre-wrap;margin:6pt 0 11pt}code{font-family:Consolas,monospace;font-size:.9em}
ul,ol{margin:0 0 8pt;padding-left:18pt}li{margin-bottom:2.5pt}
.flow{display:flex;align-items:center;gap:5pt;margin:8pt 0 4pt;break-inside:avoid}.flow span{flex:1;background:#eef2f7;border:.5pt solid #b9c5d1;padding:8pt 4pt;text-align:center;font-size:9pt;line-height:1.25}.flow i{color:#00695c;font-style:normal}
.lays{display:grid;grid-template-columns:repeat(4,1fr);gap:12pt;text-align:center;font-size:9pt;line-height:1.3;margin:8pt 0 4pt;break-inside:avoid}.lays svg{width:70pt;display:block;margin:0 auto 4pt}.lays rect{fill:#b9c5d1}.lays .p{fill:#fff;stroke:#7b8a99}.lays .h{fill:#152c45}.lays .s{fill:#5fa89d}
td:first-child strong{white-space:nowrap}
.wire{background:#0c1020;color:#f6f7fb;font:8.5pt/1.4 Arial,sans-serif;padding:9pt;break-inside:avoid;margin:8pt 0 4pt}.w1{font-weight:bold;margin-bottom:6pt}.wr{display:grid;grid-template-columns:1fr 1.25fr 1.25fr;gap:6pt}.wr>div,.wb{background:#171b2e;border:.5pt solid #343a55;padding:6pt}.wb{margin-top:6pt}.wc{display:grid;grid-template-columns:repeat(6,1fr);gap:5pt;margin-top:6pt}.wc div{background:#171b2e;border:.5pt solid #343a55;height:42pt;padding:5pt;font-size:8pt}.wc .on{border:1.5pt solid #26d7c4}.wire mark{background:#26d7c4;color:#0c1020}
table,pre:not(:has(.language-python)){break-inside:avoid}p:has(+.eq),.eq,.flow,.wire,.lays,p:has(+table),p:has(+pre){break-after:avoid}
table:has(tbody tr:nth-child(6)){break-inside:auto}tbody tr:first-child,tbody tr:nth-last-child(2){break-after:avoid}
.cap{font-size:9pt;color:#4a5b6b;margin-bottom:10pt}.eq{text-align:center;font-size:12pt}.refs p{font-size:9.2pt;line-height:1.35;padding-left:18pt;text-indent:-18pt;overflow-wrap:anywhere}
"""
def make(src,out,head,foot,title):
    text=number_references() if src=="expose.md" else (S/src).read_text(encoding="utf-8")
    body=markdown.markdown(text,extensions=["tables","fenced_code","md_in_html","sane_lists","smarty"])
    h=f'<!doctype html><html lang="en"><meta charset="utf-8"><title>{title}</title><style>{CSS.replace("FOOT",foot)}</style>{head}{body}</html>'
    f=Path(PROFILE)/(out+".html"); f.write_text(h,encoding="utf-8")
    subprocess.run([CHROME,"--headless=new","--disable-gpu",f"--user-data-dir={PROFILE}","--no-pdf-header-footer",f"--print-to-pdf={OUT/(out+'.pdf')}",f.as_uri()],check=True,capture_output=True,timeout=120)
K='<div class="kick">HSD &nbsp;/&nbsp; ELECTRICAL ENGINEERING &amp; INFORMATION TECHNOLOGY &nbsp;/&nbsp; B.ENG. PO22</div>'
make("expose.md","Thesis_Expose_Revised",K+'<h1>A Comparative Evaluation of AI-Based Competency Extraction from CVs Using Layout-Aware Preprocessing and Deterministic Validation</h1><p class="meta">Application to Pull-Based Kanban Simulation</p><p class="meta"><b>Ronan Danial Bin Mohd Hafiz Chai</b><br>Hochschule Düsseldorf, B.Eng. Elektro- und Informationstechnik, PO22<br>Proposed supervisor: Prof. Pedram Nazari<br>Bachelor\'s thesis exposé, 17 December 2026</p>',"Bachelor's thesis exposé, 17 December 2026","Bachelor's thesis exposé")
make("plan.md","Thesis_Implementation_Plan",K,"Implementation plan, 17 December 2026","Thesis implementation plan")
make("audit.md","Praxisprojekt_Audit",K,"Praxisprojekt audit, 19 December 2026","Praxisprojekt audit")
print("built in",OUT)
