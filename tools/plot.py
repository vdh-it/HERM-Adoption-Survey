#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Charts from aggregate tables (DraftToolBox.md section 9). Run with .venv/bin/python (vl-convert).

  tools/tab.py q3 by q13 --format json | tools/plot.py strip -o data/derived/latest/fig/q13_by_q3.svg
  tools/plot.py strip TABLE.json -o OUT.svg|.pdf|.png [--title TEXT] [--note TEXT ...]

Chart types:
  strip   One dot per response: rows of a two-way table (tab.py ROW by COL --format json) on the x axis,
          the categories of COL on the y axis (ordinal codebook rank, bottom = lowest). Options without an
          ordinal rank (e.g. "Don't know") form a separate band below a dashed line. The dots are laid out
          from the cell counts, so the specification holds aggregates only (no record, no rid).

The Vega-Lite specification is always written next to the chart (OUT.vl.json). A chart that shows cells
below --min-cell (default 5, D10) may only be written under data/derived/ (exit 3 otherwise).
A table JSON may carry "groups" (label per row value), "notes" and "pooled" (written by tools/dotplot.py).
"""

import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import paths  # noqa: E402
from lib.stream import EXIT_DATA, EXIT_PRIVACY, EXIT_USAGE, die, load_codebook, usage_errors  # noqa: E402

DOT_PX = 11          # centre distance of neighbouring dots (r = 4 px marker + 1.5 px surface ring)
DOT_AREA = 56        # Vega-Lite size is the area in px^2: r ~ 4.2 px (marks-and-anatomy: markers >= 8 px)
COLOUR = "#257de0"   # categorical slot 1 of the reference palette (single series)
SURFACE = "#ffffff"
TEXT, TEXT_2, GRID = "#191919", "#666666", "#e3e3e3"


def y_positions(cb, field, cols):
    """y coordinate per column value: ordinal rank 1..k; options without a rank at 0, -1, ... (own band)."""
    q = cb.field_question(field)
    opts = cb.choices(q["id"]) if q else []
    ranked = [(o["slug"], o["ordinal"]) for o in opts if o.get("ordinal") is not None]
    pos, labels = {}, {}
    if ranked:
        for slug, rank in ranked:
            pos[slug] = rank
        nxt = 0
        for c in [o["slug"] for o in opts if o.get("ordinal") is None] + [c for c in cols if c not in pos]:
            if c not in pos:
                pos[c] = nxt
                nxt -= 1
    else:  # nominal: codebook order from the top
        order = [o["slug"] for o in opts] + [c for c in cols if c not in {o["slug"] for o in opts}]
        pos = {c: len(order) - i for i, c in enumerate(order)}
    for c in pos:
        labels[c] = cb.label(q["id"], c) if q else str(c)
    return pos, labels, bool(ranked)


def layout(cells, n_groups, positions, min_group_px=0):
    """Dot coordinates: cell (group index, y) -> n dots in rows of k, centred on the cell."""
    biggest = max((c["n"] for c in cells), default=0)
    k = max(5, math.ceil(math.sqrt(2 * biggest)))
    rows = max(1, math.ceil(biggest / k))
    group_px = max((k + 1) * DOT_PX + 14, min_group_px)
    band_px = max(56, (rows + 1) * DOT_PX + 12)
    dx, dy = DOT_PX / group_px, DOT_PX / band_px
    dots = []
    for c in cells:
        gx, gy = c["gi"], positions[c["col"]]
        n = c["n"]
        nrows = math.ceil(n / k) if n else 0
        for i in range(n):
            r, j = divmod(i, k)
            in_row = k if r < nrows - 1 else n - r * k
            dots.append({"x": round(gx + (j - (in_row - 1) / 2) * dx, 4),
                         "y": round(gy + (r - (nrows - 1) / 2) * dy, 4),
                         "group": c["group"], "category": c["label"], "cell_n": n, "rank": c["rank"]})
    return dots, group_px, band_px


def strip_spec(table, cb, title=None, notes=(), min_cell=5):
    """Vega-Lite specification of a strip chart from a two-way table; returns (spec, summary)."""
    if "row_field" not in table or "col_field" not in table:
        die("strip needs a two-way table: tab.py ROW by COL --format json", EXIT_USAGE)
    groups = table["rows"]
    glabels = table.get("groups") or {}
    pos, ylabels, ordinal = y_positions(cb, table["col_field"], table["cols"])
    cells = []
    for c in table["cells"]:
        if c["row"] not in groups:
            continue
        q = cb.field_question(table["col_field"])
        rank = cb.ordinal(q["id"], c["col"]) if q else None
        cells.append({"gi": groups.index(c["row"]), "group": glabels.get(c["row"], str(c["row"])),
                      "col": c["col"], "label": ylabels.get(c["col"], str(c["col"])), "n": c["n"], "rank": rank})
    names = [str(glabels.get(g, g)) for g in groups]
    need = max((len(x) for x in names), default=0) * 6.5 + 12  # rough label width in px
    # few groups: widen them so the labels fit horizontally; many groups: rotate the labels
    dots, group_px, band_px = layout(cells, len(groups), pos, math.ceil(need) if len(groups) <= 6 else 0)
    totals = {g: sum(c["n"] for c in cells if c["gi"] == i) for i, g in enumerate(groups)}
    xlab = [[name, f"n = {totals[g]}"] for name, g in zip(names, groups)]  # two lines: group, n
    rotate = need > group_px
    yvals = sorted(set(pos.values()))
    ylab_list = {p: lab for c, p in pos.items() for lab in [ylabels[c]]}
    y_expr = json.dumps({str(p): ylab_list[p] for p in yvals}, ensure_ascii=False) + "[''+datum.value]"
    layers = [{
        "mark": {"type": "point", "filled": True, "size": DOT_AREA, "opacity": 1,
                 "stroke": SURFACE, "strokeWidth": 1.5},
        "encoding": {
            "x": {"field": "x", "type": "quantitative",
                  "scale": {"domain": [-0.5, len(groups) - 0.5], "nice": False, "zero": False},
                  "axis": {"values": list(range(len(groups))), "labelExpr": json.dumps(xlab, ensure_ascii=False)
                           + "[datum.value]", "title": None, "grid": False, "ticks": False, "domain": False,
                           "labelOverlap": False, "labelLimit": 180, "labelPadding": 6,
                           **({"labelAngle": -40, "labelAlign": "right", "labelBaseline": "middle"}
                              if rotate else {})}},
            "y": {"field": "y", "type": "quantitative",
                  "scale": {"domain": [min(yvals) - 0.5, max(yvals) + 0.5], "nice": False, "zero": False},
                  "axis": {"values": yvals, "labelExpr": y_expr, "title": None, "grid": True, "gridColor": GRID,
                           "ticks": False, "domain": False}},
            "color": {"value": COLOUR},
            "tooltip": [{"field": "group", "title": "group"}, {"field": "category", "title": "answer"},
                        {"field": "cell_n", "title": "responses in cell"}]}}]
    if ordinal and min(yvals) <= 0:
        layers.append({"mark": {"type": "rule", "strokeDash": [4, 4], "color": TEXT_2, "strokeWidth": 1},
                       "encoding": {"y": {"datum": 0.5, "type": "quantitative"}}})
    if len(groups) > 1:
        layers.append({"data": {"values": [{"b": i + 0.5} for i in range(len(groups) - 1)]},
                       "mark": {"type": "rule", "color": GRID, "strokeWidth": 1},
                       "encoding": {"x": {"field": "b", "type": "quantitative"}}})
    spec = {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "title": {"text": title or table["col_field"], "subtitle": list(notes), "anchor": "start",
                  "color": TEXT, "subtitleColor": TEXT_2, "fontSize": 15, "subtitleFontSize": 11},
        "width": group_px * len(groups), "height": band_px * len(yvals),
        "background": SURFACE,
        "config": {"view": {"stroke": None}, "axis": {"labelColor": TEXT_2, "labelFontSize": 11},
                   "font": "Helvetica, Arial, sans-serif"},
        "data": {"values": dots},
        "layer": layers,
    }
    small = sorted({c["n"] for c in cells if 0 < c["n"] < min_cell})
    summary = {"dots": len(dots), "groups": {glabels.get(g, g): totals[g] for g in groups},
               "small_cells": sum(1 for c in cells if 0 < c["n"] < min_cell), "small_values": small}
    return spec, summary


def render(spec, out):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    spec_path = out.with_suffix(".vl.json")
    spec_path.write_text(json.dumps(spec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    try:
        import vl_convert as vlc
    except ImportError:
        die(f"vl-convert is not available in {sys.executable}; wrote only {spec_path}. "
            "Run with .venv/bin/python (DraftToolBox.md D15).", EXIT_DATA)
    fmt = out.suffix.lower()
    if fmt == ".svg":
        out.write_text(vlc.vegalite_to_svg(spec), encoding="utf-8")
    elif fmt == ".pdf":
        out.write_bytes(vlc.vegalite_to_pdf(spec))
    elif fmt == ".png":
        out.write_bytes(vlc.vegalite_to_png(spec, scale=2))
    else:
        die(f"unknown chart format {fmt!r} (use .svg, .pdf or .png)", EXIT_USAGE)
    return spec_path


def check_privacy(out, summary, min_cell):
    if summary["small_cells"] and not paths.is_under(out, paths.DERIVED):
        die(f"the chart shows {summary['small_cells']} cells below {min_cell} (D10); it may only be written "
            f"under {paths.DERIVED} (got {out})", EXIT_PRIVACY)


@usage_errors
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("chart", choices=("strip",))
    ap.add_argument("input", nargs="?", default="-", help="table JSON (tab.py --format json) or - (stdin)")
    ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--title")
    ap.add_argument("--note", action="append", default=[])
    ap.add_argument("--min-cell", type=int, default=5)
    ap.add_argument("--codebook")
    args = ap.parse_args(argv)
    args.output = paths.resolve(args.output)  # 'latest' names the snapshot; never create a 'latest' directory
    raw = sys.stdin.read() if args.input == "-" else Path(paths.resolve(args.input)).read_text(encoding="utf-8")
    try:
        table = json.loads(raw)
    except json.JSONDecodeError as exc:
        die(f"input is not a table JSON (tab.py --format json): {exc}", EXIT_USAGE)
    header = table.get("header") or {}
    cb = load_codebook(args.codebook, header)
    notes = list(table.get("notes") or []) + args.note
    spec, summary = strip_spec(table, cb, args.title, notes, args.min_cell)
    check_privacy(args.output, summary, args.min_cell)
    spec_path = render(spec, args.output)
    print(f"{summary['dots']} dots in {len(summary['groups'])} groups -> {args.output} (+ {spec_path.name})",
          file=sys.stderr)


if __name__ == "__main__":
    main()
