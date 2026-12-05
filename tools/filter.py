#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Select rows and columns of canonical JSONL; stages chain through pipes (DraftToolBox.md section 7).

Rows:     -w EXPR (repeatable; AND, or OR with --any), --preset NAME (from the codebook)
Columns:  --keep / --drop with q11, q20-q28, set:ea_core, page:6-8, meta:channels (comma-separated)
Privacy:  without --jsonl or -o only n, fields and the filter chain are printed. Free-text fields are
          removed unless --text (only with -o). -o must be under data/derived/ (else exit 3).
Output:   --jsonl (records to stdout, for pipes), -o FILE, --format jsonl|tsv|csv,
          --headers id|var|en|de|short|bp, --labels slug|full|code, --count, --plain (no stream header)

  D=data/derived/latest/responses.jsonl
  tools/filter.py $D --preset analysis -w "q11 in established|early"
  tools/filter.py $D -w q1=preview --jsonl | tools/tab.py _meta.channels
  tools/filter.py $D --preset analysis --keep set:barriers,meta:channels -o data/derived/latest/barriers.jsonl

Exit codes: 0 ok, 1 data error, 2 usage error (unknown option or value), 3 privacy block.
"""

import argparse
import csv
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import jsonl, paths  # noqa: E402
from lib.codebook import CodebookError  # noqa: E402
from lib.expr import compile_all  # noqa: E402
from lib.stream import (EXIT_PRIVACY, EXIT_USAGE, check_output_path, die, load_codebook,  # noqa: E402
                        open_stream, usage_errors)

ALWAYS = ("rid", "snapshot", "source_kind", "_meta", "_status")


def split_list(values):
    return [t for v in values or [] for t in v.split(",") if t.strip()]


def expand(cb, tokens):
    out = []
    for t in tokens:
        for f in cb.expand_selector(t):
            if f not in out:
                out.append(f)
    return out


def flat_columns(cb, fields):
    """Flatten fields for TSV/CSV: (column key, path, qid, sub, codebook column or None)."""
    cols = []
    for f in fields:
        if f.startswith("_meta."):
            cols.append((f, f, None, None, None))
            continue
        q = cb.field_question(f)
        if q is None:
            cols.append((f, f, None, None, None))
            continue
        if f.endswith("_other"):
            col = next(c for c in q["columns"] if c["role"] == "other_text")
            cols.append((f, f, q["id"], None, col))
        elif q["type"] in ("multi", "matrix") and "." not in f:
            for c in q["columns"]:
                if c["role"] in ("item", "row"):
                    cols.append((f"{f}.{c['slug']}", f, q["id"], c["slug"], c))
        else:
            cols.append((f, f, q["id"], None, q["columns"][0]))
    return cols


def header_name(cb, key, qid, sub, col, style):
    if qid is None or style == "id":
        return key
    q = cb.questions[qid]
    if style == "var":
        return col["var"] if col else key
    if style in ("en", "de"):
        return col[f"header_{style}"] if col else q[f"header_{style}"]
    if style == "short":
        return q["short"] + (f" - {col['label']}" if sub else "") + (" - other text" if key.endswith("_other") else "")
    if style == "bp":
        return (q.get("bp") or q["id"]) + (f" {sub}" if sub else "") + (" other" if key.endswith("_other") else "")
    return key


def cell(cb, rec, key, path, qid, sub, labels):
    val = rec.get(path) if not path.startswith("_meta.") else rec.get("_meta", {}).get(path[6:])
    if qid is not None:
        q = cb.questions[qid]
        if q["type"] == "multi" and sub:
            if val is None:
                return ""
            ticked = sub in val
            if labels == "full":
                return next(c["label"] for c in q["columns"] if c.get("slug") == sub) if ticked else ""
            return "1" if ticked else "0"
        if q["type"] == "matrix" and sub:
            val = (val or {}).get(sub)
        if q["type"] in ("single", "matrix") and val is not None and not key.endswith("_other"):
            if labels == "full":
                return cb.label(qid, val)
            if labels == "code":
                return str(cb.code(qid, val))
    if val is None:
        return ""
    if isinstance(val, list):
        return "|".join(map(str, val))
    if isinstance(val, bool):
        return "true" if val else "false"
    return str(val).replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")


@usage_errors
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("input", nargs="?", default="-", help="JSONL file, snapshot directory or - (stdin); 'latest' resolves")
    ap.add_argument("-w", "--where", action="append", default=[], metavar="EXPR")
    ap.add_argument("--any", action="store_true", help="combine -w with OR")
    ap.add_argument("--preset", action="append", default=[])
    ap.add_argument("--prefix", action="store_true", help="allow unique label prefixes as values")
    ap.add_argument("--keep", action="append")
    ap.add_argument("--drop", action="append")
    ap.add_argument("--text", action="store_true", help="keep free-text fields (only with -o)")
    ap.add_argument("--jsonl", "--emit", dest="emit", action="store_true", help="write records to stdout")
    ap.add_argument("-o", "--output")
    ap.add_argument("--format", choices=("jsonl", "tsv", "csv"), default="jsonl")
    ap.add_argument("--headers", choices=("id", "var", "en", "de", "short", "bp"), default="id")
    ap.add_argument("--labels", choices=("slug", "full", "code"), default="slug")
    ap.add_argument("--count", action="store_true")
    ap.add_argument("--plain", action="store_true", help="no _stream header line")
    ap.add_argument("--codebook")
    args = ap.parse_args(argv)

    if args.text and not args.output:
        die("--text keeps free text and is only allowed with -o FILE under data/derived/", EXIT_PRIVACY)
    if args.output:
        args.output = check_output_path(args.output)
    stream = open_stream(args.input)
    header = dict(stream.header)
    cb = load_codebook(args.codebook, header)
    fields = header.get("fields") or [f for f in cb.fields if not cb.is_pii(f)]
    dropped = header.get("dropped", {})
    stage = header.get("stages", 0) + 1

    texts = []
    for name in args.preset:
        if name not in cb.presets:
            raise CodebookError(f"unknown preset {name!r}; valid: {', '.join(cb.presets)}")
        texts += cb.presets[name]["filters"]
    texts += args.where
    exprs = compile_all(texts, cb, prefix=args.prefix)
    for e in exprs:
        base = e.field.split(".", 1)[0]
        if not e.field.startswith("_meta.") and cb.field_question(e.field) and base not in fields:
            where = f" in stage {dropped[base]}" if base in dropped else ""
            die(f"{base} was dropped{where}; it is not in this stream", EXIT_USAGE)

    # projection (after filtering, so a call can filter on a field it does not output)
    out_fields = list(fields)
    if args.keep:
        keep = expand(cb, split_list(args.keep))
        out_fields = [f for f in keep if f.startswith("_meta.") or f in fields or "." in f]
        out_fields = [f for f in out_fields if not f.startswith("_meta.")]
    if args.drop:
        drop = set(expand(cb, split_list(args.drop)))
        out_fields = [f for f in out_fields if f not in drop]
    if not args.text:
        out_fields = [f for f in out_fields if not cb.is_free_text(f)]
    out_fields = [f for f in out_fields if not cb.is_pii(f)]
    for f in fields:
        if f not in out_fields and f not in dropped:
            dropped[f] = stage
    meta_keep = [t[5:] for t in split_list(args.keep) if t.startswith("meta:")] if args.keep else None

    def project(rec):
        out = {k: rec[k] for k in ALWAYS if k in rec}
        for f in out_fields:
            if "." in f:
                base = f.split(".", 1)[0]
                out.setdefault(base, rec.get(base))
            else:
                out[f] = rec.get(f)
        if meta_keep is not None and "_meta" in out:
            pass  # _meta is always carried: later stages filter on it; it holds no free text
        if "_status" in out:
            out["_status"] = {k: v for k, v in out["_status"].items() if k in out}
        return out

    match = (lambda r: any(e(r) for e in exprs)) if args.any else (lambda r: all(e(r) for e in exprs))
    rows = (project(r) for r in stream if not exprs or match(r))
    chain = header.get("filters", []) + ([("any: " if args.any else "") + " ; ".join(texts)] if texts else [])
    new_header = {**header, "fields": [f for f in out_fields], "filters": chain, "dropped": dropped,
                  "stages": stage, "codebook": cb.version.get("hash")}
    if not new_header.get("snapshot"):
        new_header["snapshot"] = None

    if args.output or args.emit:
        target = open(args.output, "w", encoding="utf-8", newline="") if args.output else sys.stdout
        n = write(cb, rows, target, args, new_header, out_fields)
        if args.output:
            target.close()
            print(f"n={n} -> {args.output}", file=sys.stderr)
        return
    n = sum(1 for _ in rows)
    if args.count:
        print(n)
        return
    print(f"n={n}")
    print(f"snapshot: {header.get('snapshot')} · codebook: {cb.version.get('hash')}")
    print("filters: " + (" | ".join(chain) if chain else "(none)"))
    shown = out_fields if len(out_fields) <= 30 else out_fields[:30] + [f"… {len(out_fields) - 30} more"]
    print("fields: " + ", ".join(shown))
    print("(records are written only with --jsonl for pipes or -o FILE under data/derived/)")


def write(cb, rows, target, args, header, fields):
    n = 0
    if args.format == "jsonl":
        if not args.plain:
            target.write(jsonl.dumps({"_stream": header}) + "\n")
        for rec in rows:
            target.write(jsonl.dumps(rec) + "\n")
            n += 1
        return n
    cols = [("rid", "rid", None, None, None)] + flat_columns(cb, fields)
    buf = io.StringIO()
    w = csv.writer(buf, delimiter="\t" if args.format == "tsv" else ",", lineterminator="\n",
                   quoting=csv.QUOTE_MINIMAL)
    w.writerow([header_name(cb, *c[:1], *c[2:], args.headers) for c in cols])
    for rec in rows:
        w.writerow([rec.get("rid", "")] + [cell(cb, rec, key, path, qid, sub, args.labels)
                                           for key, path, qid, sub, _ in cols[1:]])
        n += 1
    target.write(buf.getvalue())
    return n


if __name__ == "__main__":
    main()
