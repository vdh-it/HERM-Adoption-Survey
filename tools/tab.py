#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Frequencies and cross-tabulations of canonical JSONL (DraftToolBox.md section 8).

  tools/tab.py INPUT FIELD [by FIELD2] [--format md|json|tsv] [--labels slug|full] [--min-cell 5]
  tools/filter.py $D --preset analysis --jsonl | tools/tab.py q21 by q11

- Categories follow the codebook order; missing values are counted by status.
- Multi selects: one row per item; the base is the respondents who saw the question
  (answered, no_response or empty; with a label export "saw" means "page submitted").
- List metadata (_meta.channels): a response counts for each element, so the column can add up to
  more than n (D13).
- Cells below --min-cell (default 5, D10) are shown as "<5" in md/tsv; json carries "suppressed".
- Free-text fields are refused (exit 3).
"""

import argparse
import json
import sys
from collections import Counter, OrderedDict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import paths  # noqa: E402
from lib.codebook import CodebookError  # noqa: E402
from lib.expr import get_path  # noqa: E402
from lib.stream import EXIT_PRIVACY, die, load_codebook, open_stream, usage_errors  # noqa: E402

SEEN = {"no_response", "empty"}
IDENTIFYING = {"rid", "_meta.start", "_meta.end", "_meta.date", "_meta.inst_key", "_meta.pages_s",
               "_meta.attributes_other"}
MAX_DISTINCT = 20  # a non-codebook field with more distinct values is refused (bin it with derive.py)
MISSING_ORDER = ("not_seen", "not_submitted", "no_response", "empty", "no_answer_option", "missing")


class Var:
    """One tabulation variable: yields the category list of a record."""

    def __init__(self, cb, name):
        self.cb = cb
        self.field = cb.resolve_field(name)
        if self.field.startswith("_meta.") is False and cb.is_free_text(self.field):
            die(f"{self.field} is free text; tab.py does not tabulate free text", EXIT_PRIVACY)
        if cb.is_pii(self.field):
            die(f"{self.field} is personal data", EXIT_PRIVACY)
        if self.field in IDENTIFYING:
            die(f"{self.field} identifies single responses; tab.py does not tabulate it", EXIT_PRIVACY)
        self.q = cb.field_question(self.field)
        self.sub = self.field.split(".", 1)[1] if self.q and "." in self.field else None
        self.multi = bool(self.q and self.q["type"] == "multi" and not self.sub)
        if self.q and self.q["type"] == "matrix" and not self.sub:
            raise CodebookError(f"{self.q['id']} is a matrix; tabulate a row, e.g. {self.q['id']}."
                                + next(c["slug"] for c in self.q["columns"] if c["role"] == "row"))
        self.listy = False

    def order(self, seen):
        if self.q is None:
            return [k for k, _ in sorted(seen.items(), key=lambda kv: (-kv[1], str(kv[0])))]
        if self.q["type"] == "multi" and self.sub:
            return [True, False]
        return [o["slug"] for o in self.cb.choices(self.q["id"])]

    def label(self, slug, style):
        if self.q is None or style != "full" or not isinstance(slug, str):
            return str(slug).lower() if isinstance(slug, bool) else str(slug)
        if self.multi:
            return next((c["label"] for c in self.q["columns"] if c.get("slug") == slug), slug)
        return self.cb.label(self.q["id"], slug)

    def status(self, rec):
        if self.q is None:
            return "missing"
        return rec.get("_status", {}).get(self.q["id"], "missing")

    def values(self, rec):
        """(categories, missing status or None)."""
        if self.q is not None and self.q["type"] == "multi" and self.sub:
            items = rec.get(self.q["id"])
            if items is None:
                st = self.status(rec)
                return ([False], None) if st in SEEN else ([], st)
            return [self.sub in items], None
        v = get_path(rec, self.field)
        if v is None:
            return [], self.status(rec)
        if isinstance(v, list):
            self.listy = True
            return (v, None) if v else ([], "empty list")
        return [v], None


def base_of(var, rec):
    """Multi selects: respondents who saw the question."""
    items = rec.get(var.q["id"])
    return items is not None or var.status(rec) in SEEN


def one_way(var, recs):
    counts, missing = Counter(), Counter()
    base = 0
    for r in recs:
        if var.multi:
            if base_of(var, r):
                base += 1
                counts.update(r.get(var.q["id"]) or [])
            else:
                missing[var.status(r)] += 1
            continue
        cats, st = var.values(r)
        if st:
            missing[st] += 1
        else:
            base += 1
            counts.update(cats)
    cats = var.order(counts)
    rows = [{"value": c, "n": counts.get(c, 0)} for c in cats]
    extra = [c for c in counts if c not in cats]
    rows += [{"value": c, "n": counts[c]} for c in extra]
    return {"base": base, "rows": rows, "missing": dict(missing)}


def two_way(rv, cv, recs):
    cells = Counter()
    rcount, ccount = Counter(), Counter()
    excluded = 0
    for r in recs:
        if rv.multi:
            rc = (r.get(rv.q["id"]) or []) if base_of(rv, r) else None
        else:
            rc, st = rv.values(r)
            rc = None if st else rc
        cc, st = cv.values(r)
        if cv.multi:
            cc = (r.get(cv.q["id"]) or []) if base_of(cv, r) else None
        elif st:
            cc = None
        if rc is None or cc is None:
            excluded += 1
            continue
        for a in rc:
            rcount[a] += 1
            for b in cc:
                cells[(a, b)] += 1
        for b in cc:
            ccount[b] += 1
    rows, cols = rv.order(rcount), cv.order(ccount)
    rows += [k for k in rcount if k not in rows]
    cols += [k for k in ccount if k not in cols]
    return {"rows": rows, "cols": cols, "cells": {f"{a}\t{b}": n for (a, b), n in cells.items()},
            "row_totals": dict(rcount), "col_totals": dict(ccount), "excluded_missing": excluded}


def fmt_n(n, min_cell):
    return f"<{min_cell}" if 0 < n < min_cell else str(n)


def pct(n, base):
    return f"{100 * n / base:.1f}" if base else "–"


def footnote(header, n, var_names, listy, min_cell):
    out = [f"n = {n} responses · snapshot {header.get('snapshot')} · codebook {header.get('codebook')}"]
    out.append("filters: " + (" | ".join(header.get("filters", [])) or "(none)"))
    if listy:
        out.append("A response counts for every value of a list field (e.g. several channels); "
                   "columns can add up to more than n (D13).")
    out.append(f"Cells below {min_cell} are shown as <{min_cell} (D10).")
    return out


@usage_errors
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("spec", nargs="+", help="[INPUT] FIELD [by FIELD2]")
    ap.add_argument("--format", choices=("md", "json", "tsv"), default="md")
    ap.add_argument("--labels", choices=("slug", "full"), default="slug")
    ap.add_argument("--min-cell", type=int, default=5)
    ap.add_argument("--codebook")
    args = ap.parse_args(argv)
    spec = list(args.spec)
    source = "-"
    if len(spec) in (2, 4) or (spec and (spec[0].endswith(".jsonl") or "/" in spec[0] or "\\" in spec[0]
                                         or spec[0] in ("-", paths.LATEST))):
        source = spec.pop(0)
    if len(spec) == 3 and spec[1] == "by":
        names = [spec[0], spec[2]]
    elif len(spec) == 1:
        names = [spec[0]]
    else:
        die("usage: tab.py [INPUT] FIELD [by FIELD2]", 2)
    stream = open_stream(source)
    cb = load_codebook(args.codebook, stream.header)
    header = {**stream.header, "codebook": stream.header.get("codebook") or cb.version.get("hash")}
    vars_ = [Var(cb, n) for n in names]
    have = stream.header.get("fields")
    for v in vars_:
        base = v.field.split(".", 1)[0]
        if have and v.q and base not in have:
            die(f"{base} is not in this stream (dropped by an earlier filter stage)", 2)
    recs = list(stream)
    n = len(recs)
    mc = args.min_cell
    for v in vars_:
        if v.q is None:  # metadata or derived variable: refuse near-unique values (would list responses)
            distinct = {json.dumps(x, sort_keys=True, default=str) for r in recs for x in (v.values(r)[0] or [])}
            if len(distinct) > max(MAX_DISTINCT, n // 2):
                die(f"{v.field} has {len(distinct)} distinct values; tabulating it would list single "
                    "responses. Bin it first (derive.py).", EXIT_PRIVACY)
    if len(vars_) == 1:
        res = one_way(vars_[0], recs)
        res.update({"field": vars_[0].field, "n": n, "min_cell": mc})
        if args.format == "json":
            for row in res["rows"]:
                row["suppressed"] = 0 < row["n"] < mc
                row["label"] = vars_[0].label(row["value"], "full")
            res["header"] = {k: header.get(k) for k in ("snapshot", "codebook", "filters")}
            res["several_per_response"] = vars_[0].listy or vars_[0].multi
            print(json.dumps(res, ensure_ascii=False, default=str))
            return
        title = vars_[0].field + (f" ({vars_[0].q['title']})" if vars_[0].q else "")
        sep = "\t" if args.format == "tsv" else " | "
        lines = [] if args.format == "tsv" else [f"### {title}", ""]
        head = ["value", "n", f"% of {res['base']}"]
        lines.append(("| " if args.format == "md" else "") + sep.join(head) + (" |" if args.format == "md" else ""))
        if args.format == "md":
            lines.append("| --- | ---: | ---: |")
        for row in res["rows"]:
            cells = [vars_[0].label(row["value"], args.labels), fmt_n(row["n"], mc),
                     pct(row["n"], res["base"]) if row["n"] >= mc or row["n"] == 0 else "–"]
            lines.append(("| " if args.format == "md" else "") + sep.join(cells) + (" |" if args.format == "md" else ""))
        for st in MISSING_ORDER + tuple(k for k in res["missing"] if k not in MISSING_ORDER):
            if st in res["missing"]:
                cells = [f"({st})", fmt_n(res["missing"][st], mc), ""]
                lines.append(("| " if args.format == "md" else "") + sep.join(cells) + (" |" if args.format == "md" else ""))
        print("\n".join(lines))
        if args.format == "md":
            note = footnote(header, n, names, vars_[0].listy, mc)
            if vars_[0].multi:
                note.insert(1, f"Multi select: base = {res['base']} respondents who saw the question; "
                               "items can add up to more than 100 %.")
            print("\n" + "\n".join(f"*{x}*" if i == 0 else f"{x}" for i, x in enumerate(note)))
        return
    rv, cv = vars_
    res = two_way(rv, cv, recs)
    if args.format == "json":
        res.update({"row_field": rv.field, "col_field": cv.field, "n": n, "min_cell": mc,
                    "header": {k: header.get(k) for k in ("snapshot", "codebook", "filters")}})
        res["cells"] = [{"row": a, "col": b, "n": res["cells"].get(f"{a}\t{b}", 0),
                         "suppressed": 0 < res["cells"].get(f"{a}\t{b}", 0) < mc}
                        for a in res["rows"] for b in res["cols"]]
        print(json.dumps(res, ensure_ascii=False, default=str))
        return
    sep = "\t" if args.format == "tsv" else " | "
    head = [f"{rv.field} \\ {cv.field}"] + [cv.label(c, args.labels) for c in res["cols"]] + ["total"]
    lines = [] if args.format == "tsv" else [f"### {rv.field} by {cv.field}", ""]
    wrap = (lambda cells: "| " + sep.join(cells) + " |") if args.format == "md" else (lambda cells: sep.join(cells))
    lines.append(wrap(head))
    if args.format == "md":
        lines.append("| --- |" + " ---: |" * (len(res["cols"]) + 1))
    for a in res["rows"]:
        cells = [rv.label(a, args.labels)] + [fmt_n(res["cells"].get(f"{a}\t{b}", 0), mc) for b in res["cols"]]
        lines.append(wrap(cells + [fmt_n(res["row_totals"].get(a, 0), mc)]))
    lines.append(wrap(["total"] + [fmt_n(res["col_totals"].get(b, 0), mc) for b in res["cols"]]
                      + [str(n - res["excluded_missing"])]))
    print("\n".join(lines))
    if args.format == "md":
        note = footnote(header, n, names, rv.listy or cv.listy or rv.multi or cv.multi, mc)
        note.insert(1, f"{res['excluded_missing']} responses with a missing value in either variable are excluded.")
        print("\n" + "\n".join(note))


if __name__ == "__main__":
    main()
