"""Check that the two Part B chapters keep the Part A layout.

Run after `python3 tools/build_part_b_report.py`:

    python3 tools/check_part_b_report.py

Exits non-zero if a page size, margin, font, size, table rule or column width
drifts from the reference (report--partA.docx): A4, 3.17/2.54 cm margins,
Times New Roman + DengXian, 11 pt body, 12 pt chapter title, 10.5 pt section
headings, 9 pt captions, three-line tables inside the 14.66 cm text block.
It also checks the structure the course asks for: two chapter headings, "5."
followed by "6.", sections numbered 1..n inside each chapter, table and figure
numbers running 1..n per chapter, and every in-text reference ("Table 6.1",
"Figure 5.1", "section 5.4", "5.4 节") resolving to a caption or a heading.
"""

import pathlib
import re
import sys

from docx import Document
from docx.oxml.ns import qn

CHAPTER_PT, SECTION_PT, BODY_PT, CAPTION_PT = 12.0, 10.5, 11.0, 9.0
ALLOWED_SIZES = {
    (CHAPTER_PT, True): "chapter",
    (SECTION_PT, True): "section",
    (BODY_PT, False): "body",
    (CAPTION_PT, True): "caption",
}
TEXT_WIDTH_CM = 21.0 - 2 * 3.17
SECTION_HEADING = re.compile(r"^(\d+)\.(\d+)\s")
FLOAT_LABEL = re.compile(r"(Table|Figure|表|图)\s*(\d+)\.(\d+)")
SECTION_REF_EN = re.compile(r"section\s+(\d+)\.(\d+)")
SECTION_REF_ZH = re.compile(r"(\d+)\.(\d+)\s*节")


def check(path):
    problems = []
    doc = Document(str(path))
    section = doc.sections[0]

    if (round(section.page_width.cm, 2), round(section.page_height.cm, 2)) != (21.0, 29.7):
        problems.append("page is not A4")
    margins = tuple(round(m.cm, 2) for m in (
        section.left_margin, section.right_margin,
        section.top_margin, section.bottom_margin))
    if margins != (3.17, 3.17, 2.54, 2.54):
        problems.append("margins %s" % (margins,))

    sizes, chapters, sections, captions = {}, [], [], []
    for paragraph in doc.paragraphs:
        for run in paragraph.runs:
            element = run._element
            if element.rPr is None or element.rPr.rFonts is None:
                continue  # picture run: no text, no font
            key = (run.font.size.pt if run.font.size else None, bool(run.font.bold))
            sizes[key] = sizes.get(key, 0) + 1
            if key == (CHAPTER_PT, True):
                chapters.append(paragraph.text or "")
            elif key == (SECTION_PT, True):
                sections.append(paragraph.text or "")
            elif key == (CAPTION_PT, True):
                captions.append(paragraph.text or "")
    for key in sorted(sizes, key=lambda k: (k[1], -(k[0] or 0))):
        if key not in ALLOWED_SIZES:
            problems.append("unexpected run size %s x%d" % (key, sizes[key]))
    for key, label in ALLOWED_SIZES.items():
        if not sizes.get(key):
            problems.append("no %s run at %s" % (label, key))

    if len(chapters) != 2 or not chapters[0].startswith("5.") \
            or not chapters[1].startswith("6."):
        problems.append("chapter headings %r" % (chapters,))

    numbers = []
    for text in sections:
        match = SECTION_HEADING.match(text)
        if not match:
            problems.append("section heading without a number %r" % text[:40])
            continue
        numbers.append((int(match.group(1)), int(match.group(2))))
    if not numbers:
        problems.append("no section headings")
    for chapter in sorted({c for c, _ in numbers}):
        minors = [n for c, n in numbers if c == chapter]
        if minors != list(range(1, len(minors) + 1)):
            problems.append("sections of chapter %d number %r" % (chapter, minors))

    labels, floats = [], set()
    for text in captions:
        match = FLOAT_LABEL.match(text)
        if not match:
            problems.append("caption without a number %r" % text[:40])
            continue
        kind, chapter, minor = match.group(1), int(match.group(2)), int(match.group(3))
        labels.append((kind, chapter, minor))
        floats.add((chapter, minor))
    for kind in sorted({k for k, _, _ in labels}):
        for chapter in sorted({c for k, c, _ in labels if k == kind}):
            minors = [n for k, c, n in labels if k == kind and c == chapter]
            if minors != list(range(1, len(minors) + 1)):
                problems.append("%s numbering in chapter %d is %r"
                                % (kind, chapter, minors))

    text = "\n".join([p.text for p in doc.paragraphs] +
                     [c.text for t in doc.tables for r in t.rows for c in r.cells])
    for kind, chapter, minor in FLOAT_LABEL.findall(text):
        if (int(chapter), int(minor)) not in floats:
            problems.append("reference to %s %s.%s has no caption"
                            % (kind, chapter, minor))
    refs = SECTION_REF_EN.findall(text) + SECTION_REF_ZH.findall(text)
    for chapter, minor in refs:
        if (int(chapter), int(minor)) not in set(numbers):
            problems.append("reference to section %s.%s that does not exist"
                            % (chapter, minor))

    for paragraph in doc.paragraphs:
        if not paragraph.runs:
            continue
        element = paragraph.runs[0]._element
        if element.rPr is None or element.rPr.rFonts is None:
            continue
        fonts = element.rPr.rFonts
        if fonts.get(qn("w:ascii")) != "Times New Roman":
            problems.append("latin font %r" % fonts.get(qn("w:ascii")))
            break
        if fonts.get(qn("w:eastAsia")) != "等线":
            problems.append("east asian font %r" % fonts.get(qn("w:eastAsia")))
            break
        if paragraph.paragraph_format.line_spacing != 1.5:
            problems.append("line spacing %r" % paragraph.paragraph_format.line_spacing)
            break

    for index, table in enumerate(doc.tables, start=1):
        header = table.cell(0, 0)._tc.find(qn("w:tcPr")).find(qn("w:tcBorders"))
        rules = {e.tag.split("}")[1]: e.get(qn("w:sz")) for e in header}
        if rules.get("top") != "12" or rules.get("bottom") != "6":
            problems.append("table %d header rules %s" % (index, rules))
        last = table.cell(len(table.rows) - 1, 0)._tc.find(qn("w:tcPr")).find(
            qn("w:tcBorders"))
        bottom = {e.tag.split("}")[1]: e.get(qn("w:sz")) for e in last}.get("bottom")
        if bottom != "12":
            problems.append("table %d closing rule %r" % (index, bottom))
        width = sum(c.width.cm for c in table.rows[0].cells)
        if width > TEXT_WIDTH_CM + 0.05:
            problems.append("table %d is %.1f cm wide" % (index, width))
        if len(table.rows) < 2:
            problems.append("table %d has no data rows" % index)

    pictures = sum(1 for shape in doc.inline_shapes)
    return problems, len(doc.paragraphs), len(doc.tables), pictures


def main():
    root = pathlib.Path(__file__).resolve().parent.parent
    failed = False
    for name in ("PartB-chapter-en.docx", "PartB-chapter-zh.docx"):
        path = root / "report" / name
        if not path.exists():
            print("MISSING %s" % name)
            failed = True
            continue
        problems, paragraphs, tables, pictures = check(path)
        if problems:
            failed = True
            print("FAIL %s" % name)
            for problem in problems:
                print("     %s" % problem)
        else:
            print("ok   %s (%d paragraphs, %d tables, %d figures)"
                  % (name, paragraphs, tables, pictures))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
