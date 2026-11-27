"""Check that the two Part B chapters keep the Part A layout.

Run after `python3 tools/build_part_b_report.py`:

    python3 tools/check_part_b_report.py

Exits non-zero if a page size, margin, font, size, table rule or column width
drifts from the reference (report--partA.docx): A4, 3.17/2.54 cm margins,
Times New Roman + DengXian, 11 pt body, 12 pt chapter title, 10.5 pt section
headings, 9 pt captions, three-line tables inside the 14.66 cm text block.
"""

import pathlib
import sys

from docx import Document
from docx.oxml.ns import qn

EXPECTED_SIZES = {(12.0, True): 1, (10.5, True): 6, (11.0, False): 33, (9.0, True): 6}
TEXT_WIDTH_CM = 21.0 - 2 * 3.17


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

    sizes = {}
    for paragraph in doc.paragraphs:
        for run in paragraph.runs:
            key = (run.font.size.pt if run.font.size else None, bool(run.font.bold))
            sizes[key] = sizes.get(key, 0) + 1
    if sizes != EXPECTED_SIZES:
        problems.append("run sizes %s" % (sizes,))

    for paragraph in doc.paragraphs:
        fonts = paragraph.runs[0]._element.rPr.rFonts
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

    return problems, len(doc.paragraphs), len(doc.tables)


def main():
    root = pathlib.Path(__file__).resolve().parent.parent
    failed = False
    for name in ("report--partB.docx", "report--partB-zh.docx"):
        path = root / name
        if not path.exists():
            print("MISSING %s" % name)
            failed = True
            continue
        problems, paragraphs, tables = check(path)
        if problems:
            failed = True
            print("FAIL %s" % name)
            for problem in problems:
                print("     %s" % problem)
        else:
            print("ok   %s (%d paragraphs, %d tables)" % (name, paragraphs, tables))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
