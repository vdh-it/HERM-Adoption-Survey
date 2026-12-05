#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Choose the data snapshot: the newest matching LamaPoll export, or one chosen on the command line.

Prints the path of the chosen export (for "$(tools/select.py)"). Ranking: date in the file name,
then code export over label export, plain name over variants, comma over semicolon, more rows.
Files that do not match the codebook are skipped unless --allow-schema-mismatch is given.

  tools/select.py                        path of the newest matching export
  tools/select.py --list [--json]        all exports with classification
  tools/select.py --date 2026-12-03
  tools/select.py --kind labels          override the preference for code exports
  tools/select.py --path "data/…csv"     describe and check one file
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import paths, readers, selection  # noqa: E402
from lib.codebook import Codebook  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("--data-dir", default=str(paths.DATA))
    ap.add_argument("--codebook", default=str(paths.CODEBOOK))
    ap.add_argument("--date")
    ap.add_argument("--kind", choices=("codes", "labels"))
    ap.add_argument("--path", help="describe and check one file")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--allow-schema-mismatch", action="store_true")
    args = ap.parse_args(argv)
    cb = Codebook.load(args.codebook)

    if args.path:
        c = selection.Candidate(args.path)
        info = c.info(cb)
        if c.export is not None and not info["matches_codebook"]:
            info["mismatch"] = cb.mismatch_summary(c.export)
        info["sha256"] = readers.sha256(args.path)
        print(json.dumps(info, ensure_ascii=False, indent=None if args.json else 2))
        sys.exit(0 if info.get("matches_codebook") else 1)

    cands = selection.candidates(args.data_dir)
    if args.list:
        infos = [c.info(cb) for c in cands]
        if args.json:
            print(json.dumps(infos, ensure_ascii=False))
            return
        print(f"{'date':10}  {'kind':6} {'ui':3} {'d':1} {'rows':>5} {'cols':>4} {'attr':>4} {'cb':3}  file")
        for i in sorted(infos, key=lambda i: (i["date"] or "", i["file"]), reverse=True):
            if "error" in i:
                print(f"{i['date'] or '?':10}  error: {i['error']}  {i['file']}")
                continue
            print(f"{i['date']:10}  {i['kind']:6} {i['ui_language'] or '-':3} {i['delimiter']:1} {i['rows']:>5} "
                  f"{i['columns']:>4} {i['attributes']:>4} {'yes' if i['matches_codebook'] else 'NO':3}  {i['file']}")
        return
    try:
        best = selection.choose(cands, kind=args.kind, date=args.date, codebook=cb,
                                allow_mismatch=args.allow_schema_mismatch)
    except selection.SelectionError as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
    if args.json:
        print(json.dumps(best.info(cb), ensure_ascii=False))
    else:
        print(best.path)


if __name__ == "__main__":
    main()
