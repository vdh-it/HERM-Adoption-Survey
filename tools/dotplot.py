#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Meta-script: one dot per response, a categorical question on the y axis, grouped on the x axis.

  tools/dotplot.py q13 by COUNTRY_GROUP            # EA practice age by country group (consented responses)
  tools/dotplot.py q13 by COUNTRY_GROUP -o data/derived/latest/fig/ea_age_by_country.svg --open
  tools/dotplot.py q22 by q5 -w "q11 in established|early" --title "..."
  tools/dotplot.py q13 by q3 --group-min 6         # raw countries, pooled by plotted responses

Chain (each step is the command-line tool, so its checks and exit codes apply):

  derive.py INPUT --jsonl                   (COUNTRY, COUNTRY_GROUP, ...; groups from the whole snapshot)
    └─> filter.py --preset analysis [-w EXPR ...] --keep X,Y --jsonl
          ├─> tab.py Y --format json        (missing values by status, for the footnote)
          └─> tab.py X by Y --format json   (cell counts)
                └─> optional pooling (--group-min)
                      └─> plot.py strip     (Vega-Lite spec + SVG/PDF/PNG, run with .venv/bin/python)

- Only consented responses are used: the preset "analysis" (q1 = participate) is always applied.
- Country groups: use X = COUNTRY_GROUP (decided 2026-12-04): a country is its own group if the snapshot
  holds at least 5 consented responses of that country that submitted page 2 (from at least 5
  institutions), whether or not they answered Y; q3 is filled from the link country where q3 is unanswered and the link is unambiguous
  (tools/lib/derived.py). All other countries form "Other countries".
- --group-min N (default 0 = off) additionally pools groups with fewer than N *plotted* responses
  (answer to both X and Y, "Don't know" included) into --other-label.
- Dots are responses, not institutions (several respondents of one institution give several dots).
- The chart is written under data/derived/<snapshot>/fig/ by default together with OUT.vl.json and the
  pooled aggregate table OUT.table.json (input of `plot.py strip`). Cells below 5 make the chart internal
  (D10): plot.py then refuses any path outside data/derived/.
