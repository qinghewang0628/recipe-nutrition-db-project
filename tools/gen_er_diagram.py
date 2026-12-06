#!/usr/bin/env python3
"""Render docs/figures/er-diagram.{png,svg} from the Mermaid block in
docs/schema-design.md.

The Mermaid block stays the single description of the model: it is parsed here,
so no table, attribute, key marker or cardinality is retyped. The Mermaid
renderer is not used for the committed figure because it draws 16 px text on a
2800 px-wide canvas, which works out to about 2.4 pt once the picture is scaled
to the 14.66 cm text block of the report - unreadable on paper. This script
lays the same eleven entities out at a fixed physical size instead: 7 pt
attributes on a 14.6 cm canvas, printed at 100 %, so the figure is legible at
exactly the width the report gives it.

    python3 tools/gen_er_diagram.py

Requires matplotlib (dev-time only: the committed PNG/SVG is what the report
uses). docs/evidence/er_attribute_check.txt is what proves that every attribute
drawn here exists in the built database.
"""

import math
import pathlib
import re
import sys
import textwrap

try:
    import matplotlib
except ImportError:  # pragma: no cover
    sys.exit("matplotlib is required: python3 -m pip install matplotlib")

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE = ROOT / "docs/schema-design.md"
TARGETS = [ROOT / "docs/figures/er-diagram.png", ROOT / "docs/figures/er-diagram.svg"]

WIDTH = 14.6                          # cm: the size the report prints
ATTR_PT, HEAD_PT, GLYPH_PT, NOTE_PT = 7.0, 8.5, 6.5, 6.5
LINE, HEAD, PAD, GAP = 0.30, 0.62, 0.24, 0.55
MARGIN, TOP, BOTTOM = 0.2, 0.65, 0.55
LEFT_W, RIGHT_X, RIGHT_W = 5.4, 6.6, 7.8
INK, MUTED, KEY = "#1a1a1a", "#606060", "#1f6f78"

# Layout: the hub and its two dimensions down the left, the eight remaining
# relations down the right, ordered so that every foreign key joins two
# neighbours (ingredients above ingredient_master above ingredient_stats).
# Then each edge is one straight segment: either a horizontal stub off the
# hub's trunk, or a vertical segment in the gap between two neighbours. The
# script exits rather than draw any edge this does not cover.
LEFT = [("recipes", 1), ("cuisines", 2), ("cuisine_category", 2)]
RIGHT = [("ingredients", 2), ("ingredient_master", 2), ("ingredient_stats", 2),
         ("steps", 2), ("nutrition", 2), ("recipe_allergens", 2),
         ("recipe_dietary_audit", 2), ("recipe_search_document", 2)]
HUB = "recipes"
# crow's-foot ends, as mermaid writes them: "o{" or "|{" opens, "}o"/"}|" closes
MANY = ("o{", "|{", "}o", "}|")
KEY_ROWS = [("PK", "primary key"),
            ("FK", "foreign key, deferred"),
            ("UK", "unique constraint"),
            ("1:N", "one row above, many below"),
            ("N:1", "many rows above, one below"),
            ("1:1", "one row above, one below")]
NOTE_TEXT = (
    "Attributes are the ones a reader needs to follow a join or a filter; the "
    "full 125 are in docs/data_dictionary.md section 2, and Table 5.4 of the "
    "report reproduces the 35 columns of recipes. Parsed from the Mermaid block "
    "in docs/schema-design.md, so nothing here is retyped; "
    "docs/evidence/er_attribute_check.txt checks every attribute and marker "
    "against the built database.")
NOTE_WRAP, NOTE_LINE = 50, 0.25


def parse():
    """Attribute (name, key) lists and relationships from the Mermaid block."""
    text = SOURCE.read_text(encoding="utf-8")
    block = re.search(r"```mermaid\n(erDiagram.*?)```", text, re.S)
    if not block:
        sys.exit("no mermaid erDiagram block in %s" % SOURCE)
    entities, edges, current = {}, [], None
    for raw in block.group(1).splitlines()[1:]:
        line = raw.strip()
        if not line:
            continue
        if re.fullmatch(r"\w+\s*\{", line):
            current = line.rstrip("{").strip()
            entities[current] = []
        elif line == "}":
            current = None
        elif current is not None:
            parts = line.split()
            if len(parts) < 2:
                sys.exit("cannot parse attribute %r of %s" % (line, current))
            entities[current].append((parts[1], " ".join(parts[2:])))
        else:
            match = re.match(
                r"(\w+)\s+([|}{o]{2}--[|}{o]{2})\s+(\w+)\s*:\s*\"(.*)\"$", line)
            if not match:
                sys.exit("cannot parse relationship %r" % line)
            edges.append(match.groups())
    if not entities or not edges:
        sys.exit("mermaid block parsed to %d entities, %d relationships"
                 % (len(entities), len(edges)))
    return entities, edges


