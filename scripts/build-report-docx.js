// docs/REPORT.md → docs/REPORT.docx (Word, 편집용). PDF와 같은 내용·같은 형식(A4, Pretendard, 회색 머리글 표).
// 사용: node scripts/build-report-docx.js   (npm 패키지 docx 필요)
// 표지의 학번·이름은 docs/report/cover.local.json(커밋하지 않음)에서 읽는다.
const fs = require('fs');
const path = require('path');
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, Table, TableRow, TableCell, WidthType,
  BorderStyle, ShadingType, AlignmentType, ImageRun, PageBreak, LevelFormat, TableLayoutType,
} = require('docx');

const ROOT = path.resolve(__dirname, '..');
const DOCS = path.join(ROOT, 'docs');
let md = fs.readFileSync(path.join(DOCS, 'REPORT.md'), 'utf8').replace(/<!--[\s\S]*?-->\n?/g, '');
const lines = md.split('\n');
const title = lines.shift().replace(/^#\s*/, '').trim();

let cover = { course: '인프라 설계 및 구축', term: '2026학년도 2학기', class: '여기에_분반', major: '여기에_전공', id: '여기에_학번', name: '여기에_이름' };
const coverFile = path.join(DOCS, 'report/cover.local.json');
if (fs.existsSync(coverFile)) cover = { ...cover, ...JSON.parse(fs.readFileSync(coverFile, 'utf8')) };

// 한글은 eastAsia 글꼴로 그려지므로 네 가지 모두 지정한다(빠지면 한글이 대체 글꼴·빈칸으로 나온다)
const F = (n) => ({ ascii: n, eastAsia: n, hAnsi: n, cs: n });
const FONT = F('Pretendard');
const MONO = { ascii: 'Menlo', eastAsia: 'Pretendard', hAnsi: 'Menlo', cs: 'Menlo' };
const CONTENT_W = 9524; // A4 210mm - 좌우 21mm = 168mm (DXA)
const BODY = 21;        // 10.5pt (half-points)

// 인라인: **굵게**, `코드`, *기울임*
function runs(text, base = {}) {
  const out = [];
  const re = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*\s][^*]*\*)/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), ...base }));
    const t = m[0];
    if (t.startsWith('**')) out.push(new TextRun({ text: t.slice(2, -2), ...base, bold: true }));
    else if (t.startsWith('`')) out.push(new TextRun({ text: t.slice(1, -1), ...base, font: MONO, size: (base.size || BODY) - 3, shading: { type: ShadingType.CLEAR, fill: 'F2F2F2', color: 'auto' } }));
    else out.push(new TextRun({ text: t.slice(1, -1), ...base, italics: true }));
    last = m.index + t.length;
  }
  if (last < text.length) out.push(new TextRun({ text: text.slice(last), ...base }));
  return out;
}

function pngSize(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20), data: b };
}

const border = { style: BorderStyle.SINGLE, size: 6, color: '222222' };
const borders = { top: border, bottom: border, left: border, right: border };

