#!/usr/bin/env python3
"""docs/REPORT.md를 docs/REPORT.pdf로 조판한다.

- 내용은 REPORT.md 하나에서 나온다(과제: PDF와 MD 내용 동일).
- 글꼴: Pretendard(OFL). PRETENDARD_DIR에 woff2 폴더 경로를 준다.
  예) npm pack pretendard && tar xzf pretendard-*.tgz
      PRETENDARD_DIR=$PWD/package/dist/web/static/woff2
- 필요: python markdown, node + playwright(chromium)

사용: PRETENDARD_DIR=... python3 scripts/build-report.py
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SRC = DOCS / "REPORT.md"
OUT = DOCS / "REPORT.pdf"
FONT_DIR = Path(os.environ.get("PRETENDARD_DIR", ""))

FONT_WEIGHTS = {"Light": 300, "Regular": 400, "Medium": 500, "SemiBold": 600, "Bold": 700, "ExtraBold": 800}

CSS = """
@page { size: A4; margin: 22mm 20mm 20mm 20mm; }
html { font-family: Pretendard, sans-serif; font-size: 10.4pt; color: #111; }
body { margin: 0; line-height: 1.78; word-break: keep-all; overflow-wrap: break-word; }
.cover { height: 247mm; display: flex; flex-direction: column; justify-content: center; align-items: center; page-break-after: always; }
.cover h1 { font-size: 25pt; font-weight: 800; text-align: center; line-height: 1.45; margin: 0 0 18mm 0; }
.cover p { margin: 1.5mm 0; font-size: 10.5pt; text-align: center; }
h2 { font-size: 13.5pt; font-weight: 800; margin: 7mm 0 2.5mm 5mm; break-after: avoid; }
h3 { font-size: 11pt; font-weight: 700; margin: 5mm 0 1.5mm 1mm; break-after: avoid; }
p { margin: 0 0 2mm 0; text-indent: 0.6em; text-align: justify; }
p.caption { text-indent: 0; font-size: 9.4pt; color: #222; margin: 1.5mm 0 4mm 0; text-align: left; }
strong { font-weight: 700; }
table { width: 100%; border-collapse: collapse; margin: 2mm 0 3.5mm 0; font-size: 9.3pt; line-height: 1.55; break-inside: auto; }
tr { break-inside: avoid; }
th { background: #e3e3e3; font-weight: 700; text-align: center; border: 1px solid #333; padding: 1.2mm 2mm; }
td { border: 1px solid #333; padding: 1.2mm 2mm; vertical-align: middle; }
td:first-child { text-align: center; }
pre { background: #f5f5f5; border: 1px solid #ddd; padding: 2.5mm 3.5mm; font-size: 8.6pt; line-height: 1.5; margin: 1.5mm 0 3mm 0; white-space: pre-wrap; break-inside: avoid; }
code { font-family: 'JetBrains Mono', 'DejaVu Sans Mono', Pretendard, monospace; font-size: 0.92em; }
p code, td code, li code { background: #f1f1f1; padding: 0 0.6mm; border-radius: 1mm; }
.figure { margin: 3mm 0 0 0; text-align: center; break-inside: avoid; }
.figure svg, .figure img { width: 100%; height: auto; }
.figure.png img { border: 1px solid #ccc; }
.fig-block { break-inside: avoid; }
ul, ol { margin: 0 0 2mm 0; padding-left: 6mm; }
"""


def font_faces() -> str:
    if not FONT_DIR.is_dir():
        sys.exit("PRETENDARD_DIR가 없다. 스크립트 머리말을 본다.")
    faces = []
    for name, weight in FONT_WEIGHTS.items():
        path = FONT_DIR / f"Pretendard-{name}.woff2"
        faces.append(f"@font-face{{font-family:Pretendard;src:url('{path.as_uri()}');font-weight:{weight};}}")
    return "\n".join(faces)


def split_cover(md_text: str):
    lines = md_text.splitlines()
    title = lines[0].lstrip("# ").strip()
    meta = []
    i = 1
    while i < len(lines) and not lines[i].startswith("## "):
        if lines[i].strip():
            meta.append(lines[i].strip())
        i += 1
    return title, meta, "\n".join(lines[i:])


def inline_figures(html: str) -> str:
    def replace_img(match):
        src = match.group(1)
        path = (DOCS / src).resolve()
        if path.suffix == ".svg":
            svg = path.read_text(encoding="utf-8")
            svg = re.sub(r"<\?xml[^>]*>", "", svg)
            return f'<div class="figure">{svg}</div>'
        return f'<div class="figure png"><img src="{path.as_uri()}"></div>'

    html = re.sub(r'<p><img alt="[^"]*" src="([^"]+)" ?/?></p>', replace_img, html)
    html = re.sub(r"<p>(그림 \d+\.)", r'<p class="caption"><strong>\1</strong>', html)
    # 그림과 캡션을 한 덩어리로 묶어 페이지가 갈리지 않게 한다
    html = re.sub(r'(<div class="figure[^"]*">.*?</div>)\s*(<p class="caption">.*?</p>)',
                  r'<div class="fig-block">\1\2</div>', html, flags=re.S)
    return html


def build_html() -> str:
    title, meta, body_md = split_cover(SRC.read_text(encoding="utf-8"))
    body = markdown.markdown(body_md, extensions=["tables", "fenced_code"])
    body = inline_figures(body)
    title_html = title.replace(" 서버 ", " 서버<br>", 1) if len(title) > 14 else title
    cover = f'<section class="cover"><h1>{title_html}</h1>' + "".join(f"<p>{m}</p>" for m in meta) + "</section>"
    return f"<!DOCTYPE html><html lang='ko'><head><meta charset='utf-8'><style>{font_faces()}{CSS}</style></head><body>{cover}{body}</body></html>"


NODE_SCRIPT = r"""
const { chromium } = require('playwright');
(async () => {
  const [html, pdf] = process.argv.slice(2);
  const b = await chromium.launch();
  const p = await b.newPage();
  await p.goto('file://' + html, { waitUntil: 'load' });
  await p.evaluate(() => document.fonts.ready);
  await p.pdf({ path: pdf, format: 'A4', printBackground: true, displayHeaderFooter: true,
    headerTemplate: '<span></span>',
    footerTemplate: '<div style="width:100%;text-align:center;font-size:8pt;color:#666;"><span class="pageNumber"></span></div>',
    margin: { top: '22mm', bottom: '20mm', left: '20mm', right: '20mm' } });
  await b.close();
})();
"""


def main():
    with tempfile.TemporaryDirectory() as tmp:
        html_path = Path(tmp) / "report.html"
        html_path.write_text(build_html(), encoding="utf-8")
        js = Path(tmp) / "pdf.js"
        js.write_text(NODE_SCRIPT, encoding="utf-8")
        subprocess.run(["node", str(js), str(html_path), str(OUT)], check=True)
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