def box_height(count, columns):
    return HEAD + math.ceil(count / columns) * LINE + 2 * PAD


def key_height():
    return HEAD + len(KEY_ROWS) * LINE + 2 * PAD


def note_height():
    return len(textwrap.wrap(NOTE_TEXT, NOTE_WRAP)) * NOTE_LINE + 0.10


def place(entities):
    """Two top-aligned columns of equal envelope.

    The right column height is fixed by its boxes and GAP; the left column is
    then given the same total height by widening its gaps, so the figure is a
    rectangle of content rather than a tall column beside a short one. Returns
    the boxes, the free-text slots and the canvas height the two columns need.
    """
    height = TOP + BOTTOM + (len(RIGHT) - 1) * GAP + sum(
        box_height(len(entities[name]), columns) for name, columns in RIGHT)
    boxes, y = {}, height - TOP
    for name, columns in RIGHT:
        tall = box_height(len(entities[name]), columns)
        boxes[name] = {"x": RIGHT_X, "y": y - tall, "w": RIGHT_W, "h": tall,
                       "cols": columns}
        y -= tall + GAP
    items = [(name, box_height(len(entities[name]), columns), columns)
             for name, columns in LEFT]
    extras = [("key", key_height()), ("note", note_height())]
    span = height - TOP - BOTTOM
    free = span - sum(tall for _, tall, _ in items) - sum(t for _, t in extras)
    gap = free / (len(items) + len(extras) - 1)
    slots, y = {}, height - TOP
    for name, tall, columns in items:
        boxes[name] = {"x": MARGIN, "y": y - tall, "w": LEFT_W, "h": tall,
                       "cols": columns}
        y -= tall + gap
    for name, tall in extras:
        slots[name] = y
        y -= tall + gap
    return boxes, slots, height


def check_layout(boxes, slots, height):
    """Refuse a layout that overlaps or leaves the canvas."""
    heights = {"key": key_height(), "note": note_height()}
    rects = [(name, b["x"], b["y"], b["w"], b["h"]) for name, b in boxes.items()]
    for name, top in slots.items():
        rects.append((name, MARGIN, top - heights[name], LEFT_W, heights[name]))
    for name, x, y, width, tall in rects:
        if x < 0 or y < 0 or x + width > WIDTH or y + tall > height:
            sys.exit("%s leaves the %.1f x %.1f cm canvas" % (name, WIDTH, height))
    for index, (name, x, y, width, tall) in enumerate(rects):
        for other, x2, y2, w2, h2 in rects[index + 1:]:
            if x < x2 + w2 and x2 < x + width and y < y2 + h2 and y2 < y + tall:
                sys.exit("%s and %s overlap; fix the layout in LEFT/RIGHT"
                         % (name, other))


def line(ax, points):
    xs, ys = zip(*points)
    ax.plot(xs, ys, color=INK, linewidth=0.8, solid_capstyle="butt", zorder=2)


def glyph(ax, x, y, text, ha="left", va="center"):
    ax.text(x, y, text, fontsize=GLYPH_PT, ha=ha, va=va, color=KEY, zorder=6)


def draw_box(ax, name, attributes, box):
    """One entity box; the drawing is only ever as tall as its rows need."""
    x0, y0, width, height = box["x"], box["y"], box["w"], box["h"]
    ax.add_patch(Rectangle((x0, y0), width, height, facecolor="white",
                           edgecolor=INK, linewidth=0.9, zorder=3))
    ax.plot([x0, x0 + width], [y0 + height - HEAD, y0 + height - HEAD],
            color=INK, linewidth=0.7, zorder=4)
    ax.text(x0 + 0.16, y0 + height - HEAD / 2 - 0.02, name, fontsize=HEAD_PT,
            fontweight="bold", va="center", ha="left", color=INK, zorder=5)
    rows = math.ceil(len(attributes) / box["cols"])
    column_width = width / box["cols"]
    for index, (attribute, keys) in enumerate(attributes):
        column, row = divmod(index, rows)
        left = x0 + 0.16 + column * column_width
        middle = y0 + height - HEAD - PAD - (row + 0.5) * LINE
        ax.text(left, middle, attribute, fontsize=ATTR_PT, va="center",
                ha="left", color=INK, zorder=5)
        if keys:
            ax.text(x0 + (column + 1) * column_width - 0.24, middle, keys,
                    fontsize=ATTR_PT - 0.5, va="center", ha="right", color=KEY,
                    fontweight="bold", zorder=5)


def card(marker):
    """'N' for a crow's-foot end, '1' for a single row; see MANY."""
    return "N" if marker in MANY else "1"


