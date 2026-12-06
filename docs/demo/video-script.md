# Part B demo — shooting script (natural delivery, 2:45)

Hard cap **2:59**, timed to **2:45**. Six shots, one DBeaver window, one file.
Narration is ~300 Chinese characters plus a dozen English terms over the 165 s of
shots — about 1.8 characters per second, i.e. an unhurried, conversational pace.
The first sentence is the self-introduction (what this segment covers); Shot 1
carries it, so it costs no extra time.

**No line numbers.** A line number goes stale the moment a comment is edited, so
every instruction points at a *place in a file*:

| Shorthand             | What it means in `demo/gui_demo.sql`                                                                                                 |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| “§1”, “§5”, “§6”      | the banner comment `-- >>> 1` … `-- >>> 6`                                                                                           |
| “q3”                  | the `WITH input AS ( …` statement under `-- q3, copied verbatim from sql/queries.sql` (it sits inside §6)                            |
| “the three SETs”      | the three `SET enable_indexscan / enable_indexonlyscan / enable_bitmapscan = off` lines in §6, just below the banner's comment block |
| “RESET”               | the very last line of the file, `RESET ALL;`                                                                                         |
| “the two bad updates” | the two `UPDATE recipes SET …` statements in §5, and the `SELECT recipe_id, …` right under them                                      |
| “the counts”          | the three `SELECT count(*) AS …` statements at the end of §1                                                                         |

Keys: **⌘↩** run the statement under the caret · **⌥↓** next statement ·
**⌃⇧E** 解释执行计划 (Explain Execution Plan) · **⌃⇧↩** 查看图 (View Diagram).

Click-by-click companion（中文操作单）— what each screen must look like and
which number to check before moving on: **`docs/demo/video-steps.md`**.

## Before you record (3 minutes)

1. **Build the ER tab once, leave it open.** Navigator → schema **`public`** →
   right-click → **查看图** → **自动排列** → **查看样式** (untick 数据类型 /
   可空性 / 图标) → **显示属性** → **选中的实体** → **保持布局**.
2. **Warm the cache.** Run the three count queries in §1 and q3 once each, then
   the file's last `RESET ALL`. Nothing changes on screen; the recorded numbers
   just stop being cold.
3. **Font 14–16 pt.** Refusals print as red text in the results pane's
   **执行日志** tab; if a modal also appears, **Esc** closes it and the text stays.

## Timing gates (four clocks while recording)

| Clock | You must already be        | If you are behind               |
| ----- | -------------------------- | ------------------------------- |
| 0:36  | last count on screen       | drop shot 2's third number      |
| 1:20  | quoting the warm plan time | skip ticking `BUFFERS`          |
| 1:54  | running `RESET ALL`        | drop shot 5's second bad update |
| 2:24  | starting the closing line  | close in one sentence           |

## How it should sound

- First person, and **point before you speak**: “这张…”, “这儿…”, “这一行…”.
  口播是带着鼠标走的，不是念稿。
- One number per sentence at most, and only at the conclusion. No decimals.
- Leave 0.3–0.5 s of silence after each click; if a click and a word compete,
  the click wins.
- 方位词（左 / 中 / 右）按你屏幕上的实际排布改：脚本写的“左边是所有主数据、
  中间是 recipes、右边四张一对一表”是自动排列之后的常见布局。

## 0:00–0:18 · Shot 1 — opening + the ER diagram

**Screen** the pre-built **图** tab is already up when you start. Say the opening
line with it on screen, then click the `recipes` box once; its seven connectors
light up; one wheel-notch of zoom on that cluster.

**中文**

> 接下来由我介绍 Part B：数据库设计、索引，和三个核心查询。
> 这是我画的 ER 图：左边主数据，中间 recipes，右边四张一对一表。

**English**

