#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Generate synthetic LamaPoll exports from the codebook (for tests and agent development).

The same synthetic responses are written as any of: code export, English label export, German label
export, with ',' or ';' as delimiter. The generator reproduces what the real exports show:
missing-value codes, page times (none for the abandoned page), conditionally hidden questions,
attributes in arbitrary order and number (also two Distribution_* values), LamaPoll's text changes
(delimiter removed, trailing spaces, NBSP) and free text with line breaks and U+2028.

  tools/synth.py --out DIR [--n 60] [--seed 1] [--kinds codes,en,de] [--delimiter ,]
"""

import argparse
import csv
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import paths, readers  # noqa: E402
from lib.codebook import Codebook  # noqa: E402

CHANNELS = ["ZKI", "SURF", "UCISA", "SIG", "Projects", "CINECA"]
COUNTRIES = ["DE", "NL", "GB", "IT", "AT", "FR"]
TEXTS = ["Short answer", "Two lines\nsecond line", "Windows break\r\nnext", "Line separator inside",
         "Commas, and; semicolons", 'Quote "inside" text', "Tab\there", "Ümlaut and ß"]


class Response:
    pass


def generate(cb, n=60, seed=1, n_pages=12):
    rnd = random.Random(seed)
    out = []
    for i in range(n):
        r = Response()
        r.id = str(100000 + i)
        r.q1 = rnd.choices([1, 2, 3], weights=[5, 30, 65])[0]
        r.completed = rnd.random() < 0.55
        r.stop = None if r.completed else rnd.randint(1, n_pages)  # abandoned page
        times = []
        for p in range(1, n_pages + 1):
            if r.completed or p < r.stop:
                t = rnd.choice([rnd.randint(3, 400), rnd.randint(3, 120), rnd.randint(601, 900)]) \
                    if rnd.random() < 0.97 else rnd.randint(2000, 90000)
                times.append(t)
            else:
                times.append(0)
        r.pages = times
        r.answers, r.codes, r.page_state = {}, {}, {}
        for qid in cb.order:
            q = cb.questions[qid]
            p = q.get("page") or 1
            submitted = times[p - 1] > 0
            abandoned = r.stop == p
            hidden = q.get("conditional") and rnd.random() < 0.3
            r.page_state[qid] = "submitted" if submitted else "abandoned" if abandoned else "unseen"
            r.codes[qid] = state = "hidden" if hidden and (submitted or abandoned) else r.page_state[qid]
            r.answers[qid] = answer(q, rnd) if state == "submitted" and rnd.random() < 0.85 else None
        first = cb.order[0]  # the consent question is required: answered whenever page 1 was submitted
        if r.codes[first] == "submitted":
            r.answers[first] = {"code": r.q1}
        attrs = []
        if rnd.random() < 0.95:
            attrs = [f"Country_{rnd.choice(COUNTRIES)}", f"Distribution_{rnd.choice(CHANNELS)}",
                     rnd.choice(["main", "main", "reminder"])]
            if rnd.random() < 0.1:
                attrs.append(f"Distribution_{rnd.choice(CHANNELS)}")
            rnd.shuffle(attrs)
            if len(out) % 9 == 4:  # second field phase marker (Distribution.md rule 8); after the shuffle,
                attrs.append("Phase_2")  # so the random stream and all other synthetic values stay unchanged
        r.attrs = attrs
        r.rate = round(rnd.uniform(0, 100), 1)
        r.start = f"2026-11-{rnd.randint(10, 28):02d} {rnd.randint(7, 20):02d}:{rnd.randint(0, 59):02d}:00"
        out.append(r)
    return out


def answer(q, rnd):
    t = q["type"]
    if t == "single":
        o = rnd.choice(q["options"])
        a = {"code": o["code"]}
        if o.get("other") and any(c["role"] == "other_text" for c in q["columns"]):
            a["other"] = rnd.choice(TEXTS)
        return a
    if t == "multi":
        items = [c for c in q["columns"] if c["role"] == "item"]
        ticked = [c["var"] for c in items if rnd.random() < 0.3]
        a = {"ticked": ticked}
        other = [c for c in items if c["slug"] == "other"]
        if other and other[0]["var"] in ticked and any(c["role"] == "other_text" for c in q["columns"]):
            a["other"] = rnd.choice(TEXTS)
        return a if ticked else None
    if t == "matrix":
        cells = {c["var"]: rnd.choice(q["options"])["code"] for c in q["columns"]
                 if c["role"] == "row" and rnd.random() < 0.8}
        a = {"cells": cells}
        if cells and any(c["role"] == "other_text" for c in q["columns"]) and rnd.random() < 0.3:
            a["other"] = rnd.choice(TEXTS)
        return a if cells else None
    return {"text": rnd.choice(TEXTS)}


def lamapoll_label(text, delimiter, rnd):
    """LamaPoll's changes to exported label texts."""
    text = text.replace(delimiter, "")
    if rnd.random() < 0.1:
        text += " "
    if rnd.random() < 0.1:
        text = text.replace(" ", " ", 1)
    return text