def connect(ax, boxes, edges):
    """Draw the ten relationships; refuse any edge this layout cannot route."""
    hub = boxes[HUB]
    trunk = hub["x"] + hub["w"] + 0.30
    stubs = []
    for source, arrow, target, _ in edges:
        # mermaid writes the source's marker left of "--" and the target's right
        source_card, target_card = card(arrow[:2]), card(arrow[4:])
        s, t = boxes[source], boxes[target]
        if HUB in (source, target) and max(s["x"], t["x"]) > hub["x"]:
            child = t if source == HUB else s
            # the child end keeps its own marker, the hub end is a single row
            child_card = target_card if child is t else source_card
            hub_card = source_card if child is t else target_card
            y = child["y"] + child["h"] / 2
            line(ax, [(trunk, y), (child["x"], y)])
            glyph(ax, child["x"] - 0.10, y + 0.11, child_card, ha="right")
            stubs.append((y, hub_card))
        elif abs(s["x"] - t["x"]) < 0.01 and not any(
                b is not s and b is not t and abs(b["x"] - s["x"]) < 0.01
                and min(s["y"], t["y"]) < b["y"] + b["h"] / 2
                < max(s["y"] + s["h"], t["y"] + t["h"])
                for b in boxes.values()):
            upper, lower = (s, t) if s["y"] > t["y"] else (t, s)
            if upper is t:
                above, below = target_card, source_card
            else:
                above, below = source_card, target_card
            top, bottom = upper["y"], lower["y"] + lower["h"]
            x = upper["x"] + upper["w"] / 2
            line(ax, [(x, bottom), (x, top)])
            # one label for the two ends, read top to bottom: N:1 means many
            # rows above, a single row below
            glyph(ax, x + 0.08, (top + bottom) / 2, "%s:%s" % (above, below))
        else:
            sys.exit("%s -> %s is neither a hub stub nor a pair of neighbours;"
                     " fix the layout in LEFT/RIGHT" % (source, target))
    middle = hub["y"] + hub["h"] / 2
    ends = [y for y, _ in stubs] + [middle]
    line(ax, [(hub["x"] + hub["w"], middle), (trunk, middle),
              (trunk, min(ends)), (trunk, max(ends))])
    hubs = {hub_card for _, hub_card in stubs}
    if hubs != {"1"}:
        sys.exit("%s must be the single-row end of every stub: %s"
                 % (HUB, sorted(hubs)))
    glyph(ax, hub["x"] + hub["w"] + 0.06, middle + 0.11, "1")


def key(ax, top):
    """The legend: the three key markers and the three cardinality labels."""
    height = key_height()
    ax.add_patch(Rectangle((MARGIN, top - height), LEFT_W, height,
                           facecolor="white", edgecolor=INK, linewidth=0.7,
                           zorder=3))
    ax.plot([MARGIN, MARGIN + LEFT_W], [top - HEAD, top - HEAD], color=INK,
            linewidth=0.6, zorder=4)
    ax.text(MARGIN + 0.16, top - HEAD / 2 - 0.02, "Key", fontsize=HEAD_PT - 0.5,
            fontweight="bold", va="center", ha="left", color=INK, zorder=5)
    for index, (marker, meaning) in enumerate(KEY_ROWS):
        y = top - HEAD - PAD - (index + 0.5) * LINE
        ax.text(MARGIN + 0.18, y, marker, fontsize=GLYPH_PT, va="center",
                ha="left", color=KEY, fontweight="bold", zorder=5)
        ax.text(MARGIN + 0.95, y, meaning, fontsize=NOTE_PT, va="center",
                ha="left", color=INK, zorder=5)


def note(ax, top):
    """What the diagram does and does not show, under the key."""
    for index, wrapped in enumerate(textwrap.wrap(NOTE_TEXT, NOTE_WRAP)):
        ax.text(MARGIN + 0.16, top - 0.16 - index * NOTE_LINE, wrapped,
                fontsize=NOTE_PT, va="center", ha="left", color=MUTED)


def main():
    entities, edges = parse()
    if {name for name, _ in LEFT + RIGHT} != set(entities):
        sys.exit("the layout covers %s but the diagram has %s"
                 % (sorted(name for name, _ in LEFT + RIGHT), sorted(entities)))
    plt.rcParams["font.family"] = "serif"
    plt.rcParams["font.serif"] = ["Times New Roman", "DejaVu Serif"]
    boxes, slots, height = place(entities)
    check_layout(boxes, slots, height)
    fig = plt.figure(figsize=(WIDTH / 2.54, height / 2.54))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, WIDTH)
    ax.set_ylim(0, height)
    ax.set_aspect("equal")
    ax.axis("off")
    for name, _ in LEFT + RIGHT:
        draw_box(ax, name, entities[name], boxes[name])
    connect(ax, boxes, edges)
    key(ax, slots["key"])
    note(ax, slots["note"])
    for target in TARGETS:
        fig.savefig(target, dpi=300 if target.suffix == ".png" else None,
                    facecolor="white")
    print("wrote %s: %d entities, %d relationships, %.1f x %.1f cm"
          % (", ".join(str(t.relative_to(ROOT)) for t in TARGETS),
             len(entities), len(edges), WIDTH, height))


if __name__ == "__main__":
    main()
