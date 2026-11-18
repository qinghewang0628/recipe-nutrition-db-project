#!/usr/bin/env python3
"""Index-on/index-off comparison for the live demo.

Runs each of the three core queries twice - once exactly as shipped, once with
every index access path disabled inside a transaction that is rolled back - and
prints the median execution time next to the plan node that was used.

    python3 demo/index_experiment.py                    # recipe_db on 127.0.0.1
    python3 demo/index_experiment.py recipe_db 127.0.0.1

Why planner switches instead of dropping the indexes: this script is safe to run
on the database whose numbers the report quotes, because nothing is modified -
`SET LOCAL` is scoped to the transaction and `ROLLBACK` ends it. What it shows is
"the plan the database would choose without index access paths", which is the
shape of the effect, not the controlled measurement. The controlled measurement
is x1/x5/x20 on real no-index schemas (`scale/run_experiment.py`, results in
`docs/evidence/scale_timings.csv` and `docs/scale_experiment.md`).

Standard library only, like the other tools in this repository.
"""

from __future__ import annotations

import re
import statistics
import subprocess
import sys

PSQL = "psql"
REPS = 5
WARMUP = 1

# Turning off the three index access methods is what makes the planner fall back
# to a sequential scan. enable_indexonlyscan matters on its own: q1's index is
# read as an index-only scan, which stays available if only indexscan is off.
NO_INDEX_SETUP = (
    "BEGIN;\n"
    "SET LOCAL enable_indexscan = off;\n"
    "SET LOCAL enable_indexonlyscan = off;\n"
    "SET LOCAL enable_bitmapscan = off;\n"
)

SCAN_NODE = re.compile(
    r"(Index Only Scan|Bitmap Index Scan|Index Scan|Seq Scan)[^\n]*"
)


def split_queries(path: str) -> dict[str, str]:
    """Split sql/queries.sql into {'q1': sql, 'q2': sql, 'q3': sql}."""
    text = open(path, encoding="utf-8").read()
    marks = [(m.start(), m.group(1)) for m in
             re.finditer(r"^-- q([123]) - ", text, re.M)]
    if len(marks) != 3:
        sys.exit(f"expected three '-- qN - ' markers in {path}, found {len(marks)}")
    out: dict[str, str] = {}
    for i, (pos, name) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        body = "\n".join(re.sub(r"--.*$", "", line)
                         for line in text[pos:end].splitlines()).strip()
        out[f"q{name}"] = body
    return out


def explain(host: str, db: str, stmt: str, with_indexes: bool) -> dict:
    """Median execution time and the scan nodes of `EXPLAIN (ANALYZE)`."""
    sql = "EXPLAIN (ANALYZE, COSTS OFF) " + stmt
    if not with_indexes:
        sql = NO_INDEX_SETUP + sql + ";\nROLLBACK;"
    times: list[float] = []
    plan = ""
    for i in range(REPS + WARMUP):
        proc = subprocess.run(
            [PSQL, "-X", "-At", "-q", "-h", host, "-d", db, "-c", sql],
            capture_output=True, text=True,
        )
        if proc.returncode != 0:
            sys.exit(f"psql failed:\n{proc.stderr}")
        plan = proc.stdout
        found = re.findall(r"Execution Time: ([0-9.]+) ms", plan)
        if not found:
            sys.exit(f"no execution time in output:\n{plan}")
        if i >= WARMUP:
            times.append(float(found[-1]))
    return {"median_ms": statistics.median(times),
            "scans": sorted(set(SCAN_NODE.findall(plan)))}


def main() -> None:
    db = sys.argv[1] if len(sys.argv) > 1 else "recipe_db"
    host = sys.argv[2] if len(sys.argv) > 2 else "127.0.0.1"
    queries = split_queries("sql/queries.sql")

    print(f"database {db} on {host}; {REPS} timed runs after {WARMUP} warm-up\n")
    print(f"{'':4} {'indexes':8} {'median':>10}  plan node")
    for name, stmt in queries.items():
        on = explain(host, db, stmt, with_indexes=True)
        off = explain(host, db, stmt, with_indexes=False)
        ratio = off["median_ms"] / on["median_ms"]
        for label, res in (("on", on), ("off", off)):
            scans = ", ".join(res["scans"]) or "(no scan node)"
            print(f"{name:4} {label:8} {res['median_ms']:8.2f} ms  {scans}")
        print(f"{'':4} -> {ratio:5.1f}x slower without index access paths\n")


if __name__ == "__main__":
    main()