function table(rows) {
  const cells = rows.map(r => r.replace(/^\||\|$/g, '').split('|').map(c => c.trim()));
  const header = cells[0];
  const body = cells.slice(2);
  const n = header.length;
  // 열 너비: 열마다 가장 긴 글자 수 비례(짧은 열 최소 보장)
  // 한글은 영문의 약 2배 폭으로 센다. 제목 칸이 쪼개지지 않게 머리글 폭은 꼭 확보한다
  const vw = (t) => [...(t || '').replace(/[*`]/g, '')].reduce((a, ch) => a + (ch.charCodeAt(0) > 0x2e80 ? 1.8 : 1), 0);
  const len = Array.from({ length: n }, (_, i) =>
    Math.max(vw(header[i]) + 2, ...body.map(r => Math.min(vw(r[i]), 50))));
  const weight = len.map(l => Math.max(l, 9));
  const sum = weight.reduce((a, b) => a + b, 0);
  const widths = weight.map(w => Math.floor(CONTENT_W * w / sum));
  widths[n - 1] += CONTENT_W - widths.reduce((a, b) => a + b, 0);
  const cell = (text, i, head) => new TableCell({
    width: { size: widths[i], type: WidthType.DXA },
    borders,
    shading: head ? { type: ShadingType.CLEAR, fill: 'D9D9D9', color: 'auto' } : undefined,
    margins: { top: 40, bottom: 40, left: 100, right: 100 },
    children: [new Paragraph({
      alignment: head ? AlignmentType.CENTER : AlignmentType.LEFT,
      spacing: { before: 0, after: 0, line: 276 },
      children: runs(text, { size: 19, bold: head || undefined }),
    })],
  });
  return new Table({
    width: { size: CONTENT_W, type: WidthType.DXA },
    columnWidths: widths,
    layout: TableLayoutType.FIXED,
    rows: [
      new TableRow({ tableHeader: true, cantSplit: true, children: header.map((h, i) => cell(h, i, true)) }),
      ...body.map(r => new TableRow({ cantSplit: true, children: Array.from({ length: n }, (_, i) => cell(r[i] || '', i, false)) })),
    ],
  });
}

const children = [];
// 표지
children.push(new Paragraph({ spacing: { before: 4200, after: 600 }, alignment: AlignmentType.CENTER, children: [new TextRun({ text: title, bold: true, size: 54 })] }));
children.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 60 }, children: [new TextRun({ text: `수업명: ${cover.course} (${cover.term}) 분반: ${cover.class}`, size: 22 })] }));
children.push(new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: `전공 : ${cover.major} 학번 : ${cover.id} 이름 : ${cover.name}`, size: 22 })] }));
children.push(new Paragraph({ children: [new PageBreak()] }));

let listInstance = 0;
let i = 0;
let afterTableOrFigure = false;
const space = () => { if (afterTableOrFigure) { children.push(new Paragraph({ spacing: { before: 0, after: 0 }, children: [] })); } afterTableOrFigure = false; };
while (i < lines.length) {
  const line = lines[i];
  if (!line.trim()) { i++; continue; }
  if (line.trim() === '<div class="pb"></div>') { children.push(new Paragraph({ children: [new PageBreak()] })); i++; continue; }
  let h = line.match(/^(#{2,4})\s+(.*)$/);
  if (h) {
    const level = { 2: HeadingLevel.HEADING_1, 3: HeadingLevel.HEADING_2, 4: HeadingLevel.HEADING_3 }[h[1].length];
    children.push(new Paragraph({ heading: level, children: runs(h[2]) }));
    afterTableOrFigure = false; i++; continue;
  }
  if (line.startsWith('```')) {
    const lang = line.slice(3).trim();
    const code = [];
    i++;
    while (i < lines.length && !lines[i].startsWith('```')) code.push(lines[i++]);
    i++;
    const term = lang === 'console';
    const base = { font: MONO, size: 15, color: term ? 'D6DEEB' : '111111' };
    children.push(new Paragraph({
      spacing: { before: 120, after: 0, line: 252 },
      shading: term ? { type: ShadingType.CLEAR, fill: '1E1E2E', color: 'auto' } : undefined,
      keepLines: true,
      children: code.map((c, k) => new TextRun({ text: c || ' ', ...base, break: k ? 1 : 0 })),
    }));
    // 바로 뒤의 *출처* 한 줄
    let j = i; while (j < lines.length && !lines[j].trim()) j++;
    const src = lines[j] && lines[j].match(/^\*(.+)\*$/);
    if (src) {
      children.push(new Paragraph({ spacing: { before: 20, after: 160 }, children: [new TextRun({ text: src[1], font: MONO, size: 15, color: '333333' })] }));
      i = j + 1;
    }
    afterTableOrFigure = false;
    continue;
  }
  const img = line.match(/^!\[(.*)\]\((.+)\)\s*$/);
  if (img) {
    const file = path.resolve(DOCS, img[2]);
    const { w, h: ih, data } = pngSize(file);
    const width = 635; // 본문 폭(px, 96dpi)
    children.push(new Paragraph({ spacing: { before: 120, after: 40 }, keepNext: true, alignment: AlignmentType.CENTER,
      children: [new ImageRun({ type: 'png', data, transformation: { width, height: Math.round(width * ih / w) } })] }));
    children.push(new Paragraph({ spacing: { after: 160 }, children: runs(img[1]) }));
    i++; continue;
  }
  if (line.startsWith('|')) {
    const rows = [];
    while (i < lines.length && lines[i].startsWith('|')) rows.push(lines[i++]);
    space();
    children.push(table(rows));
    afterTableOrFigure = true;
    continue;
  }
  if (/^(- |\d+\. )/.test(line)) {
    const ordered = /^\d+\. /.test(line);
    listInstance++;
    while (i < lines.length && /^(- |\d+\. )/.test(lines[i])) {
      const text = lines[i].replace(/^(- |\d+\. )/, '');
      children.push(new Paragraph({
        numbering: { reference: ordered ? 'num' : 'bullet', level: 0, instance: listInstance },
        spacing: { after: 40 },
        children: runs(text),
      }));
      i++;
    }
    afterTableOrFigure = false;
    continue;
  }
  // 문단: 빈 줄까지 이어 붙인다
  const para = [];
  while (i < lines.length && lines[i].trim() && !/^(#{2,4} |```|\||!\[|- |\d+\. |<div)/.test(lines[i])) para.push(lines[i++].trim());
  if (!para.length) { i++; continue; }
  space();
  children.push(new Paragraph({ children: runs(para.join(' ')) }));
}

const doc = new Document({
  creator: cover.name,
  title,
  styles: {
    default: { document: { run: { font: FONT, size: BODY }, paragraph: { spacing: { after: 80, line: 330 } } } },
    paragraphStyles: [
      { id: 'Heading1', name: 'Heading 1', basedOn: 'Normal', next: 'Normal', quickFormat: true,
        run: { font: FONT, size: 30, bold: true }, paragraph: { spacing: { before: 360, after: 160 }, indent: { left: 340 }, keepNext: true, outlineLevel: 0 } },
      { id: 'Heading2', name: 'Heading 2', basedOn: 'Normal', next: 'Normal', quickFormat: true,
        run: { font: FONT, size: 26, bold: true }, paragraph: { spacing: { before: 280, after: 100 }, indent: { left: 60 }, keepNext: true, outlineLevel: 1 } },
      { id: 'Heading3', name: 'Heading 3', basedOn: 'Normal', next: 'Normal', quickFormat: true,
        run: { font: FONT, size: 23, bold: true }, paragraph: { spacing: { before: 220, after: 80 }, indent: { left: 110 }, keepNext: true, outlineLevel: 2 } },
    ],
  },
  numbering: {
    config: [
      { reference: 'bullet', levels: [{ level: 0, format: LevelFormat.BULLET, text: '•', alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 400, hanging: 260 } } } }] },
      { reference: 'num', levels: [{ level: 0, format: LevelFormat.DECIMAL, text: '%1.', alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 400, hanging: 300 } } } }] },
    ],
  },
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1361, bottom: 1247, left: 1191, right: 1191 } } },
    children,
  }],
});

Packer.toBuffer(doc).then(buf => {
  const out = path.join(DOCS, 'REPORT.docx');
  fs.writeFileSync(out, buf);
  console.log('docx:', path.relative(ROOT, out));
});
