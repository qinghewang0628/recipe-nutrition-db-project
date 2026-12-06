"""Build the Part B half of the group report as a .docx, in English and Chinese.

Two chapters, in the order the course asks for a database report:

    chapter 5   database design - design goals, the ER model, the relational
                schema with its normal-form argument, the physical design
                (types, keys, constraints, deliberate redundancy), the data
                dictionary and the index design
    chapter 6   query implementation and performance evaluation - the three
                core queries, the rebuild and its verification, the benchmark
                design, the measurements and the limitations

The layout is copied from the Part A chapter (report--partA.docx) so that the two
parts can be pasted into one document without restyling:

    A4, margins 3.17 cm (left/right) and 2.54 cm (top/bottom)
    body        Times New Roman + DengXian (等线), 11 pt, 1.5 line spacing,
                6 pt before and after, no first-line indent
    chapter     12 pt bold, 7 pt after
    section     10.5 pt bold, 6 pt after
    list        "(1)" style numbering, left indent 800 twips, hanging 440
    caption     centred, 9 pt bold, "Table 5.1<two spaces>title"
    figures     centred, caption below in the same 9 pt bold style
    tables      three-line tables: 1.5 pt rule above the header, 0.75 pt below
                it, 1.5 pt rule under the last row, no vertical rules,
                cell margins 60/120/30/120 twips, every cell centred

Usage:
    python3 tools/build_part_b_report.py
    python3 tools/check_part_b_report.py

Nothing numeric is typed from memory where a file already knows the answer:
the relation table and the column dictionary are parsed out of
docs/data_dictionary.md (which is itself generated from pg_catalog), and the
timing and build tables are read from docs/evidence/scale_timings.csv and
scale_build.csv. Figures come from docs/figures/.
"""

import csv
import pathlib
import re

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIGURES = ROOT / "docs" / "figures"
EVIDENCE = ROOT / "docs" / "evidence"
DICTIONARY = ROOT / "docs" / "data_dictionary.md"

LATIN_FONT = "Times New Roman"
EAST_ASIA_FONT = "等线"

BODY_PT = 11.0
TITLE_PT = 12.0
SECTION_PT = 10.5
CAPTION_PT = 9.0

LINE_SPACING = 1.5
SPACE_BEFORE = 6.0
SPACE_AFTER = 6.0
TITLE_SPACE_AFTER = 7.0

# text width: 21.0 - 2 * 3.17 = 14.66 cm; every table stays inside it
TABLE_WIDTHS = {
    3: [5.0, 3.2, 6.4],
    4: [4.4, 5.4, 4.8],
    5: [4.6, 1.8, 1.6, 6.6],
    6: [7.3, 7.3],
    7: [2.5, 1.3, 1.2, 3.2, 3.2, 2.2],
    8: [2.0, 2.2, 1.5, 1.5, 1.5, 1.5, 1.7, 2.0],
}


# --------------------------------------------------------------------------- #
# evidence: tables parsed from the files rather than typed
# --------------------------------------------------------------------------- #
def _cells(line):
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def load_relations():
    """Section 1 of the data dictionary: table, grain, rows, columns, key."""
    rows, inside = [], False
    for line in DICTIONARY.read_text(encoding="utf-8").splitlines():
        if line.startswith("## 1. Tables"):
            inside = True
            continue
        if inside and line.startswith("## "):
            break
        if inside and line.startswith("| `"):
            cells = _cells(line)
            rows.append([
                cells[0].strip("`"),
                cells[1],
                cells[2],
                cells[3],
                cells[4].replace("`", ""),
            ])
    if len(rows) != 11:
        raise SystemExit("expected 11 relations, parsed %d" % len(rows))
    return rows


def _short_constraint(name):
    """recipes_prep_time_minutes_check -> prep_time_minutes"""
    name = name.replace("recipes_", "", 1)
    return name[:-len("_check")] if name.endswith("_check") else name


def load_recipes_columns(notes, language):
    """Section 2.3 of the data dictionary: the 35 columns of `recipes`.

    Type, nullability, key and constraint names come from the generated file;
    only the one-line meaning is curated per language (the generated description
    is a sentence, the table needs a phrase).
    """
    rows, inside = [], False
    for line in DICTIONARY.read_text(encoding="utf-8").splitlines():
        if line.startswith("### 2.3 "):
            inside = True
            continue
        if inside and line.startswith("### "):
            break
        if inside and line.startswith("| ") and not line.startswith("| #"):
            cells = [cell.replace("`", "").replace("**", "") for cell in _cells(line)]
            column = cells[1]
            rules = []
            if cells[4]:
                rules.append(cells[4].replace("->", "→"))
            if cells[5]:
                rules.append(", ".join(
                    _short_constraint(name.strip())
                    for name in cells[5].split(",")))
            try:
                meaning = notes[column]
            except KeyError:
                raise SystemExit(
                    "no %s meaning for column %r - add it to the notes map"
                    % (language, column))
            rows.append([column, cells[2], "; ".join(rules), meaning])
    if len(rows) != 35:
        raise SystemExit("expected 35 recipes columns, parsed %d" % len(rows))
    return rows


TIER_LABEL = {"small": "10k", "medium": "50k", "large": "200k"}
TIER_ORDER = ["small", "medium", "large"]


def load_timings():
    """Table 6.2, read from the per-run evidence."""
    with (EVIDENCE / "scale_timings.csv").open(newline="", encoding="utf-8") as fh:
        data = {(r["tier"], r["query"]): r for r in csv.DictReader(fh)}
    rows = []
    for tier in TIER_ORDER:
        for position, query in enumerate(("q1", "q2", "q3")):
            row = data[(tier, query)]
            rows.append([
                TIER_LABEL[tier] + " recipes" if position == 0 else "",
                query,
                row["rows_returned"],
                "{:,.2f}".format(float(row["noindex_median_ms"])),
                "{:,.2f}".format(float(row["indexed_median_ms"])),
                "%.2fx" % float(row["speedup"]),
            ])
    return rows


def load_build():
    """Table 6.3, read from the per-tier build evidence."""
    with (EVIDENCE / "scale_build.csv").open(newline="", encoding="utf-8") as fh:
        data = {(r["tier"], r["config"]): r for r in csv.DictReader(fh)}
    rows = []
    for tier in TIER_ORDER:
        indexed, noindex = data[(tier, "indexed")], data[(tier, "noindex")]
        rows.append([
            TIER_LABEL[tier],
            "{:,}".format(int(indexed["rows_recipes"])),
            "{:,}".format(int(indexed["rows_ingredients"])),
            indexed["load_s"],
            indexed["derive_s"],
            indexed["index_s"],
            "{:,.1f} MB".format(float(indexed["size_mb"])),
            "{:,.1f} MB".format(float(noindex["size_mb"])),
        ])
    return rows


# --------------------------------------------------------------------------- #
# table content: parsed above, curated below
# --------------------------------------------------------------------------- #
RELATIONS = load_relations()
TIMINGS = load_timings()
BUILD = load_build()

# One line of meaning per column of `recipes`; the 35 keys are checked against
# docs/data_dictionary.md, so a new column fails the build instead of appearing
# in the report without a description.
NOTES_EN = {
    "recipe_id": "Stable business key, RCPnnnnn",
    "recipe_name": "Display name; 3,085 distinct values",
    "cuisine": "FK to cuisines; leads the q2 composite index",
    "category": "Course, 11 values; second q2 index column",
    "cooking_method": "Method, 8 values; displayed, never filtered",
    "difficulty": "Easy / Medium / Hard",
    "prep_time_minutes": "Prep time; with cook time must sum to total",
    "cook_time_minutes": "Cook time; with prep time must sum to total",
    "total_time_minutes": "prep + cook, CHECK-enforced; q2's range filter",
    "servings": "Servings the recipe yields",
    "spice_level": "Mild / Medium / Hot / Very Hot",
    "meal_type": "Source column; noisy, unconstrained, unused by the API",
    "is_vegetarian": "Recomputed from the ingredients; q2 filters on it",
    "is_vegan": "Recomputed from the ingredients",
    "is_gluten_free": "Recomputed; half of the partial-index predicate",
    "is_halal": "Source flag kept as-is: not derivable from ingredients",
    "is_vegetarian_raw": "Source flag, kept for the audit (3,259 conflicts)",
    "is_vegan_raw": "Source flag (1,740 conflicts)",
    "is_gluten_free_raw": "Source flag (5,863 conflicts)",
    "is_halal_raw": "Source flag",
    "is_halal_verifiable": "Always false; records that is_halal is unverified",
    "dietary_conflict_count": "How many of the three flags disagree, 0-3",
    "rating": "0.0-5.0, one decimal; q2's primary sort key",
    "review_count": "Popularity; q2's second sort key",
    "calories_per_serving": "kcal per serving; INCLUDE column of q2's index",
    "estimated_cost_usd": "Estimated cost; INCLUDE column of q2's index",
    "date_added": "Date the recipe entered the corpus",
    "is_traditional": "Traditional-dish flag",
    "is_festival_special": "Festival-special flag",
    "ingredient_count": "Denormalised COUNT; q1's tie-break denominator",
    "step_count": "Denormalised COUNT of steps",
    "allergen_count": "Denormalised count of true has_* flags",
    "estimated_total_g": "Denormalised estimated total weight (nullable)",
    "estimated_g_per_serving": "Denormalised weight per serving (nullable)",
    "qty_clipped_recipe": "True when a quantity was clipped while parsing",
}


NOTES_ZH = {
    "recipe_id": "稳定的业务主键，RCPnnnnn",
    "recipe_name": "展示名；9,997 行里只有 3,085 个不同取值",
    "cuisine": "外键→cuisines；q2 复合索引的前导列",
    "category": "菜品类别，11 个取值；q2 索引的第二列",
    "cooking_method": "烹饪方式，8 个取值；只展示，不做筛选",
    "difficulty": "Easy / Medium / Hard 三档",
    "prep_time_minutes": "备料时长；与烹饪时长之和须等于总时长",
    "cook_time_minutes": "烹饪时长；与备料时长之和须等于总时长",
    "total_time_minutes": "prep + cook，由 CHECK 保证；q2 的范围条件",
    "servings": "该菜谱的份数",
    "spice_level": "Mild / Medium / Hot / Very Hot 四档",
    "meal_type": "来源列；噪声大、无约束，API 不使用",
    "is_vegetarian": "按配料表重算；q2 的素食筛选列",
    "is_vegan": "按配料表重算",
    "is_gluten_free": "按配料表重算；部分索引谓词的一半",
    "is_halal": "沿用来源标志：无法从配料推出",
    "is_vegetarian_raw": "来源标志，为审计保留（3,259 处分歧）",
    "is_vegan_raw": "来源标志（1,740 处分歧）",
    "is_gluten_free_raw": "来源标志（5,863 处分歧）",
    "is_halal_raw": "来源标志",
    "is_halal_verifiable": "恒为 false；记录 is_halal 未被验证",
    "dietary_conflict_count": "三个重算标志中与来源不符的个数，0–3",
    "rating": "0.0–5.0，一位小数；q2 的第一排序键",
    "review_count": "热度；q2 的第二排序键",
    "calories_per_serving": "每份卡路里；q2 索引的 INCLUDE 列",
    "estimated_cost_usd": "预估成本；q2 索引的 INCLUDE 列",
    "date_added": "进入语料的日期",
    "is_traditional": "传统菜标志",
    "is_festival_special": "节庆菜标志",
    "ingredient_count": "反规范化计数；q1 并列时的分母",
    "step_count": "反规范化的步骤数",
    "allergen_count": "反规范化的 has_* 为真个数",
    "estimated_total_g": "反规范化的预估总重（可为空）",
    "estimated_g_per_serving": "反规范化的每份重量（可为空）",
    "qty_clipped_recipe": "解析时有过用量截断则为 true",
}