> Next up is Part B — the database: the schema, the indexes, and the three core
> queries. This is my ER diagram: This ER diagram models a recipe database centered on Recipe. Cuisines contain multiple recipes and categories; recipes link to canonical ingredients and quantities through Ingredients, with retrieval statistics attached to each ingredient. Recipes also have ordered steps and one-to-one search, dietary-audit, allergen, and nutrition records, supporting search, filtering, ingredient matching, and nutritional analysis.

11 boxes, 10 lines. The line ends are the argument: two bars = 1:1,
bar-and-crow's-foot = 1:N. The four right-hand boxes are labelled 营养 / 过敏原 /
审核 / 搜索文档 — don't read them out; point at the cluster, the picture says the rest.
If you are running late, the opening sentence is the one to keep: it is the only
place the viewer learns which part of the project this segment covers.

## 0:18–0:36 · Shot 2 — how much data

**Screen** the three `count(*)` queries at the end of §1: ⌘↩, ⌥↓, ⌘↩, ⌥↓, ⌘↩.
Three one-column grids stack up in the results pane.

**中文**

> 这是现在库里的数据：九千九百九十七个配方，九万五千九百一十二行配料，还有
> 九千九百九十七份搜索文档，跟配方一对一。

**English**

> This is what is in the database: 9,997 recipes, 95,912 ingredient rows, and
> 9,997 search documents — one per recipe.

DBeaver prints raw integers; the separators are yours to say.

## 0:36–1:20 · Shot 3 — q3 and its plan

**Screen** caret inside q3 (§6, under the “copied verbatim” comment) → **⌃⇧E** →
in the config dialog tick **`ANALYSE`** → OK. The tree opens on `Nested Loop`;
expand down to **`Bitmap Index Scan on idx_search_document_fts`, rows=415**.
Then **重新评估** (**Reevaluate** — the ↻ icon, rightmost in the little group on the
plan tab’s bottom status strip; the config dialog pops again with `ANALYSE` already
ticked, so just hit OK) and let the root 时间 drop. Optional: **查看来源** for the raw
text.

**中文**

> 核心是这个全文检索：搜 chicken curry，返回二十行。执行计划用的是我自建的
> 表达式索引，位图扫出四百一十五行，暖机以后十几到二十毫秒。

**English**

> The core query is the full-text search for “chicken curry”; it returns twenty
> rows. The plan goes through the expression index I built — a bitmap scan of 415
> rows — and once the cache is warm it lands in the teens to low twenties of
> milliseconds.

Cold root ≈ 30 ms, warm 12–20 ms. Quote the root row only, never a child node.

## 1:20–1:54 · Shot 4 — the same query with no index paths

**Screen** same tab, same connection — a `SET` dies with its session, and a new
tab means starting over. Run the three `SET`s just under the §6 banner. **No grid
appears; that is the correct result.** Then q3 again: ⌃⇧E — `ANALYSE` is still ticked
from Shot 3, so just OK. Tree:
`Sort` over `Nested Loop`, two `Hash Join`s, three `Seq Scan`s, rows=9997 each.
Finish with the file's last line, `RESET ALL`.

**中文**

> 现在把索引路径全关掉，同一条查询变成全表扫描，九千九百九十七行，两百八到
> 三百毫秒。同一台机器、同一份数据，差了十几到二十倍。

**English**

> With every index path switched off, the same query becomes a sequential scan
> over 9,997 rows — 280 to 300 milliseconds. Same machine, same data: fifteen to
> twenty times slower.

## 1:54–2:24 · Shot 5 — the constraints refuse bad data

**Screen** the two bad `UPDATE`s in §5 — red text in 执行日志, no grid — then the
`SELECT` under them.

**中文**

> 最后是约束。我故意把总时间多加七分钟、辣度写成 Extreme，两次都被数据库当场
> 拒绝。这一行还是原样：一百七十二分钟，四十三加一百二十九，辣度 Mild。

**English**

> Last, the constraints. I add seven minutes to the total time, and set the spice
> level to Extreme — the database rejects both, on the spot. The row is still
> unchanged: 172 minutes, 43 plus 129, spice level Mild.

