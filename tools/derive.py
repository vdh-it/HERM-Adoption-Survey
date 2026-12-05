#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Add derived variables to canonical JSONL (DraftToolBox.md section 8, Analysis Matrix B).

  tools/derive.py data/derived/latest/responses.jsonl                 # summary (aggregates only)
  tools/derive.py data/derived/latest/responses.jsonl --jsonl | tools/filter.py --keep COUNTRY_GROUP,q13 ...
  tools/filter.py $D -w "q11 in #1|#2" --jsonl | tools/derive.py --jsonl | tools/tab.py q13 by COUNTRY_GROUP

Variables (definitions in tools/lib/derived.py):
  COUNTRY                    q3; if q3 is unanswered, the unambiguous link country
  COUNTRY_SOURCE             q3 | link
  CHANNEL_COUNTRY_MISMATCH   1 if q3 and the link country differ (q3 wins), 0 if equal
  COUNTRY_GROUP              COUNTRY if the snapshot has >= 5 consented responses of that country that
                             submitted page 2, from >= 5 institutions; otherwise _other ("Other
                             countries"); for analysis, reports and the published dataset
  FIELD_PHASE                2 for links with the attribute Phase_2, otherwise 1 (survey stays open)

Country groups are always computed on the whole snapshot (--reference, default: the snapshot named in
the stream header), so a filter before derive.py does not change them. The stream header records the
group definition. Records leave the tool only with --jsonl (pipe) or -o FILE under data/derived/.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import derived, jsonl, paths  # noqa: E402
from lib.stream import (EXIT_DATA, EXIT_USAGE, check_output_path, die, load_codebook,  # noqa: E402
                        open_stream, usage_errors)

STALE = "the records lack _meta.countries (snapshot built before 2026-12-04); re-run tools/transform.py"


def reference_records(path, cb):
    stream = open_stream(path)
    if stream.header.get("codebook") and cb.version.get("hash") and stream.header["codebook"] != cb.version["hash"]:
        die(f"reference {path} was built with codebook {stream.header['codebook']}; re-run tools/transform.py",
            EXIT_DATA)
    if stream.header.get("filters"):
        die(f"reference {path} is a filtered stream; country groups need the whole snapshot", EXIT_USAGE)
    return list(stream)


@usage_errors
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("input", nargs="?", default="-", help="JSONL file, snapshot directory or - (stdin); 'latest' resolves")
    ap.add_argument("--reference", help="whole snapshot for the country groups (default: from the header)")
    ap.add_argument("--min-records", type=int, default=derived.MIN_RECORDS)
    ap.add_argument("--jsonl", "--emit", dest="emit", action="store_true", help="write records to stdout")
    ap.add_argument("-o", "--output")
    ap.add_argument("--codebook")
    args = ap.parse_args(argv)

    stream = open_stream(args.input)
    header = dict(stream.header)
    cb = load_codebook(args.codebook, header)
    records = list(stream)
    if args.reference:
        ref_path = args.reference
    elif not header.get("filters") and args.input != "-":
        ref_path = None  # the input is the whole snapshot
    elif header.get("snapshot"):
        ref_path = str(paths.DERIVED / header["snapshot"] / "responses.jsonl")
    else:
        die("cannot find the whole snapshot for the country groups; pass --reference", EXIT_USAGE)
    try:
        ref = records if ref_path is None else reference_records(ref_path, cb)
        groups = derived.country_groups(ref, cb, args.min_records)
        valid = derived.country_options(cb)
        out = [derived.apply(r, valid, set(groups["groups"])) for r in records]
    except derived.StaleSnapshot:
        die(STALE, EXIT_DATA)

    fields = list(header.get("fields") or [f for f in cb.fields if not cb.is_pii(f)])  # as filter.py
    fields += [f for f in derived.FIELDS if f not in fields]
    header.update({"fields": fields, "codebook": cb.version.get("hash"),
                   "derived": {**header.get("derived", {}), "COUNTRY_GROUP": groups}})

    if args.output or args.emit:
        if args.output:
            args.output = check_output_path(args.output)
        target = open(args.output, "w", encoding="utf-8", newline="") if args.output else sys.stdout
        jsonl.write(out, target, header=header)
        if args.output:
            target.close()
            print(f"n={len(out)} -> {args.output}", file=sys.stderr)
        return

    src = {}
    for r in out:
        src[r["COUNTRY_SOURCE"]] = src.get(r["COUNTRY_SOURCE"], 0) + 1
    mism = sum(1 for r in out if r["CHANNEL_COUNTRY_MISMATCH"] == 1)
    multi = sum(1 for r in out if len({str(c).upper() for c in r["_meta"].get("countries") or []}
                                      - derived.NEUTRAL_LINK_COUNTRIES) > 1)
    print(f"n={len(out)} · snapshot {header.get('snapshot')} · codebook {cb.version.get('hash')}")
    print("COUNTRY_SOURCE: " + ", ".join(f"{k or 'none'} {v}" for k, v in sorted(src.items(), key=str)))
    print(f"CHANNEL_COUNTRY_MISMATCH = 1: {mism} · records with more than one link country: {multi}")
    phases = {}
    for r in out:
        phases[r["FIELD_PHASE"]] = phases.get(r["FIELD_PHASE"], 0) + 1
    print("FIELD_PHASE: " + ", ".join(f"{k}: {v}" for k, v in sorted(phases.items())))
    print(f"COUNTRY_GROUP ({groups['base']}, at least {groups['min_records']} records from at least "
          f"{groups['min_institutions']} institutions):")
    for c in groups["groups"] + groups["pooled_by_institutions"]:
        inst = groups["institutions"].get(c, 0)
        flag = (f"  ! fewer than {derived.MIN_INSTITUTIONS} institutions: pooled into {derived.OTHER_LABEL}"
                if c in groups["pooled_by_institutions"] else "")
        print(f"  {derived.label(cb, 'COUNTRY', c)}: {groups['records'][c]} records, {inst} institutions, "
              f"{groups['filled_from_link'].get(c, 0)} from link{flag}")
    pooled = {c: n for c, n in groups["records"].items() if c not in groups["groups"]}
    print(f"  {derived.OTHER_LABEL}: {len(pooled)} countries, {sum(pooled.values())} records")


if __name__ == "__main__":
    main()