RECIPES_EN = load_recipes_columns(NOTES_EN, "English")
RECIPES_ZH = load_recipes_columns(NOTES_ZH, "Chinese")


FD_EN = [
    ["cuisines", "cuisine → recipe_count, category_count",
     "3NF: single-attribute key, no transitive dependency"],
    ["cuisine_category", "(cuisine, category) → no non-key attribute",
     "3NF: all-key relation encoding the M:N link"],
    ["recipes", "recipe_id → the other 34 attributes",
     "3NF: one candidate key, nothing depends on part of it"],
    ["ingredient_master",
     "canonical_id → canonical_name, category, allergens, is_animal, is_meat_fish",
     "3NF and BCNF: canonical_name → canonical_id also holds, so both are keys"],
    ["ingredients",
     "(recipe_id, ingredient_number) → quantities, canonical_id, parse flags",
     "3NF: canonical_id → category would be transitive, hence ingredient_master"],
    ["steps", "(recipe_id, step_number) → step_description, time estimate", "3NF"],
    ["nutrition", "recipe_id → the 11 nutrient values", "3NF"],
    ["recipe_allergens", "recipe_id → the 10 has_* flags, allergens, count", "3NF"],
    ["recipe_dietary_audit",
     "recipe_id → raw flags, recomputed flags, halal_proxy, conflicts", "3NF"],
    ["ingredient_stats",
     "canonical_id → doc_freq, idf, idf_norm, rarity_rank, share_pct",
     "3NF: doc_freq → idf is a derivation, not a partial-key dependency"],
    ["recipe_search_document", "recipe_id → search_document, doc_length",
     "3NF formally, but derived on purpose (section 5.4)"],
]

FD_ZH = [
    ["cuisines", "cuisine → recipe_count, category_count",
     "3NF：单属性主键，无传递依赖"],
    ["cuisine_category", "(cuisine, category) → 无非键属性",
     "3NF：全键关系，用来表示多对多联系"],
    ["recipes", "recipe_id → 其余 34 个属性",
     "3NF：只有一个候选键，无属性依赖键的一部分"],
    ["ingredient_master",
     "canonical_id → canonical_name, category, allergens, is_animal, is_meat_fish",
     "3NF 且 BCNF：canonical_name → canonical_id 也成立，两者都是键"],
    ["ingredients",
     "(recipe_id, ingredient_number) → 用量字段、canonical_id、解析标志",
     "3NF：canonical_id → category 会构成传递依赖，故拆出 ingredient_master"],
    ["steps", "(recipe_id, step_number) → step_description, 时长估计", "3NF"],
    ["nutrition", "recipe_id → 11 个营养值", "3NF"],
    ["recipe_allergens", "recipe_id → 10 个 has_* 标志、allergens、计数", "3NF"],
    ["recipe_dietary_audit",
     "recipe_id → 原始标志、重算标志、halal_proxy、冲突数", "3NF"],
    ["ingredient_stats",
     "canonical_id → doc_freq, idf, idf_norm, rarity_rank, share_pct",
     "3NF：doc_freq → idf 是派生关系，不是部分键依赖"],
    ["recipe_search_document", "recipe_id → search_document, doc_length",
     "形式上 3NF，但属刻意派生（5.4 节）"],
]


# --------------------------------------------------------------------------- #
# low-level formatting helpers
# --------------------------------------------------------------------------- #
def set_run(run, size=BODY_PT, bold=False):
    run.font.name = LATIN_FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), LATIN_FONT)
    rfonts.set(qn("w:hAnsi"), LATIN_FONT)
    rfonts.set(qn("w:cs"), LATIN_FONT)
    rfonts.set(qn("w:eastAsia"), EAST_ASIA_FONT)


def snap_to_grid_off(paragraph):
    ppr = paragraph._p.get_or_add_pPr()
    el = OxmlElement("w:snapToGrid")
    el.set(qn("w:val"), "0")
    ppr.insert_element_before(
        el,
        "w:spacing", "w:ind", "w:contextualSpacing", "w:mirrorIndents",
        "w:suppressOverlap", "w:jc", "w:textDirection", "w:textAlignment",
        "w:textboxTightWrap", "w:outlineLvl", "w:divId", "w:cnfStyle",
        "w:rPr", "w:sectPr", "w:pPrChange",
    )


def add_paragraph(container, text, size=BODY_PT, bold=False, align=None,
                  before=SPACE_BEFORE, after=SPACE_AFTER, line=LINE_SPACING,
                  indent=None, hanging=None):
    p = container.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = line
    if align is not None:
        p.alignment = align
    if indent is not None:
        pf.left_indent = indent
    if hanging is not None:
        pf.first_line_indent = -hanging
    snap_to_grid_off(p)
    run = p.add_run(text)
    set_run(run, size=size, bold=bold)
    return p


def set_cell_border(cell, edge, size_eighths):
    """size in eighths of a point: 12 = 1.5 pt, 6 = 0.75 pt."""
    tcpr = cell._tc.get_or_add_tcPr()
    borders = tcpr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tcpr.append(borders)
    el = OxmlElement("w:%s" % edge)
    el.set(qn("w:val"), "single")
    el.set(qn("w:sz"), str(size_eighths))
    el.set(qn("w:space"), "0")
    el.set(qn("w:color"), "auto")
    borders.append(el)


def set_table_borders_none(table):
    tblpr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement("w:%s" % edge)
        el.set(qn("w:val"), "none")
        el.set(qn("w:sz"), "0")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "auto")
        borders.append(el)
    tblpr.append(borders)


def set_cell_margins(table):
    tblpr = table._tbl.tblPr
    mar = OxmlElement("w:tblCellMar")
    for edge, width in (("top", 60), ("left", 120), ("bottom", 30), ("right", 120)):
        el = OxmlElement("w:%s" % edge)
        el.set(qn("w:w"), str(width))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    tblpr.append(mar)


def add_three_line_table(doc, widths, header, rows, size=BODY_PT):
    table = doc.add_table(rows=1 + len(rows), cols=len(header))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    table._tbl.tblPr.append(layout)
    set_table_borders_none(table)
    set_cell_margins(table)

    for index, width in enumerate(widths):
        table.columns[index].width = Cm(width)

    all_rows = [header] + rows
    for r, values in enumerate(all_rows):
        for c, value in enumerate(values):
            cell = table.cell(r, c)
            cell.width = Cm(widths[c])
            cell.vertical_alignment = 1  # centre
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pf = p.paragraph_format
            pf.space_before = Pt(SPACE_BEFORE)
            pf.space_after = Pt(SPACE_AFTER)
            pf.line_spacing = LINE_SPACING
            snap_to_grid_off(p)
            run = p.add_run(value)
            set_run(run, size=size, bold=(r == 0))

    for c in range(len(header)):
        set_cell_border(table.cell(0, c), "top", 12)
        set_cell_border(table.cell(0, c), "bottom", 6)
        set_cell_border(table.cell(len(all_rows) - 1, c), "bottom", 12)

    # a long table keeps its head rule on the next page and never splits a row
    table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    for row in table.rows[1:]:
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    return table


# --------------------------------------------------------------------------- #
# document scaffolding
# --------------------------------------------------------------------------- #
def new_document():
    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.left_margin = Cm(3.17)
    section.right_margin = Cm(3.17)
    section.top_margin = Cm(2.54)
    section.bottom_margin = Cm(2.54)
    section.header_distance = Cm(1.5)
    section.footer_distance = Cm(1.75)

    normal = doc.styles["Normal"]
    normal.font.name = LATIN_FONT
    normal.font.size = Pt(BODY_PT)
    rpr = normal.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), LATIN_FONT)
    rfonts.set(qn("w:hAnsi"), LATIN_FONT)
    rfonts.set(qn("w:cs"), LATIN_FONT)
    rfonts.set(qn("w:eastAsia"), EAST_ASIA_FONT)
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(SPACE_AFTER)
    normal.paragraph_format.line_spacing = LINE_SPACING
    return doc


def render(doc, blocks):
    for block in blocks:
        kind = block[0]
        if kind in ("title", "chap"):
            add_paragraph(doc, block[1], size=TITLE_PT, bold=True,
                          before=0, after=TITLE_SPACE_AFTER)
        elif kind == "sec":
            add_paragraph(doc, block[1], size=SECTION_PT, bold=True,
                          before=SPACE_BEFORE, after=SPACE_AFTER)
        elif kind == "p":
            add_paragraph(doc, block[1])
        elif kind == "num":
            for i, item in enumerate(block[1], start=1):
                add_paragraph(doc, "(%d) %s" % (i, item),
                              indent=Cm(1.41), hanging=Cm(0.78))
        elif kind == "caption":
            caption = add_paragraph(doc, block[1], size=CAPTION_PT, bold=True,
                                    align=WD_ALIGN_PARAGRAPH.CENTER)
            caption.paragraph_format.keep_with_next = True
        elif kind == "fig":
            _, name, width_cm, caption = block
            picture = doc.add_paragraph()
            picture.alignment = WD_ALIGN_PARAGRAPH.CENTER
            picture.paragraph_format.space_before = Pt(SPACE_BEFORE)
            picture.paragraph_format.space_after = Pt(4)
            picture.paragraph_format.line_spacing = 1.0
            picture.paragraph_format.keep_with_next = True
            snap_to_grid_off(picture)
            picture.add_run().add_picture(str(FIGURES / name), width=Cm(width_cm))
            add_paragraph(doc, caption, size=CAPTION_PT, bold=True,
                          align=WD_ALIGN_PARAGRAPH.CENTER)
        elif kind == "table":
            number, header, rows = block[1], block[2], block[3]
            widths = block[4] if len(block) > 4 else TABLE_WIDTHS[number]
            size = block[5] if len(block) > 5 else BODY_PT
            add_three_line_table(doc, widths, header, rows, size=size)
        else:
            raise ValueError("unknown block %r" % (kind,))
    return doc


def build(blocks, path):
    doc = new_document()
    render(doc, blocks)
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(path))
    return path