`177` and `Extreme` show up only inside the `DETAIL` line — that is the proof the
server received the bad values and refused them. 172 = 43 + 129 is the proof
nothing was written.

## 2:24–2:45 · Shot 6 — close

**Screen** hold on the untouched row, or click back once to the 执行计划 tab so
the `Seq Scan` tree is the last frame.

**中文**

> 报告里三档数据量各跑十二次，中位数都在二十二毫秒左右，索引让这个查询基本不
> 随数据量变慢。谢谢。

**English**

> In the report, twelve runs at each of three data volumes all land around 22
> milliseconds — with the index, this query barely moves as the data grows. Thank
> you.

## Numbers crib (one card, next to the keyboard)

| Say                                          | Value                            |
| -------------------------------------------- | -------------------------------- |
| tables in `public`                           | 11                               |
| recipes / ingredient rows / search documents | 9,997 / 95,912 / 9,997           |
| bitmap rows                                  | 415                              |
| plan, warm                                   | 12–20 ms                         |
| plan, no index paths                         | 280–300 ms                       |
| that ratio                                   | 15–20×                           |
| report medians                               | 22.0 / 22.1 / 22.7 ms            |
| the row                                      | RCP00001 · 172 = 43 + 129 · Mild |

Ratios only ever go root-time ÷ root-time on a warm run (20/282 ≈ 14×,
12.8/282 ≈ 22×). Never divide by the cold 30 ms.

## If you run long — cut in this order

1. Shot 5's second bad update (−9 s): one refusal already makes the point.
2. Shot 1's ER sentence “右边四张一对一表” (−9 s): the boxes are labelled and the
   connectors are already highlighted; the opening sentence is **not** cuttable,
   it is the only statement of what this segment covers.
3. Shot 2's third count (−5 s): saying 九千九百九十七 twice is enough.

## Do not say

- “the API / the ORM did it” — there is no application layer in this demo.
- Any report number as if it were this run's number: the report is 12-run
  medians, the screen is one run. Two sentences, kept apart.
- “it is faster because of the index” *before* 重新评估 — show the drop first,
  then say why.

## Rehearsal — read this end to end, then improvise

> 接下来由我介绍 Part B：数据库设计、索引，和三个核心查询。
> 这是我画的 ER 图：左边主数据，中间 recipes，右边四张一对一表。
>
> 这是现在库里的数据：九千九百九十七个配方，九万五千九百一十二行配料，还有
> 九千九百九十七份搜索文档，跟配方一对一。
>
> 核心是这个全文检索：搜 chicken curry，返回二十行。执行计划用的是我自建的
> 表达式索引，位图扫出四百一十五行，暖机以后十几到二十毫秒。
>
> 现在把索引路径全关掉，同一条查询变成全表扫描，九千九百九十七行，两百八到
> 三百毫秒。同一台机器、同一份数据，差了十几到二十倍。
>
> 最后是约束。我故意把总时间多加七分钟、辣度写成 Extreme，两次都被数据库当场
> 拒绝。这一行还是原样：一百七十二分钟，四十三加一百二十九，辣度 Mild。
>
> 报告里三档数据量各跑十二次，中位数都在二十二毫秒左右，索引让这个查询基本不
> 随数据量变慢。谢谢。

Six paragraphs, about 300 characters — roughly a minute of speech at a calm
4–5 characters per second, spread over 165 s of screen time. Read the six
paragraphs with a stopwatch once: 60–70 s is right, and if it comes out under
45 s you are rushing and the clicks will land after the words.

## What stays in the written submission, not the demo

The `conname` listing under §5's refusals, the 103,908 → 95,912 detour and the
two zero-row integrity checks in §4, and q1 / q2 — all of that lives in
`docs/demo/runbook.md`, `docs/schema-design.md` and `docs/evidence/`.
