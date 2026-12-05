#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Completion time by questionnaire path, as Markdown tables (rebuilt on the toolbox).

Same report as tools/legacy/duration_stats.py (Analysis Matrix F1-34, F1-35), computed from canonical JSONL:
groups are codebook expressions with LamaPoll codes, so slug renames do not affect them.
Adds the break-offs by abandoned page (the page without a time on which a participant stopped, F11).

Duration = sum of page durations. A page longer than --extreme-page seconds (default 1800) is an
extreme pause: the response is excluded from the time statistics. Pages longer than 600 s are counted.
Groups with fewer than 3 used responses show counts only. Aggregates only.

  tools/duration.py [data/derived/latest/responses.jsonl] [--extreme-page 1800]
"""

import argparse
import statistics
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import paths  # noqa: E402
from lib.expr import Expr  # noqa: E402
from lib.stream import load_codebook, open_stream, usage_errors  # noqa: E402

MIN_N = 3
LONG_PAGE = 600
BOUNCE_RATE = 5.0
DEFAULT_INPUT = str(paths.DERIVED / paths.LATEST / paths.DEFAULT_RECORDS)  # works from any directory

GROUPS = [  # (label, base, expressions)
    ("All completed", "done", []),
    ("No EA practice / don't know (2.1)", "done", ["q11 in #4|#5"]),
    ("Exploring or planning EA (2.1)", "done", ["q11=#3"]),
    ("EA operational: early or established (2.1)", "done", ["q11 in #1|#2"]),
    ("HERM not in use, Section 5 path (3.2)", "done", ["q21 not in #2|#3|#4|#5"]),
    ("HERM evaluated or piloted, Section 4 + 5.1/5.2 (3.2)", "done", ["q21 in #2|#3"]),
    ("HERM active or embedded, Section 4 (3.2)", "done", ["q21 in #4|#5"]),
    ("**Heavy users:** EA operational and HERM Section 4", "done", ["q11 in #1|#2", "q21 in #2|#3|#4|#5"]),
    ("**Short path:** no EA practice and HERM not in use", "done", ["q11 in #4|#5", "q21 not in #2|#3|#4|#5"]),
    ("Break-off (participants, not completed)", "broken", []),
    (f"  of which left after consent (answer rate < {BOUNCE_RATE:g} %)", "broken",
     [f"_meta.response_rate<{BOUNCE_RATE:g}"]),
    ("**Preview** (0.1), all", "previews", []),
    ("  Preview clicked through to the end", "previews", ["_meta.completed=true"]),
    ("  Preview stopped early", "previews", ["_meta.completed=false"]),
    ("Leave (0.1)", "leavers", []),
]


def minutes(seconds):
    return f"{seconds / 60:.1f}"


class Timing:
    def __init__(self, extreme):
        self.extreme = extreme

    def is_extreme(self, r):
        return any(d > self.extreme for d in r["_meta"]["pages_s"])

    def has_long_page(self, r):
        return any(d > LONG_PAGE for d in r["_meta"]["pages_s"])

    def stats_row(self, label, rows):
        usable = [r for r in rows if not self.is_extreme(r)]
        excluded = len(rows) - len(usable)
        long_pages = sum(self.has_long_page(r) for r in usable)
        head = f"| {label} | {len(rows)} | {excluded} | {len(usable)} |"
        if len(usable) < MIN_N:
            return f"{head} – | – | {long_pages} |"
        q1, med, q3 = statistics.quantiles(sorted(sum(r["_meta"]["pages_s"]) for r in usable),
                                           n=4, method="inclusive")
        return f"{head} {minutes(med)} | {minutes(q1)}–{minutes(q3)} | {long_pages} |"


def build_report(stream, cb, extreme=1800):
    recs = list(stream)
    source = stream.header.get("source") or stream.header.get("snapshot") or "?"
    timing = Timing(extreme)
    by = lambda texts: [Expr(t, cb) for t in texts]  # noqa: E731
    sel = lambda rows, texts: [r for r in rows if all(e(r) for e in by(texts))]  # noqa: E731
    participants = sel(recs, ["q1=#3"])
    bases = {"done": sel(participants, ["_meta.completed=true"]),
             "broken": sel(participants, ["_meta.completed=false"]),
             "previews": sel(recs, ["q1=#2"]), "leavers": sel(recs, ["q1=#1"])}
    done, broken, previews, leavers = (bases[k] for k in ("done", "broken", "previews", "leavers"))
    out = [
        "## Completion time by questionnaire path",
        "",
        f"Source: `{source}` · {len(recs)} rows · {len(participants)} participants "
        f"({len(done)} completed), {len(previews)} previews, {len(leavers)} leave.",
        "",
        f"Duration = sum of page durations. **Excluded** = at least one page longer than "
        f"{extreme / 60:g} min (extreme pause, survey left open). **Long page** = a page longer than "
        f"{LONG_PAGE / 60:g} min among the used responses (kept). "
        f"Groups with fewer than {MIN_N} used responses show counts only.",
        "",
        "| Group | n | Excluded | Used | Median (min) | IQR (min) | Long page |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    out += [timing.stats_row(label, sel(bases[base], texts)) for label, base, texts in GROUPS]
    if not previews and not leavers:
        out += ["", "Note: the export contains no Preview or Leave responses; "
                    "it is probably filtered to participants. Export all respondents to measure them."]
    stops = Counter(r["_meta"]["last_page"] for r in broken)
    if stops:
        out += ["", "### Break-offs by last page visited (participants)", "",
                "| Last page | n |", "| ---: | ---: |"]
        out += [f"| {page} | {n} |" for page, n in sorted(stops.items())]
    kinds = {"Completed": done, "Not completed": broken, "Preview": previews}
    counts = {k: Counter(c for r in g for c in (r["_meta"]["channels"] or ["(none)"])) for k, g in kinds.items()}
    names = sorted(set().union(*counts.values()), key=lambda c: (-sum(counts[k][c] for k in kinds), c))
    if names:
        out += ["", "### Responses by distribution channel", "",
                "| Channel | " + " | ".join(kinds) + " |",
                "| --- |" + " ---: |" * len(kinds)]
        out += [f"| {c} | " + " | ".join(str(counts[k][c]) for k in kinds) + " |" for c in names]
        if any(len(r["_meta"]["channels"]) > 1 for g in kinds.values() for r in g):
            out += ["", "A response whose link carries several channels counts for each of them (D13)."]
    aband = Counter(r["_meta"]["abandoned_page"] for r in broken if r["_meta"]["abandoned_page"])
    if aband:
        out += ["", "### Break-offs by abandoned page (participants)", "",
                "The page shown when the participant stopped: the first page after the last submitted page. "
                "Its questions are `not_submitted`, not skipped (F11).", "",
                "| Abandoned page | n | Questions on the page |", "| ---: | ---: | --- |"]
        for page, n in sorted(aband.items()):
            qs = [qid for qid in cb.order if cb.questions[qid].get("page") == page]
            out.append(f"| {page} | {n} | {', '.join(qs) if qs else '–'} |")
    return "\n".join(out) + "\n"


@usage_errors
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("input", nargs="?", default=DEFAULT_INPUT)
    ap.add_argument("--extreme-page", type=float, default=1800)
    ap.add_argument("--codebook")
    args = ap.parse_args(argv)
    stream = open_stream(args.input)
    cb = load_codebook(args.codebook, stream.header)
    sys.stdout.write(build_report(stream, cb, args.extreme_page))


if __name__ == "__main__":
    main()