- The terminal shows aggregates only: n per shown group and the size of the pooled group.
"""

import argparse
import json
import os
import re
import subprocess
from collections import Counter
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
from lib import derived, paths  # noqa: E402
from lib.codebook import Codebook, CodebookError  # noqa: E402
from lib.stream import EXIT_USAGE, die  # noqa: E402

OTHER = "__other__"
VENV_PY = paths.ROOT / ".venv" / "bin" / "python"


def open_viewer(path):
    """Open PATH in the default viewer on Linux, macOS and Windows; False if no viewer could be started."""
    try:
        if sys.platform.startswith("win"):
            os.startfile(path)  # noqa: S606 (Windows only)
        else:
            cmd = "open" if sys.platform == "darwin" else "xdg-open"
            subprocess.Popen([cmd, path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except (OSError, AttributeError):
        return False


def run(tool, args, stdin=None, python=None):
    """Run a toolbox tool; on failure pass its message and exit code through."""
    p = subprocess.run([str(python or sys.executable), str(TOOLS / tool), *args], input=stdin,
                       capture_output=True)
    if p.returncode:
        sys.stderr.write(p.stderr.decode("utf-8", "replace"))
        sys.exit(p.returncode)
    if p.stderr:
        sys.stderr.write(p.stderr.decode("utf-8", "replace"))
    return p.stdout


def group_label(cb, field, value):
    """Label of an x value; multilingual option labels ("CH - Schweiz / Suisse / ...") give the first variant."""
    q = cb.field_question(field)
    text = cb.label(q["id"], value) if q else derived.label(cb, field, value)
    return text.split(" / ")[0]


def pool(table, group_min, other_label, cb):
    """Keep rows (groups) with >= group_min plotted responses, pool the rest; returns the new table.
    group_min 0: no pooling. Rows are ordered by size; a pooled group (Other) comes last."""
    totals = {r: sum(c["n"] for c in table["cells"] if c["row"] == r) for r in table["rows"]}
    keep = [r for r in table["rows"] if totals[r] >= max(group_min, 1)]
    keep.sort(key=lambda r: (r == derived.OTHER_GROUP, -totals[r], str(r)))
    small = [r for r in table["rows"] if totals[r] < group_min and totals[r] > 0]
    cells = {}
    for c in table["cells"]:
        row = c["row"] if c["row"] in keep else OTHER
        if row == OTHER and totals[c["row"]] == 0:
            continue
        cells[(row, c["col"])] = cells.get((row, c["col"]), 0) + c["n"]
    rows = keep + ([OTHER] if small else [])
    labels = {r: group_label(cb, table["row_field"], r) for r in keep}
    labels[OTHER] = other_label
    out = dict(table)
    out.update({
        "rows": rows,
        "cells": [{"row": r, "col": c, "n": cells.get((r, c), 0)} for r in rows for c in table["cols"]],
        "row_totals": {r: sum(cells.get((r, c), 0) for c in table["cols"]) for r in rows},
        "groups": labels,
        "pooled": {"group_min": group_min, "groups": len(small), "n": sum(totals[r] for r in small)},
    })
    return out


def readable(cb, text):
    """'q1=#3' -> 'q1 = participate' for the footnote; other expressions unchanged."""
    m = re.fullmatch(r"\s*(q\d+)\s*=\s*(#\d+)\s*", text)
    if not m:
        return text.strip()
    try:
        return f"{m.group(1)} = {cb.resolve_value(m.group(1), m.group(2))}"
    except CodebookError:
        return text.strip()


def shared_institutions(stream, xf, yid):
    """Number of plotted responses whose institution (inst_key) has more than one plotted response."""
    keys = Counter()
    for line in stream.decode("utf-8").splitlines():
        rec = json.loads(line) if line.strip() else {}
        if "_stream" in rec or not rec:
            continue
        x = rec.get(xf.split(".", 1)[0])
        if x is None or rec.get(yid) is None:
            continue
        key = (rec.get("_meta") or {}).get("inst_key")
        if key:
            keys[key] += 1
    return sum(n for n in keys.values() if n > 1)


def group_note(cb, xf, info, shown_rows=()):
    """Footnote line on the country groups (definition from the derive.py stream header)."""
    if not info:
        return []
    filled = sum(info["filled_from_link"].values())
    counted = sum(info["records"].values())
    pooled = {c: n for c, n in info["records"].items() if c not in info["groups"]}
    few = info.get("pooled_by_institutions") or []
    line = (f"country groups: at least {info['min_records']} responses ({info['base']}) from at least "
            f"{info['min_institutions']} institutions in the snapshot; "
            f"\"{derived.OTHER_LABEL}\": {len(pooled)} countries, {sum(pooled.values())} such responses")
    if few:
        line += (f"; pooled for fewer than {info['min_institutions']} institutions: "
                 f"{', '.join(group_label(cb, 'COUNTRY', c) for c in few)}")
    lines = [line, f"country taken from the link (q3 unanswered) for {filled} of all {counted} counted responses"]
    empty = [c for c in info["groups"] if c not in shown_rows]
    if empty:
        lines.append(f"country groups without a plotted response: {', '.join(group_label(cb, xf, c) for c in empty)}")
    return lines


def notes_for(table, one_way, cb, args, yq, xq, shared=0, groups=None):
    shown = sum(table["row_totals"].values())
    h = table["header"]
    consent = "; ".join(readable(cb, f) for f in cb.presets["analysis"]["filters"])
    extra = [readable(cb, f) for p in args.preset for f in cb.presets[p]["filters"]] + args.where
    lines = [f"n = {shown} responses with an answer to {yq['id']} and {xq['id'] if xq else table['row_field']}"
             f" · one dot per response · consent: {consent}"
             + (" · filters: " + "; ".join(extra) if extra else ""),
             f"snapshot {h.get('snapshot')} · codebook {h.get('codebook')}"]
    lines += group_note(cb, table["row_field"], groups, table["rows"])
    if shared:
        lines.append(f"{shared} of the {shown} responses come from institutions with more than one plotted "
                     "response (dots are responses, not institutions)")
    p = table["pooled"]
    if p["groups"]:
        lines.append(f"\"{args.other_label}\": {p['groups']} groups with fewer than {p['group_min']} "
                     f"responses each, n = {p['n']}")
    missing = dict(one_way.get("missing") or {})
    x_missing = table["excluded_missing"] - sum(missing.values())
    if x_missing > 0:
        missing[f"{table['row_field']} missing"] = x_missing
    if missing:
        lines.append("not shown: " + ", ".join(f"{k} {v}" for k, v in missing.items()))
    unranked = [o["label"] for o in cb.choices(yq["id"]) if o.get("ordinal") is None]
    if yq.get("ordinal") and unranked:
        lines.append(f"below the dashed line: {', '.join(unranked)} (no rank on the ordinal scale)")
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    # three positionals instead of nargs=3 with a tuple metavar, which breaks --help (argparse)
    ap.add_argument("y", metavar="Y", help="question on the y axis, e.g. q13")
    ap.add_argument("by", metavar="by", help="the literal word 'by'")
    ap.add_argument("x", metavar="X", help="grouping field on the x axis, e.g. COUNTRY_GROUP or q3")
    ap.add_argument("--input", default=str(paths.DERIVED / paths.LATEST / paths.DEFAULT_RECORDS),
                    help="JSONL file or snapshot directory ('latest' resolves)")
    ap.add_argument("-w", "--where", action="append", default=[], metavar="EXPR")
    ap.add_argument("--preset", action="append", default=[], help="further presets (analysis is always on)")
    ap.add_argument("--group-min", type=int, default=0,
                    help="pool groups with fewer plotted responses (default 0: off)")
    ap.add_argument("--other-label", default="Other")
    ap.add_argument("-o", "--output", help="chart file (.svg/.pdf/.png); default data/derived/<snapshot>/fig/")
    ap.add_argument("--title")
    ap.add_argument("--open", action="store_true", help="open the chart in the default viewer")
    ap.add_argument("--codebook")
    args = ap.parse_args(argv)
    y, by, x = args.y, args.by, args.x
    if by != "by":
        die("usage: dotplot.py Y by X", EXIT_USAGE)
    cb = Codebook.load(args.codebook)
    try:
        yq = cb.question(y)
        xf = cb.resolve_field(x)
    except CodebookError as exc:
        die(str(exc), EXIT_USAGE)
    if yq["type"] != "single":
        die(f"{yq['id']} is a {yq['type']} question; dotplot.py needs a single-select question on the y axis",
            EXIT_USAGE)
    xq = cb.field_question(xf)
    if args.group_min < 0:
        die("--group-min must not be negative", EXIT_USAGE)
    if xf in ("q3", "COUNTRY") and not args.group_min:
        print("hint: countries are not pooled; use COUNTRY_GROUP (or --group-min)", file=sys.stderr)

    cbargs = ["--codebook", args.codebook] if args.codebook else []
    rich = run("derive.py", [args.input, "--jsonl"] + cbargs)
    first = rich.split(b"\n", 1)[0]
    info = (json.loads(first).get("_stream") or {}).get("derived", {}).get("COUNTRY_GROUP") if first else None
    fargs = ["-", "--preset", "analysis"]
    for p in args.preset:
        fargs += ["--preset", p]
    for w in args.where:
        fargs += ["-w", w]
    stream = run("filter.py", fargs + ["--keep", f"{yq['id']},{xf}", "--jsonl"] + cbargs, stdin=rich)
    one_way = json.loads(run("tab.py", [yq["id"], "--format", "json"] + cbargs, stdin=stream))
    table = json.loads(run("tab.py", [xf, "by", yq["id"], "--format", "json"] + cbargs, stdin=stream))
    table = pool(table, args.group_min, args.other_label, cb)
    table["notes"] = notes_for(table, one_way, cb, args, yq, xq, shared_institutions(stream, xf, yq["id"]),
                               info if xf == "COUNTRY_GROUP" else None)

    snapshot = table["header"].get("snapshot") or "unknown"
    out = Path(paths.resolve(args.output)) if args.output else (  # 'latest' resolves to the snapshot
        paths.DERIVED / snapshot / "fig" / f"{yq['id']}_by_{xf.replace('.', '_')}.svg")
    table_path = out.with_suffix(".table.json")
    title = args.title or f"{yq['title']} by {xq['title'].lower() if xq else derived.TITLES.get(xf, xf)}"
    py = VENV_PY if VENV_PY.exists() else None
    payload = json.dumps(table, ensure_ascii=False).encode("utf-8")
    run("plot.py", ["strip", "-", "-o", str(out), "--title", title] + cbargs, stdin=payload, python=py)
    table_path.write_text(json.dumps(table, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    print(f"{title}")
    for r in table["rows"]:
        print(f"  {table['groups'][r]}: n = {table['row_totals'][r]}")
    print("\n".join(table["notes"]))
    print(f"-> {out.resolve()}")
    if out.parts and "latest" in Path(args.output or "").parts:
        print("   ('latest' is resolved by the tools from data/derived/latest.txt; it is not a directory)")
    if args.open:
        if not open_viewer(str(out.resolve())):
            print("   (no viewer could be started; open the file above by hand)")


if __name__ == "__main__":
    main()