# --------------------------------------------------------------------------- #
# chapter content, English
# --------------------------------------------------------------------------- #
EN_BLOCKS = [
    ("title", "5. Database Design"),
    ("sec", "5.1 Design Goals and Scope"),
    ("p", "Chapter 1 leaves eleven cleaned relations describing 9,997 recipes. A recipe "
          "is still only an ingredient set, and the product asks three questions of it: "
          "which recipes can be cooked from the ingredients at hand, which recipes satisfy "
          "a panel of filters, and which recipes match a phrase. This chapter turns those "
          "relations into the database that answers the three questions: the conceptual "
          "model, the relational schema and its normal-form argument, the physical layer "
          "(types, keys, constraints), the data dictionary and the four secondary indexes "
          "the queries will use. Chapter 6 implements the three queries and measures what "
          "those indexes are worth, at 10k, 50k and 200k recipes."),
    ("p", "The chapter contributes: (i) an entity-relationship model of schema v1.0 "
          "(Figure 5.1), checked attribute by attribute against the built database, so the "
          "picture describes the database that exists rather than the one that was "
          "intended; (ii) 11 relations and 125 columns, each with the grain it stores and "
          "a third-normal-form argument, plus an explicit list of the six redundancies that "
          "were added back deliberately and the price each one exacts; (iii) 10 foreign "
          "keys and 56 CHECK constraints, exercised rather than merely declared, since Part "
          "A's independently written loader runs against this schema without a single "
          "error; (iv) a data dictionary generated from pg_catalog, giving every column its "
          "type, key, constraints, covering index and one line of meaning, from a generator "
          "that refuses to write the file when any column lacks a description; (v) four "
          "secondary indexes, each derived from one access path in the delivered SQL, "
          "together with the columns deliberately left unindexed and the reason for each; "
          "(vi) verification that the load is complete and the constraints bite - 11 of 11 "
          "row counts reconciled against Part A's manifest, 8 integrity checks, 5 negative "
          "tests, 0 orphan rows; (vii) a two-configuration benchmark (identical rows, "
          "indexes present or absent) at 9,997, 49,985 and 199,940 recipes, 12 timed runs "
          "per cell, with the plan chosen for each cell captured beside its timing; "
          "(viii) reproducibility, in that four commands rebuild the database and every "
          "table, number and figure in these two chapters is read from the evidence files "
          "rather than retyped."),
    ("p", "The measured result is uneven, and the unevenness is the finding. Full-text "
          "search gains 22.0x, 22.1x and 22.7x at the three tiers - flat, because the "
          "index removes one to_tsvector call per row and nothing else in the query "
          "changes. The filter panel gains 3.6x, 2.8x and 2.1x. The reverse ingredient "
          "search gains 1.0x at 10k, where the planner declines the index in favour of a "
          "hash join, and 1.4x by median (2.9x on the fastest run) once the index is used, "
          "from 50k upwards. An index cannot be reported as a single number: it is a "
          "property of a plan, and the plan changes with table size (section 6.4)."),
    ("sec", "5.2 Conceptual Design: the Entity-Relationship Model"),
    ("p", "Figure 5.1 is the conceptual model behind sql/schema.sql, and it holds five "
          "things. A cuisine dimension, cuisines, with an M:N link to the categories a "
          "cuisine offers, cuisine_category: 5 cuisines, 25 pairs, and the pair is the key, "
          "so a many-to-many relation is stored as a relation instead of a comma-separated "
          "string. A recipe entity, recipes, one row per dish, carrying what the filter "
          "panel reads: cuisine, category, total time, dietary flags, rating, cost. Two "
          "many-side facts hang off a recipe - ingredients, one row per recipe and "
          "ingredient line (95,912 rows), and steps, one row per recipe and step (84,616) - "
          "and they are separate relations because a recipe has an unbounded number of "
          "either, and because q1 needs to enter the model through the ingredient, not "
          "through the dish. Finally an ingredient dimension, ingredient_master, 57 "
          "canonical ingredients: the source names ingredients as free text, so without a "
          "canonical row 'tomato', 'Tomato' and 'tomatoes' would be three different things "
          "and no ranking weight could be computed at all."),
    ("p", "Four relations are vertical partitions of the recipe entity rather than new "
          "concepts: nutrition, recipe_allergens, recipe_dietary_audit and "
          "recipe_search_document, each exactly one row per recipe, each written by a "
          "different pipeline stage and read by a different consumer. The partition is what "
          "keeps recipes at 1.7 MB, and that is what makes q2's sequential scan cheap; the "
          "argument runs the other way for recipe_search_document, whose concatenated text "
          "would otherwise sit in the hot table and make it four times wider. The two 1:1 "
          "extensions of ingredient_master behave the same way: ingredient_stats holds "
          "doc_freq and idf, derived but needed on every q1 call, and is reached once per "
          "call rather than joined to the 95,912-row fact table. The cardinalities in the "
          "figure are the ones the constraints enforce: 1:N from cuisines to recipes and to "
          "cuisine_category, 1:N from recipes to ingredients and to steps, 1:1 from recipes "
          "to its four extensions, 1:N from ingredient_master to ingredients, 1:1 from "
          "ingredient_master to ingredient_stats."),
    ("p", "The figure is not a sketch. docs/evidence/er_attribute_check.txt records the "
          "check that every attribute drawn exists as a column of the built database and "
          "that every PK/FK marker agrees with pg_constraint, so the picture cannot claim an "
          "entity or a relationship the database does not have. It is dense by nature - "
          "eleven relations with their key attributes - and is printed here at page width; "
          "the vector original is docs/figures/er-diagram.svg, the keys and row counts of "
          "every relation are Table 5.1, and the full attribute list is the data dictionary "
          "in section 5.5."),
    ("fig", "er-diagram.png", 14.6,
     "Figure 5.1  Entity-relationship diagram of schema v1.0"),
    ("sec", "5.3 Logical Design: Relations, Grain and Third Normal Form"),
    ("p", "The physical database is eleven relations and 125 columns: 103,908 raw "
          "ingredient rows merge losslessly into 95,912 lines, beneath 84,616 steps, 57 "
          "canonical ingredients, 5 cuisines and 25 cuisine-category pairs (Table 5.1). With "
          "all four indexes the 10k database occupies 53 MB, of which 31 MB are table data "
          "and 13 MB indexes, the remainder TOAST, free space and catalogue. Every relation "
          "declares its grain in a comment at the top of its CREATE TABLE, because the grain "
          "is what decides the key, and the key is what every normal-form argument is made "
          "against."),
    ("caption", "Table 5.1  Relations, grain, size and primary key"),
    ("table", 5,
     ["Relation", "Grain (one row per)", "Rows at 10k", "Columns", "Primary key"],
     RELATIONS,
     [3.8, 4.2, 1.7, 1.3, 3.6], 10),
    ("p", "Seven rules inherited from Chapter 1 decide what the schema may assume: "
          "ingredient lookups join on ingredients.canonical_id and never on the free-text "
          "name; ranking weights come from ingredient_stats.idf, computed by Part A; "
          "allergen exclusion tests the ten recipe_allergens.has_* flags rather than the "
          "display string beside them; full-text search reads "
          "recipe_search_document.search_document; steps.estimated_time_minutes is not a "
          "duration metric, since it agrees with the total time for only 51 of 9,997 "
          "recipes; is_halal was never verified and is read from "
          "recipe_dietary_audit.halal_proxy; and cuisines.categories is a display string "
          "that q2 never filters on. The same seven rules are repeated in README.md and "
          "docs/HANDOFF.md so that the API and this report cannot drift from them."),
    ("p", "Column names are copied verbatim from the CSV headers. Part A's loader "
          "addresses columns positionally and Part C maps entities field by field, so a "
          "rename would break both and buy nothing. The same reasoning fixes the version: "
          "schema v1.0 is frozen, and a later change must be recorded with what changes, "
          "why, who is affected and when it takes effect. Additive objects - views, the "
          "API's own tables, extra indexes - need no ceremony; renaming a column or "
          "relaxing a CHECK does."),
    ("p", "Seven relations are entities or dimensions and four are derived, and every "
          "table is in third normal form with respect to a grain stated at the top of its "
          "CREATE TABLE: ingredients is one row per recipe and canonical ingredient, steps "
          "one row per step, nutrition one row per recipe. The rejected alternative is "
          "worth naming, because it is the obvious design: one flat recipe table with a "
          "comma-separated ingredient list would answer q3 with a LIKE scan, could not "
          "answer q1 at all without parsing strings at query time, and could not enforce "
          "that a recipe's allergen flags agree with its own ingredient list. Eleven "
          "tables and one join per query are the price of invariants the database can "
          "check, paid once."),
    ("p", "Table 5.2 states that argument relation by relation, as functional dependencies "
          "instead of as a claim. Three entries deserve a comment. recipes is the easy "
          "case: one candidate key over 35 attributes, so nothing depends on part of the "
          "key and nothing on a non-key attribute. ingredients is where the design is "
          "actually made: the source carries an ingredient's category and allergens on each "
          "of the 95,912 lines, so canonical_id -> category, allergens and is_meat_fish "
          "would hold there as a transitive dependency, and the same 57 facts would be "
          "written 95,912 times, with 'tomato' and 'Tomato' free to coexist. Splitting "
          "ingredient_master out makes those 57 rows the single source of truth and turns "
          "'which recipes use tomatoes' into an index probe on a short key instead of a "
          "LIKE '%tomato%' scan. ingredient_master itself has two candidate keys, "
          "canonical_id and canonical_name, so every determinant is a key and the relation "
          "is in BCNF as well."),
    ("p", "What the argument does not cover is materialisation. ingredient_stats and "
          "recipe_search_document are derived on purpose, and the ETL recomputes both for "
          "every scale tier. A normal-form argument says that no fact is stored twice in a "
          "way that can contradict itself; it says nothing about a table built from other "
          "tables for speed. Section 5.4 lists the six places where that was done and what "
          "each one costs, so that a reader can separate the model from the performance "
          "choices laid over it."),
    ("caption", "Table 5.2  Functional dependencies and normal form"),
    ("table", 3,
     ["Relation", "Functional dependency", "Verdict"],
     FD_EN,
     [3.3, 6.3, 5.0], 10),
    ("sec", "5.4 Physical Design: Types, Constraints and Deliberate Redundancy"),
    ("p", "All ten foreign keys are DEFERRABLE INITIALLY DEFERRED. That is a requirement "
          "rather than a preference: Part A's loader copies recipes before cuisines inside "
          "a single transaction, so an immediately checked key would abort at the third "
          "COPY. Deferring also removes one probe per inserted row, which is part of why "
          "the full load runs in 1.77 s. The cost is that a violation surfaces at COMMIT "
          "rather than at the offending statement, so the negative test for a missing "
          "parent issues SET CONSTRAINTS ALL IMMEDIATE inside its transaction to make the "
          "error appear where it can be read."),
    ("p", "The column types carry part of the domain for free: identifiers stay text "
          "because they are business keys printed on API responses, minute counts and "
          "counters are smallint because none of them exceeds 32,767, rating is numeric(2,1) "
          "so that 4.75 cannot be inserted at all, cost is numeric(6,2) because money in a "
          "float accumulates the wrong kind of error, and date_added is a date rather than "
          "text so that a range condition over it stays a range condition. Nullability is a "
          "design statement too: every attribute the API reads is NOT NULL, and the only two "
          "nullable columns in the whole schema are recipes.estimated_total_g and "
          "recipes.estimated_g_per_serving, which cannot be computed for the 8,940 "
          "placeholder lines. A front end that never has to distinguish 'unknown' from "
          "'missing' is a front end that cannot render a blank field as zero."),
    ("p", "The 56 CHECK constraints carry the rest of the domain knowledge. The ones that do "
          "real work are "
          "total_time_is_prep_plus_cook; spice_level restricted to four values; the "
          "placeholder triple placeholder_has_no_value, placeholder_has_code and "
          "placeholder_dimension_is_na, which together say that a placeholder never "
          "carries a number, always carries a code and always has dimension 'na'; "
          "allergen_count_matches_flags; doc_freq_within_total; and rating between 0 and "
          "5. They are a second line of defence behind the ETL, and they were exercised as "
          "such: Part A's loader ran against this schema with zero errors, which is the "
          "evidence that two independently written rule sets agree."),
    ("p", "Six redundancies are deliberate and each is recorded with the price it exacts "
          "(Table 5.3). Five of the six are cross-table invariants that no CHECK can "
          "express - that a recipe's ingredient_count equals its number of ingredient "
          "rows, for instance - so they are guaranteed by measurement after every load "
          "rather than by the constraint system. This is why section 6.2 reports "
          "disagreements as a count instead of asserting that the ETL is correct."),
    ("caption", "Table 5.3  Deliberate denormalisation and its price"),
    ("table", 3,
     ["Redundant columns", "Why", "Price paid"],
     [["recipes: ingredient_count, step_count, allergen_count, estimated_total_g, "
       "estimated_g_per_serving, calories_per_serving",
       "q1 and q2 filter, sort and display them; aggregating 95,912 lines per request "
       "would dominate both queries",
       "must agree with the child tables; verified after every load, 0 disagreements "
       "(Table 6.1)"],
      ["recipes: is_vegetarian_raw, is_vegan_raw, is_gluten_free_raw",
       "the 3,259 / 1,740 / 5,863 disagreements with the recomputed flags are a finding "
       "of the project, not an error to hide",
       "four extra boolean columns, and a reader must know which pair to use"],
      ["cuisines: categories",
       "comes verbatim from the source and is rendered by the application",
       "violates 1NF, so it is duplicated into cuisine_category; the column is never "
       "filtered on"],
      ["ingredients: canonical_name",
       "the API returns ingredient names for one recipe, at most 20 rows, so joining the "
       "57-row dimension buys nothing",
       "a renamed canonical name must be re-rendered; joins always use canonical_id"],
      ["ingredient_stats: doc_freq, idf, share_pct",
       "q1 needs them on every call and they are identical for every recipe",
       "recomputed per scale tier; salt, onion and garlic are exactly 1.0, tomato "
       "3.737794"],
      ["recipe_search_document: search_document, doc_length",
       "one GIN index instead of joining four tables at query time",
       "about 5 MB and an ETL step; must be regenerated when an ingredient line changes"]],
     [4.6, 4.8, 5.2], 10),
    ("p", "recipe_allergens looks like a violation of first normal form and is not: the "
          "ten has_* columns are ten different attributes (ten allergen classes), not ten "
          "values of one attribute. The denormalised column is the allergens text beside "
          "them, kept because it is what the application renders; q2 filters on has_*, and "
          "allergen_count_matches_flags keeps the counter equal to the number of true "
          "flags. recipes keeps is_vegetarian_raw, is_vegan_raw and is_gluten_free_raw "
          "beside the recomputed flags on purpose: the 3,259 / 1,740 / 5,863 "
          "disagreements are a result of the project, and storing only the corrected value "
          "would hide it."),
    ("sec", "5.5 Data Dictionary"),
    ("p", "The dictionary is not a document written beside the schema; it is a view of the "
          "schema. tools/gen_data_dictionary.py reads pg_attribute, pg_constraint and "
          "pg_index and refuses to write the file when any of the 125 columns lacks a "
          "curated description, so a column added to sql/schema.sql cannot appear in the "
          "database without also appearing in the dictionary with its type, its keys, its "
          "constraints and the index that covers it. Table 5.4 reproduces the 35 columns of "
          "recipes, the relation all three queries read; the other 90 columns are in "
          "docs/data_dictionary.md section 2, beside the 10 foreign keys, the 56 CHECK "
          "constraints and the reading rules the API is bound by. Part A's dictionary "
          "answers a different question about the same columns - domain, provenance and "
          "transform of each source field - while this one answers what PostgreSQL enforces "
          "and how a row is reached. Together with the 11 primary keys and the UNIQUE key on "
          "ingredient_master.canonical_name, the schema owns 16 index objects."),
    ("caption", "Table 5.4  Data dictionary: the 35 columns of recipes"),
    ("table", 4,
     ["Column", "Type", "Key and constraints", "Meaning"],
     RECIPES_EN,
     [3.0, 1.9, 4.0, 5.7], 10),
    ("p", "Read down the table and the design becomes visible. Nullability is not a "
          "synonym for 'optional': only estimated_total_g and estimated_g_per_serving admit "
          "NULL, because 8,940 ingredient lines are quantity placeholders and no weight can "
          "be computed from a placeholder. The recomputed dietary flags sit beside their raw "
          "counterparts, a duplicate kept on purpose because the disagreement count is a "
          "result of the project. The counters and the two weights are the materialised "
          "totals of section 5.4. And the constraint column names what is checked rather "
          "than what is meant: total_time_minutes carries total_time_is_prep_plus_cook, so "
          "the arithmetic this report claims is the arithmetic the database enforces."),
    ("sec", "5.6 Index Design and Access Paths"),
    ("p", "Four indexes are created and everything else is deliberately not (Table 5.5). "
          "Each is derived from one access path in sql/queries.sql, and the file also "
          "records the columns left unindexed, so that a reader can tell a decision from an "
          "omission. The four weigh 5.6 MB against 31 MB of table data at 10k."),
    ("caption", "Table 5.5  Secondary indexes"),
    ("table", 4,
     ["Index", "Size at 10k", "Query", "Design point"],
     [["idx_ingredients_canonical", "4.0 MB", "q1",
       "btree (canonical_id) INCLUDE (recipe_id); the covering payload is what lets q1 "
       "probe three ingredients without touching the heap"],
      ["idx_recipes_cuisine_category_time", "584 kB", "q2",
       "btree (cuisine, category, total_time_minutes) INCLUDE (calories_per_serving, "
       "estimated_cost_usd, rating); two equality columns lead, the range column follows, "
       "display columns ride along"],
      ["idx_recipes_veg_gf_time", "40 kB", "q2",
       "partial btree (total_time_minutes) WHERE is_vegetarian AND is_gluten_free; stores "
       "1,746 rows, of which q2's 90-minute bound reads 496"],
      ["idx_search_document_fts", "1.1 MB", "q3",
       "GIN on to_tsvector('english', search_document); the query must repeat the "
       "expression and the configuration verbatim"]],
     [5.0, 2.0, 1.2, 6.4], 10),
    ("p", "Three rules produced those definitions. Equality columns lead and the range "
          "column follows, because a range column placed earlier in the key disables the "
          "columns behind it as search keys. Display columns ride in INCLUDE so that the "
          "plan can stay on the index. And a partial index is written exactly as the query "
          "writes its predicate, because the planner matches it only when it can prove the "
          "query's predicate implies the index's: the index stores 1,746 of 9,997 recipes "
          "(17.5%), and the 90-minute bound of q2 reads 496 entries instead of scanning "
          "9,997 rows."),
    ("p", "The full-text index is on to_tsvector('english', search_document), and the "
          "query repeats that expression with that configuration verbatim. Nothing "
          "enforces this. Write 'simple' instead of 'english', add unaccent, or pass the "
          "configuration as a parameter, and the query still returns the right rows - from "
          "a sequential scan, 22 times slower, with no warning anywhere. It is the one "
          "place where a silent mistake is expensive, so the file carries a comment that "
          "says so, and the plan capture in the evidence directory is what would reveal it."),
    ("p", "The columns deliberately left unindexed are ingredients.recipe_id, because the "
          "primary key (recipe_id, ingredient_number) is already a btree with that column "
          "first; recipe_allergens.has_*, because there is one row per recipe, reached by "
          "primary key, with ten low-selectivity booleans, so an index would add write cost "
          "and save nothing; recipes.cuisine alone, because it is the leading column of the "
          "composite index; and recipes.calories_per_serving with nutrition.calories, "
          "because they are either carried by INCLUDE or reached by a 1:1 primary-key join."),
    ("chap", "6. Query Implementation and Performance Evaluation"),
    ("sec", "6.1 The Three Queries"),
    ("p", "The three queries are in sql/queries.sql, and each header states the decision it "
          "embodies rather than describing the syntax. q1 ranks recipes by weighted overlap. "
          "Salt, onion and garlic appear in 100% of the recipes, so counting shared "
          "ingredients or taking a plain Jaccard score leaves thousands of recipes tied and "
          "fills the page with dishes that use everything. Weighting by "
          "ingredient_stats.idf, that is ln((N+1)/(df+1)) + 1, makes one shared tomato "
          "(3.737794 at 10k) worth three shared salts (1.0); a minimum of two matched "
          "ingredients removes the single-hit tail; and the tie-break (matched_share, "
          "total_time_minutes, recipe_id) ends on a unique key, so that paging returns each "
          "recipe once."),
    ("p", "q2 has three traps. Optional filters must be tested with IS NOT TRUE rather than "
          "with (NOT want_vegetarian OR is_vegetarian): with a NULL flag the latter "
          "evaluates to NULL and the whole conjunction becomes unknown, which silently "
          "returns no rows at all. Range filters must run on recipes.estimated_* rather than "
          "on the ingredient-derived totals, or the 8,940 placeholder lines would silently "
          "drop their recipes - an incomplete data fact is not a property of the dish. And "
          "the parameters must sit in a FROM subquery rather than in a WITH clause: a "
          "(p.x IS NULL OR col = p.x) predicate becomes an index condition only if the "
          "planner can fold it to a constant, which it does for a pulled-up subquery and "
          "cannot do for a CTE referenced more than once, and the difference is a bitmap "
          "index scan of 14 rows against a sequential scan of 9,997 with a join filter. The "
          "API faces the same choice: bound parameters cannot be folded, so it appends only "
          "the predicates the caller supplied."),
    ("p", "q3 uses plainto_tsquery, so that arbitrary user text cannot raise a syntax error, "
          "and calls ts_headline only after the LIMIT, so that highlighting costs 20 rows "
          "rather than 9,997. The three files take their parameters as literals inside a CTE "
          "or a FROM subquery instead of as psql variables, so that each runs unchanged from "
          "psql, from DBeaver and from the benchmark driver, and the documented "
          "$1 ... $n signature at the top of each query is the contract with Part C."),
    ("sec", "6.2 Rebuild and Verification"),
    ("p", "The database is rebuilt by four commands: create the database, run sql/schema.sql "
          "(0.05 s), run Part A's loader (1.77 s), run sql/index.sql (1.19 s). The last "
          "creates the four indexes and ANALYZEs all eleven tables; it is idempotent, so it "
          "doubles as the statistics refresh after a restore - which matters, as the closing "
          "paragraph of section 6.4 explains. The result was then checked against Part A's "
          "manifest and against the schema invariants of section 5.4 (Table 6.1)."),
    ("caption", "Table 6.1  Verification of the load"),
    ("table", 2,
     ["Check", "Result"],
     [["Row counts against Part A's manifest", "11 of 11 tables match"],
      ["Lossless merge of duplicate ingredient lines",
       "95,912 lines carry 103,908 raw rows, matches_raw_source = true"],
      ["Orphan rows across all foreign keys", "0 in every referencing column"],
      ["1:1 extensions of recipes",
       "every recipe has exactly one nutrition, allergen, dietary-audit and "
       "search-document row; 0 missing"],
      ["Denormalised counters against the child tables",
       "0 disagreements over 9,997 recipes (ingredient_count, step_count, allergen_count)"],
      ["Quantity placeholders",
       "8,940 placeholder lines, 0 inconsistent, 0 parsed rows without grams"],
      ["IDF weights", "1.000000 to 3.737794; exactly three ingredients at 1.0 (salt, "
       "onion, garlic)"],
      ["Dietary audit", "10,862 conflicts, split 3,259 / 1,740 / 5,863 as Chapter 1 reports"]],
     [8.0, 6.6], 10),
    ("p", "Constraints were tested by trying to break them, not by reading them. Five cases, "
          "each inside a transaction that is rolled back, raise the errors they should: an "
          "ingredient line for a non-existent recipe violates ingredients_recipe_id_fkey; "
          "changing total_time_minutes without touching prep and cook violates "
          "total_time_is_prep_plus_cook; spice_level 'Extreme' violates "
          "recipes_spice_level_check; a numeric value written into a placeholder line "
          "violates placeholder_has_no_value; and incrementing allergen_count without "
          "setting a flag violates allergen_count_matches_flags. The point is not that the "
          "constraints exist but that dirty data cannot come back in: a future import which "
          "reintroduces the defects Chapter 1 removed will fail loudly instead of loading "
          "quietly."),
    ("sec", "6.3 Benchmark Design"),
    ("p", "Two schemas hold identical data. t_small, t_medium and t_large carry the four "
          "indexes; t_small_noidx, t_medium_noidx and t_large_noidx carry none but are "
          "otherwise the same tables, with the same rows and the same statistics. Each cell "
          "is the median of 12 EXPLAIN (ANALYZE) runs, six in one pass and six in a second "
          "pass taken in the opposite configuration order, so that a drift in machine load "
          "cannot systematically favour one configuration; both configurations return the "
          "same rows in every cell (Table 6.2)."),
    ("p", "The environment is one laptop, and it is stated because it bounds what the numbers "
          "mean: PostgreSQL 17.12 (Postgres.app) at 127.0.0.1:5432, default configuration - "
          "shared_buffers 128 MB, work_mem 4 MB, parallel query at its defaults - and a "
          "single session, with no warm-up beyond the ANALYZE that sql/index.sql runs. The "
          "50k and 200k tiers come from Part A's replication script with a fixed seed, so "
          "they preserve each column's marginal distribution and the foreign-key structure "
          "but not the correlation between ingredients and cuisines; section 6.5 counts that "
          "as a limitation rather than as a property of the design."),
    ("sec", "6.4 Results"),
    ("p", "Table 6.2 is the whole experiment and Figure 6.1 is the same numbers as a picture. "
          "Three results hold at every tier: q3 gains a factor of 22 from the GIN index and "
          "would be unusable without it; q2 gains 2.1 to 3.6 from a composite index plus a "
          "partial index; and q1 gains least and most erratically, because its plan is the "
          "one the planner is willing to change."),
    ("caption", "Table 6.2  Query time at three tiers, median of 12 runs (ms)"),
    ("table", 6,
     ["Scale (recipes)", "Query", "Rows", "No index", "Four indexes", "Speed-up"],
     TIMINGS,
     [3.3, 1.5, 1.3, 2.9, 3.1, 2.5], 10),
    ("fig", "timings.png", 14.0,
     "Figure 6.1  Query time by tier and configuration, median of 12 runs"),
    ("p", "q1 at 10k is the instructive cell. Both plans are Hash Join over Seq Scan on "
          "ingredients: the planner prices three covering-index probes producing 4,014 "
          "postings, plus one primary-key lookup per posting, against one sequential scan of "
          "a 15 MB heap and a hash join, and the two come out close enough that the choice "
          "moves between runs. An earlier recording of the same data chose the index (2.644 "
          "ms against 8.850 ms, 3.3x); twenty minutes after this run, with autovacuum-"
          "refreshed estimates, the same build produced Index Only Scan and 2.9-3.2 ms. The "
          "index is never the slower option; whether it is read at all is a planner "
          "decision, and at 50k (19,812 postings, 73 MB heap) the planner starts taking it "
          "consistently, saving 15 ms per call, and at 200k (79,063 postings, 293 MB heap) "
          "99 ms. The honest statement is therefore conditional - 1.0x when the planner "
          "declines the index, about 3x when it accepts - and the operational conclusion "
          "belongs to Part C: q1 does not belong on a keystroke handler at any tier, because "
          "its remaining cost is the aggregation of tens of thousands of postings rather "
          "than the scan."),
    ("p", "The first version of this benchmark alternated configurations inside a block, and "
          "it produced a tie at 10k for q1 (17.41 ms against 17.30 ms) that did not survive "
          "inspection. The two schemas occupy 57.7 MB and 46.4 MB, so together they exceed "
          "shared_buffers (128 MB) and every switch evicted the other configuration's heap: "
          "both were reading from disk and the few milliseconds the index saves were buried "
          "in I/O. The protocol now measures one configuration at a time, 12 runs, second "
          "pass reversed. The fix is corroborated where it should be: at 200k neither working "
          "set fits in memory, and the two protocols agree to within 3% (269.8 against 261.6 "
          "ms with indexes, 361.2 against 360.5 ms without), which is the evidence that the "
          "10k discrepancy was cache behaviour rather than an artefact of the new protocol."),
    ("p", "Absolute times are a property of the machine, not of the design, and they move: "
          "two runs of the same script on the same data differ by up to a factor of two under "
          "other load. The report therefore quotes medians, publishes the minimum beside them "
          "(interference only ever adds time, so the minimum is the closest estimate of true "
          "cost), and states spread. At 10k every series stays within 10% of its median. At "
          "50k q1 is bimodal, 16.5 to 60.2 ms, because it is the plan that flips; it is the "
          "only cell whose spread changes its own ratio, so Table 6.2 quotes the conservative "
          "1.45x and the text quotes the 2.88x that the minimum implies. Every other cell has "
          "a max/min ratio between 1.05 and 1.5. Conclusions are drawn from ratios and plan "
          "shapes, never from the third significant digit of a millisecond."),
    ("p", "What the two configurations cost to build matters as much as what they save "
          "(Table 6.3). Indexing takes 1.16 s and 11 MB at 10k, 4.38 s and 54 MB at 50k and "
          "11.09 s and 208 MB at 200k, which is 18% of the total build time and 18% of the "
          "footprint at the largest tier - cheap next to the 22x it buys on q3 and the "
          "repeated 99 ms it buys on q1. The four tables a scale tier does not ship are "
          "derived by Part B's own script from the seven it does, and the derivation is "
          "proved against Part A's originals at 10k, where both exist: 0 differing rows in "
          "all four tables."),
    ("caption", "Table 6.3  Cost of building and indexing each tier"),
    ("table", 8,
     ["Scale", "Recipes", "Lines", "Load s", "Derive s", "Index s", "Size, indexed",
      "Size, no index"],
     BUILD,
     [1.5, 1.8, 1.9, 1.5, 1.7, 1.5, 2.4, 2.3], 10),
    ("p", "Three artefacts make these numbers checkable rather than memorable. The per-run "
          "evidence is a CSV from which the figure and every number in this chapter are "
          "read; the plan chosen for each cell is captured beside its timing, so a claim "
          "about an index can be checked against a node name; and the data dictionary is "
          "generated from pg_catalog, refusing to write a file when any of the 125 columns "
          "lacks a description, so it cannot fall behind sql/schema.sql. A pg_dump archive of "
          "the finished database reproduces the state in one command, with one trap worth "
          "knowing: pg_restore does not carry pg_statistic, and q2 runs 0.61 ms on default "
          "selectivity guesses against 0.30 ms after ANALYZE, because only then does the "
          "planner see the vegetarian and gluten-free predicates and switch from the "
          "composite index to the much narrower partial one. Same rows, same SQL, half the "
          "time: statistics are part of the index design."),
    ("sec", "6.5 Discussion, Limitations and Conclusion"),
    ("p", "The performance result is not 'indexes are faster'. It is a mapping from access "
          "pattern to access path: equality columns then a range column with the display "
          "columns in INCLUDE for q2, a partial index exactly as wide as the predicate q2 "
          "writes, a GIN index on the exact to_tsvector expression q3 repeats, and a covering "
          "index for q1 that the planner accepts once the fact table outgrows the cache. Two "
          "chapters of design produce three sentences of operational advice, and that ratio "
          "is the result: every index was derived from a query, and every query was measured "
          "against the schema it was written for."),
    ("p", "The limitations below are the price of those choices, each stated with what "
          "removing it would cost:"),
    ("num", [
        "The benefit of an index is a property of the plan, not of the index. At 10k the "
        "same index over the same rows yields 1.0x or 3.3x depending on estimates that "
        "autovacuum can change within minutes, so a report that quotes one number without "
        "the plan invites a reader to measure the opposite result.",
        "The measurement environment and the working set interact. The first protocol was "
        "invalidated by 104 MB of tables against a 128 MB shared_buffers; any benchmark that "
        "switches between configurations must first check whether they can coexist in cache, "
        "or prove the equivalence at a tier where neither fits, as is done here at 200k.",
        "The scale tiers are synthetic. Replication with a fixed seed preserves each column's "
        "marginal distribution and the referential structure, but not the correlation between "
        "ingredients and cuisines, so the 200k figures describe how the plans and costs scale "
        "rather than what a real 200k catalogue would cost.",
        "Deferred foreign keys move an error from the offending statement to COMMIT. That is "
        "what makes a child-before-parent load possible in one transaction, but it also means "
        "an application that inserts incrementally accumulates checks until commit and cannot "
        "attribute a failure to a statement.",
        "Five of the six deliberate redundancies are cross-table invariants that no CHECK can "
        "express, so they are guaranteed by a verification procedure rather than by the "
        "constraint system. An import that skips the verification step can break "
        "ingredient_count silently, and no constraint will object.",
        "The benchmark is single-session: it measures no contention, no lock waits, and at "
        "10k nothing from a truly cold cache. Parallel query is left at its defaults, which "
        "appears at 200k as Gather Merge plans; another setting would move the absolute "
        "numbers without changing the ordering of the three queries.",
        "is_halal remains unverified. It is exposed as halal_proxy and is not offered as a "
        "filter in q2, because a filter that silently returns the wrong recipes is worse than "
        "a missing feature."]),
    ("p", "Read together, the two chapters answer the question the product actually asks: "
          "whether one schema of this shape can serve three access patterns, and at what "
          "price. It can - q2 and q3 are cheap because the model puts the filter columns and "
          "the search text where an index can reach them, while q1 stays expensive because "
          "its cost is the aggregation of tens of thousands of posting lists, which no schema "
          "design removes. Part C inherits exactly that split: q2 and q3 on the request path, "
          "q1 behind a cache or a precomputed ranking table, with the medians in Table 6.2 as "
          "its budget."),
]
# --------------------------------------------------------------------------- #
# chapter content, Chinese
# --------------------------------------------------------------------------- #
ZH_BLOCKS = [
    ("title", "5. 数据库设计"),
    ("sec", "5.1 设计目标与范围"),
    ("p", "第 1 章交付了 11 个已清洗的关系，描述 9,997 条菜谱。但一条菜谱此时仍只是一个"
          "配料集合，而产品要问它三个问题：手头的配料能做哪些菜、哪些菜满足一组筛选条件、"
          "哪些菜与一段文本匹配。本章把这些关系变成一个能回答这三个问题的数据库：概念模型、"
          "关系模式及其范式论证、物理层（类型、键、约束）、数据字典，以及三条查询将要使用的"
          "四个二级索引。第 6 章实现这三条查询，并在 1 万、5 万、20 万条菜谱三条规模上测量"
          "索引究竟带来了什么。"),
    ("p", "本章的贡献是：(i) schema v1.0 的实体—联系模型（图 5.1），逐属性对照已建成的"
          "数据库校验过，因此图描述的是真实存在的库，而不是设想的库；(ii) 11 个关系、125 个"
          "列，每个关系写明它存储的粒度并给出第三范式论证，另加刻意保留的六处冗余及其各自"
          "代价的清单；(iii) 10 个外键与 56 条 CHECK 约束，而且是被实际触发过的，不只是声明"
          "——Part A 独立编写的装载器对这套 schema 装载零错误；(iv) 由 pg_catalog 生成的"
          "数据字典：每一列的类型、键、约束、覆盖它的索引与一行含义，生成器在任一列缺少说明"
          "时拒绝写文件；(v) 四个二级索引，每个都由交付 SQL 中的一条访问路径推出，并明确"
          "列出刻意不加索引的列及其理由；(vi) 对“装载完整、约束确实生效”的验证——11/11 张表"
          "的行数与 Part A 的清单完全一致、8 项完整性检查、5 个反向测试、0 条孤儿行；"
          "(vii) 双配置基准测试（数据完全相同，只有索引有无之别），规模为 9,997 / 49,985 / "
          "199,940 条菜谱，每个单元 12 次计时，并把每个单元选中的执行计划与耗时一并留档；"
          "(viii) 可复现性：四条命令即可重建数据库，而这两章里的每张表、每个数字与每张图都"
          "从证据文件读取，而不是手抄。"),
    ("p", "测量结果并不均衡，而不均衡本身就是结论。全文检索在三档上分别获得 22.0x、22.1x、"
          "22.7x——几乎持平，因为索引消掉的是每行一次 to_tsvector 调用，查询里再无别的变化。"
          "筛选面板获得 3.6x、2.8x、2.1x。反向配料检索在 1 万档只有 1.0x，因为规划器宁可选"
          "哈希连接而不用索引；从 5 万档起索引被采用，中位数 1.4x、最快一次 2.9x。索引的功效"
          "不能用单个数字报告：它是执行计划的属性，而计划随表规模改变（6.4 节）。"),
    ("sec", "5.2 概念结构设计：实体—联系模型"),
    ("p", "图 5.1 是 sql/schema.sql 背后的概念模型，它包含五样东西。一个菜系维度 cuisines，"
          "与菜系所提供的类别之间是多对多联系，落在 cuisine_category 上：5 个菜系、25 个组合，"
          "组合本身即主键，于是多对多被存成一个关系，而不是一个逗号分隔的字符串。一个菜谱实体 "
          "recipes，一条菜谱一行，承载筛选面板要读的东西：菜系、类别、总时长、饮食标志、评分、"
          "成本。两条挂在菜谱上的多方事实——ingredients 是“每条菜谱 × 每条配料行”一行"
          "（95,912 行），steps 是“每条菜谱 × 每个步骤”一行（84,616 行）——它们必须是独立的"
          "关系，因为一条菜谱的配料数与步骤数都无上界，也因为 q1 要从配料进入模型，而不是从"
          "菜品进入。最后是一个配料维度 ingredient_master，57 个规范配料：源数据用自由文本写"
          "配料，若没有这一行规范记录，'tomato'、'Tomato' 与 'tomatoes' 就是三样东西，任何"
          "排序权重都无从计算。"),
    ("p", "有四个关系是菜谱实体的纵向切分，而不是新的概念：nutrition、recipe_allergens、"
          "recipe_dietary_audit 与 recipe_search_document，各自恰好一条菜谱一行，由不同的流水线"
          "阶段写入、被不同的消费者读取。正是这种切分让 recipes 保持在 1.7 MB，也才让 q2 的顺序"
          "扫描便宜；对 recipe_search_document 而言道理相反，否则拼接文本会留在热表里，让它宽"
          "四倍。ingredient_master 的两个 1:1 扩展同理：ingredient_stats 存 doc_freq 与 idf"
          "（派生值，但 q1 每次调用都要用），每次调用只访问它一次，而不是与 95,912 行的事实表"
          "连接。图中的基数就是约束所强制的基数：cuisines 到 recipes、到 cuisine_category 是 "
          "1:N；recipes 到 ingredients、到 steps 是 1:N；recipes 到它的四个扩展是 1:1；"
          "ingredient_master 到 ingredients 是 1:N，到 ingredient_stats 是 1:1。"),
    ("p", "这张图不是示意图。docs/evidence/er_attribute_check.txt 记录了如下校验：图上画出的"
          "每个属性都存在于已建成的数据库中，每个 PK/FK 标记都与 pg_constraint 一致，因此图"
          "不能声称数据库并不具备的实体或联系。它天生密集——11 个关系连同各自的关键属性——"
          "本文按版心宽度印刷；矢量原件见 docs/figures/er-diagram.svg，各关系的键与行数是"
          "表 5.1，完整属性清单见 5.5 节的数据字典。"),
    ("fig", "er-diagram.png", 14.6, "图 5.1  schema v1.0 的实体—联系图"),
    ("sec", "5.3 逻辑结构设计：关系、粒度与第三范式"),
    ("p", "物理库是 11 个关系、125 个列：103,908 条原始配料行无损合并为 95,912 行配料明细，"
          "其上挂着 84,616 条步骤、57 个规范配料、5 个菜系与 25 个菜系—类别组合（表 5.1）。"
          "带四个索引时，1 万档数据库共占 53 MB，其中表数据 31 MB、索引 13 MB，其余是 TOAST、"
          "空闲空间与系统目录。每个关系都在 CREATE TABLE 顶部的注释里写明自己的粒度，因为"
          "粒度决定键，而键是每一个范式论证的对象。"),
    ("caption", "表 5.1  关系、粒度、规模与主键"),
    ("table", 5,
     ["关系", "一行代表的粒度", "10k 行数", "列数", "主键"],
     RELATIONS,
     [3.3, 4.5, 1.9, 1.3, 3.6], 10),
    ("p", "第 1 章留下的七条规则决定了 schema 可以假设什么：配料查找一律用 "
          "ingredients.canonical_id 连接，绝不用自由文本名称；排序权重取自 "
          "ingredient_stats.idf，由 Part A 计算；过敏原排除检验 recipe_allergens 的十个 "
          "has_* 标志，而不是旁边的展示字符串；全文检索读 "
          "recipe_search_document.search_document；steps.estimated_time_minutes 不是时长"
          "指标（它在 9,997 条菜谱中只有 51 条与总时长一致）；is_halal 从未被验证，只能从 "
          "recipe_dietary_audit.halal_proxy 读取；cuisines.categories 是展示字符串，q2 绝不"
          "拿它做筛选。这七条同时写在 README.md 与 docs/HANDOFF.md 里，使 API 与本章不会各说各话。"),
    ("p", "列名逐字沿用 CSV 表头。Part A 的装载器按位置寻址列，Part C 按字段映射实体，改名会"
          "同时打断两者，且毫无收益。同样的理由也决定了版本策略：schema v1.0 冻结，之后的"
          "任何变更都要记录改了什么、为什么、影响谁、何时生效。新增对象——视图、API 自己的表、"
          "额外的索引——无需这套手续；而重命名一列或放宽一条 CHECK 则需要。"),
    ("p", "七个关系是实体或维度，四个是派生表；每张表都相对于其 CREATE TABLE 顶部写明的粒度"
          "满足第三范式：ingredients 是“每条菜谱 × 每个规范配料”一行，steps 是每步一行，"
          "nutrition 是每条菜谱一行。被否决的方案值得点名，因为它是显而易见的设计：一张扁平"
          "菜谱表加一个逗号分隔的配料列，q3 只能用 LIKE 扫描，q1 根本无法在查询时解析字符串"
          "来回答，而且无法约束过敏原标志与自身配料表一致。11 张表、每条查询一次连接，是让"
          "数据库能检查不变式所付的一次性代价。"),
    ("p", "表 5.2 把这个论证逐关系写出来，用函数依赖而不是断言。有三条值得说明。recipes 是最"
          "简单的情形：35 个属性只有一个候选键，因此既不存在对键的一部分的依赖，也不存在对"
          "非键属性的依赖。ingredients 才是设计真正发生的地方：源数据在 95,912 行里逐行携带"
          "配料的类别与过敏原，于是 canonical_id → category、allergens、is_meat_fish 会作为"
          "传递依赖成立，同样的 57 个事实会被写 95,912 遍，而 'tomato' 与 'Tomato' 可以同时"
          "存在。拆出 ingredient_master 让这 57 行成为唯一事实来源，并把“哪些菜谱用了番茄”"
          "从 LIKE '%tomato%' 扫描变成对短键的索引探测。ingredient_master 自身有两个候选键"
          "——canonical_id 与 canonical_name——因此每个决定因素都是键，该关系同时满足 BCNF。"),
    ("p", "这个论证不覆盖的是物化。ingredient_stats 与 recipe_search_document 是刻意派生的，"
          "ETL 在每个规模档都重算二者。范式论证说明的是没有任何事实被存两遍以致自相矛盾；它并"
          "不说明某张表不是出于速度而从别的表算出来的。5.4 节列出这样做的六处及其各自代价，"
          "以便读者把模型与叠加其上的性能选择分开。"),
    ("caption", "表 5.2  函数依赖与范式判定"),
    ("table", 3,
     ["关系", "函数依赖", "范式判定"],
     FD_ZH,
     [3.3, 6.3, 5.0], 10),
    ("sec", "5.4 物理结构设计：类型、约束与刻意的冗余"),
    ("p", "十个外键全部 DEFERRABLE INITIALLY DEFERRED。这是硬要求而不是偏好：Part A 的装载器"
          "在同一个事务里先写 recipes 再写 cuisines，立即检查的外键会在第三条 COPY 处中断。"
          "延迟检查还省掉每插入一行一次探测，这也是整库装载只需 1.77 s 的部分原因。代价是违反"
          "要到 COMMIT 时才暴露，因此“父行缺失”的反向测试在事务内先执行 SET CONSTRAINTS ALL "
          "IMMEDIATE，让错误出现在可被读取的位置。"),
    ("p", "列类型白送一部分领域约束：标识符保持 text，因为它们是出现在 API 响应里的业务键；"
          "分钟数与计数器用 smallint，因为没有一项会超过 32,767；rating 用 numeric(2,1)，"
          "于是 4.75 根本插不进去；成本用 numeric(6,2)，因为用浮点数记钱会积累错误方向上的"
          "误差；date_added 是 date 而不是 text，于是对它的范围条件仍是范围条件。可空性同样是"
          "设计陈述：API 读取的每个属性都是 NOT NULL，整个 schema 里仅有的两个可空列是 "
          "recipes.estimated_total_g 与 recipes.estimated_g_per_serving，因为 8,940 条占位符"
          "行算不出重量。一个不必区分“未知”与“缺失”的前端，才不会把空字段渲染成 0。"),
    ("p", "56 条 CHECK 约束承担其余的领域知识。真正起作用的是："
          "total_time_is_prep_plus_cook；spice_level 只允许四个取值；占位符三元组 "
          "placeholder_has_no_value、placeholder_has_code、placeholder_dimension_is_na——"
          "它们合起来表示占位符从不带数字、总带代码、维度必为 'na'；"
          "allergen_count_matches_flags；doc_freq_within_total；以及 rating 介于 0 与 5。"
          "它们是 ETL 之后的第二道防线，并且被当作第二道防线实测过：Part A 的装载器对这套 "
          "schema 装载零错误，这就是两套独立编写的规则彼此一致的证据。"),
    ("p", "六处冗余是刻意的，每一处都记录了它索取的代价（表 5.3）。其中五处是 CHECK 无法表达的"
          "跨表不变式——例如一条菜谱的 ingredient_count 必须等于它的配料行数——因此它们靠每次"
          "装载后的测量来保证，而不是靠约束系统。这也是 6.2 节把“不一致”报成一个数字、而不"
          "直接断言 ETL 正确的原因。"),
    ("caption", "表 5.3  刻意反规范化及其代价"),
    ("table", 3,
     ["冗余列", "原因", "代价"],
     [["recipes：ingredient_count、step_count、allergen_count、estimated_total_g、"
       "estimated_g_per_serving、calories_per_serving",
       "q1 与 q2 要筛选、排序、展示它们；若每次请求都对 95,912 行做聚合，两条查询都会被"
       "聚合主导",
       "必须与子表一致；每次装载后验证，9,997 条中 0 处不一致（表 6.1）"],
      ["recipes：is_vegetarian_raw、is_vegan_raw、is_gluten_free_raw",
       "与重算标志之间的 3,259 / 1,740 / 5,863 处分歧是本项目的发现，不是该被藏掉的错误",
       "多出四个布尔列，且读者必须知道该用哪一组"],
      ["cuisines：categories",
       "原样来自源数据，由应用渲染",
       "违反 1NF，故另复制进 cuisine_category；该列从不用于筛选"],
      ["ingredients：canonical_name",
       "API 只对单条菜谱返回配料名，最多 20 行，连接 57 行的维度表毫无收益",
       "规范名若改名需重新渲染；连接一律用 canonical_id"],
      ["ingredient_stats：doc_freq、idf、share_pct",
       "q1 每次调用都需要，且对所有菜谱完全相同",
       "每个规模档重算；盐、洋葱、大蒜恰为 1.0，番茄 3.737794"],
      ["recipe_search_document：search_document、doc_length",
       "用一个 GIN 索引替代查询时连接四张表",
       "约 5 MB 与一个 ETL 步骤；配料行变动时必须重建"]],
     [4.6, 4.8, 5.2], 10),
    ("p", "recipe_allergens 看起来违反第一范式，其实没有：十个 has_* 列是十个不同的属性（十类"
          "过敏原），而不是同一个属性的十个取值。真正的冗余列是它们旁边的 allergens 文本，"
          "保留是因为应用要渲染它；q2 筛选的是 has_*，而 allergen_count_matches_flags 保证"
          "计数器等于为真的标志数。recipes 刻意把 is_vegetarian_raw、is_vegan_raw、"
          "is_gluten_free_raw 与重算标志并列存放：3,259 / 1,740 / 5,863 处分歧是本项目的"
          "结论，只存修正后的值会把它藏起来。"),
    ("sec", "5.5 数据字典"),
    ("p", "数据字典不是写在 schema 旁边的文档，而是 schema 的一个视图。"
          "tools/gen_data_dictionary.py 读 pg_attribute、pg_constraint 与 pg_index，并在 125 "
          "个列中任一列缺少人工撰写的说明时拒绝写文件，因此加进 sql/schema.sql 的列不可能只"
          "出现在数据库里而不出现在字典里——字典会给出它的类型、键、约束以及覆盖它的索引。"
          "表 5.4 完整复现 recipes 的 35 个列，也就是三条查询都要读的那个关系；其余 90 个列"
          "在 docs/data_dictionary.md 第 2 节，与 10 个外键、56 条 CHECK 约束以及 API 必须遵守"
          "的读取规则并列。Part A 的数据字典回答的是同一批列的另一类问题——定义域、来源与源"
          "字段的转换规则——本字典回答的是 PostgreSQL 实际强制了什么、以及一行如何被取到。"
          "加上 11 个主键与 ingredient_master.canonical_name 上的 UNIQUE 键，全库共有 16 个"
          "索引对象。"),
    ("caption", "表 5.4  数据字典：recipes 的 35 个列"),
    ("table", 4,
     ["列名", "类型", "键与约束", "含义"],
     RECIPES_ZH,
     [3.0, 1.9, 4.0, 5.7], 10),
    ("p", "沿表往下读，设计就浮现出来。可空性不是“可选”的同义词：只有 estimated_total_g 与 "
          "estimated_g_per_serving 允许 NULL，因为 8,940 条配料行是数量占位符，占位符算不出"
          "重量。重算的饮食标志与原始标志并列存放，这是为审计刻意保留的重复，因为分歧计数"
          "本身就是本项目的结果。四个计数器与两个重量列是 5.4 节辩护过的物化总量。而约束列写"
          "的是“检查了什么”而不是“想表达什么”：total_time_minutes 上挂着 "
          "total_time_is_prep_plus_cook，所以本文声称的算术就是数据库实际强制的算术。"),
    ("sec", "5.6 索引设计与访问路径"),
    ("p", "只建四个索引，其余一律不建（表 5.5）。每个索引都由 sql/queries.sql 中的一条访问路径"
          "推出，文件同时记录了不加索引的列，使读者能区分“决策”与“遗漏”。在 1 万档，四个"
          "索引共 5.6 MB，对应 31 MB 表数据。"),
    ("caption", "表 5.5  二级索引"),
    ("table", 4,
     ["索引", "10k 大小", "查询", "设计要点"],
     [["idx_ingredients_canonical", "4.0 MB", "q1",
       "btree (canonical_id) INCLUDE (recipe_id)；覆盖载荷让 q1 探测三个配料时不必回表"],
      ["idx_recipes_cuisine_category_time", "584 kB", "q2",
       "btree (cuisine, category, total_time_minutes) INCLUDE (calories_per_serving, "
       "estimated_cost_usd, rating)；两个等值列在前、范围列在后，展示列随行"],
      ["idx_recipes_veg_gf_time", "40 kB", "q2",
       "部分索引 btree (total_time_minutes) WHERE is_vegetarian AND is_gluten_free；"
       "仅存 1,746 行，q2 的 90 分钟上界读其中 496 条"],
      ["idx_search_document_fts", "1.1 MB", "q3",
       "GIN on to_tsvector('english', search_document)；查询必须逐字重复该表达式与配置"]],
     [5.0, 2.0, 1.2, 6.4], 10),
    ("p", "三条规则促成了这些定义。等值列在前、范围列在后，因为范围列一旦排在键前面，其后的"
          "列就失去作为检索键的能力。展示列放进 INCLUDE，使计划可以停留在索引内。部分索引的"
          "谓词必须与查询写法完全一致，因为只有当规划器能证明查询谓词蕴含索引谓词时才会选用"
          "它：该索引只存 9,997 条中的 1,746 条（17.5%），q2 的 90 分钟上界读 496 个索引条目，"
          "而不是扫描 9,997 行。"),
    ("p", "全文索引建在 to_tsvector('english', search_document) 上，查询也逐字重复这个表达式"
          "与配置。没有任何机制强制这一点。把 'english' 写成 'simple'、加上 unaccent、或把配置"
          "作为参数传入，查询仍然返回正确的行——只是走顺序扫描，慢 22 倍，而且毫无告警。这是"
          "唯一一处“静默错误的代价很高”的地方，因此文件里写了注释，而证据目录里的计划留档正"
          "是能揭穿它的东西。"),
    ("p", "刻意不加索引的列是：ingredients.recipe_id——主键 (recipe_id, ingredient_number) 本身"
          "就是以该列打头的 btree；recipe_allergens.has_*——每条菜谱一行、按主键到达、十个"
          "选择性极低的布尔列，加索引只会增加写代价；单独用 recipes.cuisine——它是复合索引的"
          "前导列；以及 recipes.calories_per_serving 与 nutrition.calories——它们要么已被 "
          "INCLUDE 携带，要么通过 1:1 主键连接取得。"),
    ("chap", "6. 查询实现与性能评估"),
    ("sec", "6.1 三条查询的实现"),
    ("p", "三条查询在 sql/queries.sql 中，每段开头的注释写明它所体现的决策，而不是复述语法。"
          "q1 按加权重合度排序。盐、洋葱、大蒜出现在 100% 的菜谱中，因此按共享配料计数、或"
          "直接用 Jaccard 相似度，会让上千条菜谱并列，页面被“什么都放的菜”填满。按 "
          "ingredient_stats.idf（即 ln((N+1)/(df+1)) + 1）加权后，共享一个番茄（1 万档为 "
          "3.737794）等于共享三个盐（1.0）；至少命中两个配料的下限切掉单命中长尾；排序键 "
          "(matched_share, total_time_minutes, recipe_id) 以唯一键收尾，保证翻页时每条菜谱"
          "只出现一次。"),
    ("p", "q2 有三个陷阱。可选筛选必须用 IS NOT TRUE 判断，而不是 "
          "(NOT want_vegetarian OR is_vegetarian)：当标志为 NULL 时后者求值为 NULL，整个合取"
          "变成 unknown，查询会静默地返回零行。范围筛选必须作用在 recipes.estimated_* 上，"
          "而不是配料派生的合计上，否则 8,940 条占位符行会静默带走它们的菜谱——数据不完整"
          "并不等于这道菜不满足条件。参数必须放在 FROM 子查询里而不是 WITH 子句中："
          "(p.x IS NULL OR col = p.x) 只有能被折叠成常量才会成为索引条件，提升上来的子查询"
          "可以，被引用多次的 CTE 不行，差别是走位图索引扫描，还是对 9,997 行做带连接过滤的"
          "顺序扫描。API 面临同样的选择：绑定参数无法折叠，因此它只拼接调用方真正给出的谓词。"),
    ("p", "q3 用 plainto_tsquery，使任意用户文本都不会引发语法错误；ts_headline 放在 LIMIT 之后"
          "调用，因此高亮只处理 20 行而不是 9,997 行。三个文件把参数写成 CTE 或 FROM 子查询"
          "里的字面量，而不是 psql 变量，于是它们在 psql、DBeaver 和基准测试驱动中都能原样"
          "运行；每条查询顶部记录的 $1 … $n 签名是与 Part C 的契约。"),
    ("sec", "6.2 重建与验证"),
    ("p", "数据库由四条命令重建：建库、运行 sql/schema.sql（0.05 s）、运行 Part A 的装载器"
          "（1.77 s）、运行 sql/index.sql（1.19 s）。最后一步创建四个索引并对 11 张表执行 "
          "ANALYZE；它是幂等的，因此也兼作恢复之后的统计信息刷新——这一点很重要，6.4 节最后"
          "一段会给出原因。随后对照 Part A 的清单与 5.4 节的 schema 不变式逐项检查（表 6.1）。"),
    ("caption", "表 6.1  装载验证"),
    ("table", 2,
     ["检查项", "结果"],
     [["与 Part A 清单的行数核对", "11/11 张表完全一致"],
      ["重复配料行的无损合并", "95,912 行承载 103,908 条原始行，matches_raw_source = true"],
      ["所有外键上的孤儿行", "每个引用列均为 0"],
      ["recipes 的 1:1 扩展",
       "每条菜谱恰有一行 nutrition、过敏原、饮食审计与检索文档；0 缺失"],
      ["反规范化计数器与子表",
       "9,997 条菜谱中 0 处不一致（ingredient_count、step_count、allergen_count）"],
      ["数量占位符", "8,940 条占位符行，0 处自相矛盾，0 条已解析行缺克重"],
      ["IDF 权重", "1.000000 至 3.737794；恰有三个配料取 1.0（盐、洋葱、大蒜）"],
      ["饮食审计", "10,862 处冲突，按 3,259 / 1,740 / 5,863 拆分，与第 1 章一致"]],
     [8.0, 6.6], 10),
    ("p", "约束是通过尝试破坏它来测试的，而不是读一遍。五个用例各自在回滚的事务中报出对应的"
          "错误：为不存在的菜谱插入配料行，违反 ingredients_recipe_id_fkey；只改 "
          "total_time_minutes 而不动准备与烹饪时间，违反 total_time_is_prep_plus_cook；"
          "spice_level 取 'Extreme'，违反 recipes_spice_level_check；在占位符行写入数值，"
          "违反 placeholder_has_no_value；不设标志却增加 allergen_count，违反 "
          "allergen_count_matches_flags。要点不是约束存在，而是脏数据进不来：将来若有导入"
          "重新引入第 1 章清掉的缺陷，它会大声失败，而不是悄悄装载。"),
    ("sec", "6.3 基准测试设计"),
    ("p", "基准测试比较两个持有相同数据的 schema。t_small、t_medium、t_large 带四个索引；"
          "t_small_noidx、t_medium_noidx、t_large_noidx 不带索引，但表、行与统计信息完全相同。"
          "每个单元是 12 次 EXPLAIN (ANALYZE) 的中位数，一轮六次、第二轮的配置顺序相反，使"
          "机器负载的漂移无法系统性偏袒任一配置；两种配置在每个单元都返回相同的行（表 6.2）。"),
    ("p", "测量环境是一台笔记本，之所以写明，是因为它界定了这些数字的含义：PostgreSQL 17.12"
          "（Postgres.app），127.0.0.1:5432，默认配置——shared_buffers 128 MB、work_mem 4 MB、"
          "并行查询取默认值——单会话，除 sql/index.sql 执行的 ANALYZE 外不做预热。5 万与 20 万档"
          "由 Part A 的复制脚本以固定种子生成，因此保留了每列的边缘分布与外键结构，却不保留配料"
          "与菜系之间的相关性；6.5 节把它算作局限，而不是设计的性质。"),
    ("sec", "6.4 实验结果"),
    ("p", "表 6.2 是整场实验，图 6.1 是同一批数字的图像。三个结论在每个规模档都成立：q3 从 GIN "
          "索引获得 22 倍，没有它根本不可用；q2 从复合索引加部分索引获得 2.1 至 3.6 倍；q1 收益"
          "最小也最不稳定，因为它的计划正是规划器愿意改变的那一个。"),
    ("caption", "表 6.2  三个规模档的查询耗时，12 次运行的中位数（ms）"),
    ("table", 6,
     ["规模（菜谱数）", "查询", "返回行", "无索引", "四个索引", "加速比"],
     TIMINGS,
     [3.3, 1.5, 1.3, 2.9, 3.1, 2.5], 10),
    ("fig", "timings.png", 14.0,
     "图 6.1  各规模与各配置的查询耗时，12 次运行的中位数"),
    ("p", "1 万档的 q1 是最有教益的一个单元。两个计划都是 Hash Join 套 ingredients 的 "
          "Seq Scan：规划器把“三次覆盖索引探测产生 4,014 个 posting、每个 posting 一次主键"
          "查找”与“一次 15 MB 堆的顺序扫描加哈希连接”相比价，两者接近到选择会在多次运行间"
          "摆动。同一份数据更早的一次记录选了索引（2.644 ms 对 8.850 ms，3.3x）；本次运行"
          "二十分钟后，autovacuum 刷新了估计值，同一份构建给出 Index Only Scan 与 2.9–3.2 "
          "ms。索引从不是更慢的那个选项；它是否被读取是规划器的决定，而这个决定随表规模变化："
          "5 万档（19,812 个 posting、73 MB 堆）开始稳定采用，每次省 15 ms；20 万档（79,063 "
          "个 posting、293 MB 堆）省 99 ms。因此诚实的表述是有条件的——规划器拒绝时 1.0x，"
          "接受时约 3x——而运维结论属于 Part C：q1 在任何规模都不该挂在按键回调上，因为它"
          "剩余的成本是数万个 posting 的聚合，而不是扫描。"),
    ("p", "本基准的第一版在一个区块内交替配置，结果在 1 万档给 q1 一个“平局”（17.41 ms 对 "
          "17.30 ms），经不起推敲。两个 schema 分别占 57.7 MB 与 46.4 MB，合计超过 "
          "shared_buffers（128 MB），每次切换都把对方的堆逐出缓存：两边都在读磁盘，索引省下的"
          "几毫秒被 I/O 埋掉。现在的协议一次只测一个配置、12 次运行、第二轮反向。修正理应在"
          "该吻合的地方吻合：20 万档两个工作集都装不进内存，两种协议的结果相差 3% 以内（有"
          "索引 269.8 对 261.6 ms，无索引 361.2 对 360.5 ms），这正说明 1 万档的差异是缓存"
          "行为，而不是新协议引入的假象。"),
    ("p", "绝对耗时是机器的属性，不是设计的属性，而且会动：同一脚本、同一数据，在其他负载下"
          "两次运行可相差一倍。因此本章报中位数，同时并列最小值（干扰只会增加时间，所以最小值"
          "最接近真实成本），并交代离散度。1 万档每条序列都在中位数的 10% 以内。5 万档的 q1 "
          "呈双峰（16.5–60.2 ms），因为它是会翻转的那个计划；它是唯一一个离散度会改变自身"
          "比值的单元，因此表 6.2 取保守的 1.45x，正文补充最小值所隐含的 2.88x。其余单元的最大/"
          "最小比在 1.05 至 1.5 之间。结论取自比值与计划形状，绝不取自毫秒的第三位有效数字。"),
    ("p", "两种配置的构建代价与它们省下的时间同样重要（表 6.3）。建索引在 1 万档花 1.16 s、11 MB，"
          "5 万档 4.38 s、54 MB，20 万档 11.09 s、208 MB——在最大规模上占总构建时间的 18%、"
          "占体积的 18%，相对它在 q3 上买到的 22x、在 q1 上反复买到的 99 ms，这很便宜。规模档"
          "不自带的四张表由 Part B 自己的脚本从它自带的七张表派生，派生结果在两者共存的 1 万档"
          "与 Part A 的原始表对拍：四张表 0 行差异。"),
    ("caption", "表 6.3  各规模的构建与索引代价"),
    ("table", 8,
     ["规模", "菜谱", "配料行", "装载 s", "派生 s", "建索引 s", "大小（有索引）",
      "大小（无索引）"],
     BUILD,
     [1.9, 1.7, 2.3, 1.6, 1.5, 1.7, 2.1, 1.8], 9),
    ("p", "三件产物让这些数字可被核对，而不是只靠记忆。逐次运行的证据是一份 CSV，图表与本章的"
          "每个数字都从它读入；每个单元选中的计划与耗时并列留档，因此任何关于索引的断言都能"
          "对照一个节点名核实；数据字典由 pg_catalog 生成，125 个列中只要有一个缺描述就拒绝"
          "写文件，因此它不可能落后于 sql/schema.sql。用 pg_dump 归档成品库，一条命令即可复现"
          "该状态，只有一个值得知道的陷阱：pg_restore 不携带 pg_statistic，q2 在默认选择性"
          "猜测下要 0.61 ms，ANALYZE 之后只要 0.30 ms，因为只有那时规划器才看得见素食与无麸质"
          "谓词，并从复合索引切到窄得多的部分索引。同样的行、同样的 SQL，一半的时间：统计信息"
          "是索引设计的一部分。"),
    ("sec", "6.5 讨论、局限与结论"),
    ("p", "性能的结论不是“索引更快”，而是从访问模式到访问路径的一张映射：q2 用等值列在前、"
          "范围列在后、展示列放进 INCLUDE；部分索引的谓词与 q2 写的谓词一样宽；GIN 索引建在 "
          "q3 逐字重复的那个 to_tsvector 表达式上；q1 的覆盖索引在事实表超出缓存之后才被规划"
          "器接受。两章设计换来三句运维建议，而这个比例本身就是结论：每个索引都由一条查询"
          "推出，每条查询都对着为它而写的 schema 测过。"),
    ("p", "以下局限是这些选择的代价，每一条都写明消除它需要付出什么："),
    ("num", [
        "索引的收益是计划的属性，不是索引的属性。在 1 万档，同一索引、同一批行，只因为估计值"
        "不同就给出 1.0x 或 3.3x，而估计值 autovacuum 几分钟内就能改动；只报一个数字而不报"
        "计划，等于邀请读者测出相反的结论。",
        "测量环境与工作集会相互作用。第一版协议被 104 MB 的表对 128 MB 的 shared_buffers 推翻；"
        "任何在配置之间切换的基准测试，都必须先确认两者能否在缓存中共存，或在一个两者都装不下"
        "的规模上证明切换无偏——本文在 20 万档做到了后者。",
        "规模档是合成的。固定种子的复制保留了每列的边缘分布与引用结构，却不保留配料与菜系之间"
        "的相关性，因此 20 万档的数字说明的是计划与成本如何随规模变化，而不是真实 20 万条目录"
        "的代价。",
        "延迟外键把错误从语句移到 COMMIT。这正是“先子后父”的单事务装载得以成立的原因，但也"
        "意味着增量插入的应用会把检查累积到提交时刻，无法把失败归因到某条语句。",
        "六处刻意冗余中有五处是 CHECK 无法表达的跨表不变式，因此它们由一道验证程序而不是由"
        "约束系统保证。跳过验证步骤的导入可以静默弄坏 ingredient_count，没有任何约束会反对。",
        "基准测试是单会话的：不测争用、不测锁等待，1 万档也没有一次真正冷缓存。并行查询保持"
        "默认值，在 20 万档表现为 Gather Merge 计划；换个设置会改变绝对值，但不改变三条查询"
        "的排序关系。",
        "is_halal 仍未验证。它以 halal_proxy 暴露，也不作为 q2 的筛选条件，因为一个静默返回"
        "错误菜谱的筛选项，比一个缺失的功能更糟。"]),
    ("p", "合起来看，两章回答了产品真正关心的问题：这样形状的一套 schema 能否服务三种访问"
          "模式，代价是什么。答案是能——q2 与 q3 便宜，是因为模型把筛选列与检索文本放在索引"
          "能够到的地方；q1 仍然昂贵，因为它的成本是数万个 posting 列表的聚合，任何 schema "
          "设计都去不掉。Part C 正好继承这个划分：q2 与 q3 放在请求路径上，q1 放在缓存或"
          "预计算的排行表之后，预算就取表 6.2 的中位数。"),
]


def main():
    root = pathlib.Path(__file__).resolve().parent.parent
    outputs = [
        (EN_BLOCKS, root / "report" / "PartB-chapter-en.docx"),
        (ZH_BLOCKS, root / "report" / "PartB-chapter-zh.docx"),
    ]
    for blocks, path in outputs:
        build(blocks, path)
        print("wrote %s (%d blocks)" % (path.relative_to(root), len(blocks)))


if __name__ == "__main__":
    main()