def cells_for(cb, r, kind, delimiter, rnd):
    """Question cells in codebook column order."""
    codes = kind == "codes"
    out = []
    for qid in cb.order:
        q = cb.questions[qid]
        a, state = r.answers.get(qid), r.codes[qid]
        miss_choice = {"hidden": "-2", "unseen": "-2", "abandoned": "-1", "submitted": "-1"}[state]
        for c in q["columns"]:
            role = c["role"]
            if role == "other_text" or role == "text":
                text = (a or {}).get("other" if role == "other_text" else "text")
                if text is None:
                    out.append("-4" if codes else "")
                else:
                    out.append(text.replace(delimiter, ""))
            elif role == "value":
                if a is None:
                    out.append(miss_choice if codes else "")
                else:
                    o = next(o for o in q["options"] if o["code"] == a["code"])
                    out.append(str(o["code"]) if codes else lamapoll_label(o["label"], delimiter, rnd))
            elif role == "item":
                if a is None:
                    out.append(miss_choice if codes else "")
                elif c["var"] in a["ticked"]:
                    out.append("1" if codes else lamapoll_label(c["label"], delimiter, rnd))
                else:
                    out.append("-1" if codes else "")
            elif role == "row":
                code = (a or {}).get("cells", {}).get(c["var"])
                if code is None:
                    out.append((miss_choice if a is None else "-1") if codes else "")
                else:
                    o = next(o for o in q["options"] if o["code"] == code)
                    out.append(str(code) if codes else lamapoll_label(o["label"], delimiter, rnd))
    return out


def write_export(cb, responses, path, kind="codes", delimiter=",", seed=1):
    rnd = random.Random(seed + 7)
    lang = "codes" if kind == "codes" else kind
    li = readers.LANG_INDEX[lang]
    n_attr = max((len(r.attrs) for r in responses), default=3) or 3
    n_pages = len(responses[0].pages)
    meta = lambda role: readers.META[role][li]  # noqa: E731
    if kind == "codes":
        qhead = cb.expected_vars
    else:
        qhead = [c[f"header_{kind}"] for qid in cb.order for c in cb.questions[qid]["columns"]]
    header = [meta(m) for m in ("id", "nr", "email", "name", "type", "date")] + qhead + \
        [meta(m) for m in ("anonymous", "completed", "finished", "duration", "rate")] + \
        [readers.attr_template(lang, k) for k in range(1, n_attr + 1)] + \
        [meta(m) for m in ("language", "start", "end", "device", "os", "browser", "referrer", "runtime")] + \
        [readers.page_template(lang, k) for k in range(1, n_pages + 1)]
    dec = "," if kind == "de" else "."
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=delimiter, lineterminator="\r\n")
        w.writerow(header)
        for k, r in enumerate(responses):
            total = sum(r.pages)
            attrs = r.attrs + [("-4" if kind == "codes" else "")] * (n_attr - len(r.attrs))
            rt = total + 7
            row = [r.id, str(k + 1), f"person{k}@example.org", f"Person {k}", "1", r.start] + \
                cells_for(cb, r, kind, delimiter, rnd) + \
                ["0", "1" if r.completed else "0", "0", f"{total}{dec}25", f"{r.rate}%".replace(".", dec)] + \
                attrs + ["en", r.start, r.start, "PC/Desktop", "Linux", "Firefox", "", f" {rt // 3600:02d}:{rt % 3600 // 60:02d}:{rt % 60:02d}"] + \
                [str(t) for t in r.pages]
            w.writerow(row)
    return path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--kinds", default="codes,en,de")
    ap.add_argument("--delimiter", default=",")
    ap.add_argument("--date", default="2026-12-31")
    ap.add_argument("--codebook", default=str(paths.CODEBOOK))
    args = ap.parse_args(argv)
    cb = Codebook.load(args.codebook)
    resp = generate(cb, args.n, args.seed)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    names = {"codes": "Raw data from survey SYNTH (codes)", "en": "Raw data from survey SYNTH",
             "de": "Rohdaten von Umfrage SYNTH"}
    for kind in args.kinds.split(","):
        p = out / f"{args.date}-{names[kind]}.csv"
        write_export(cb, resp, p, kind, args.delimiter, args.seed)
        print(p)


if __name__ == "__main__":
    main()
