#!/usr/bin/env python3
"""docs/REPORT.md → docs/report/REPORT.html → docs/REPORT.pdf (A4).

내용은 REPORT.md 하나에서 나오므로 PDF와 Markdown이 같다. 표지의 학번·이름은
docs/report/cover.local.json(커밋하지 않음)에서 읽는다. 없으면 여기에_... 로 둔다.
PDF 변환에는 Playwright(Chromium)가 필요하다: node scripts/report-pdf.js
"""
import html, json, pathlib, re, subprocess, sys
import markdown

ROOT = pathlib.Path(__file__).resolve().parent.parent
md = (ROOT / "docs/REPORT.md").read_text()
md = re.sub(r"<!--.*?-->\n?", "", md, flags=re.S)
title = md.splitlines()[0].lstrip("# ").strip()
body_md = "\n".join(md.splitlines()[1:])

cover_file = ROOT / "docs/report/cover.local.json"
cover = {"course": "인프라 설계 및 구축", "term": "2026학년도 2학기", "class": "여기에_분반",
         "major": "여기에_전공", "id": "여기에_학번", "name": "여기에_이름"}
if cover_file.exists():
    cover.update(json.loads(cover_file.read_text()))

body = markdown.markdown(body_md, extensions=["tables", "fenced_code", "sane_lists"])
# 문단 하나짜리 이미지 → 그림 + 캡션(alt). 경로는 docs/ 기준이므로 report/에서 한 단계 더 올라간다.
def fig(m):
    src, alt = m.group(2), html.unescape(m.group(1))
    return f'<figure><img src="../{src}"><figcaption>{html.escape(alt)}</figcaption></figure>'
body = re.sub(r'<p><img alt="([^"]*)" src="([^"]+)"\s*/?></p>', fig, body)
# 코드 블록 바로 뒤의 기울임 한 줄은 출처 표시
body = re.sub(r'</pre>\s*<p><em>(.*?)</em></p>', r'</pre><p class="src">\1</p>', body)
body = body.replace('<div class="pb"></div>', '<div class="pb"></div>')

page = f"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><title>{html.escape(title)}</title>
<link rel="stylesheet" href="report.css"></head><body>
<section class="cover"><h1>{html.escape(title)}</h1>
<p>수업명: {cover['course']} ({cover['term']}) 분반: {cover['class']}</p>
<p>전공 : {cover['major']} 학번 : {cover['id']} 이름 : {cover['name']}</p></section>
<main>{body}</main></body></html>"""
out = ROOT / "docs/report/REPORT.html"
out.write_text(page)
print("html:", out.relative_to(ROOT))
if "--html-only" not in sys.argv:
    subprocess.run(["node", str(ROOT / "scripts/report-pdf.js"), str(out), str(ROOT / "docs/REPORT.pdf")], check=True)
