#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Transform a LamaPoll export (label or code export) into canonical JSONL.

Writes data/derived/<snapshot>/:
  responses.jsonl   analysis records, one per response (no PII)
  restricted.jsonl  rid + e-mail, name, institution name, contact e-mail, OS, browser, referrer
  manifest.json     source, checksums, codebook version, counts
  unmatched.json    only with --lenient: choice values not in the codebook (counts)
and updates data/derived/latest.txt when the snapshot is the newest.

Prints aggregates only.

  tools/transform.py "$(tools/select.py)"
  tools/transform.py --check-only EXPORT       match against the codebook, write nothing
"""

import argparse
import datetime as dt
import json
import os
import secrets
import subprocess
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import canonical, jsonl, paths, readers, selection  # noqa: E402
from lib.codebook import Codebook  # noqa: E402

TOOLBOX_VERSION = "0.1"


def salt():
    p = paths.SALT
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(secrets.token_bytes(32))
        os.chmod(p, 0o600)
    return p.read_bytes()


def git_version():
    try:
        rev = subprocess.run(["git", "-C", str(paths.ROOT), "rev-parse", "--short", "HEAD"],
                             capture_output=True, text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", str(paths.ROOT), "status", "--porcelain", "tools", "codebook"],
                               capture_output=True, text=True).stdout.strip()
        return rev + ("+dirty" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return None


def run(export_path, codebook, out_root, snapshot=None, check_only=False, lenient=False, keep_raw=False,
        set_latest=None, salt_bytes=None):
    ex = readers.Export(export_path)
    snapshot = snapshot or ex.date or Path(export_path).stem
    conv = canonical.Converter(codebook, ex, snapshot, salt=salt_bytes if salt_bytes is not None else salt(),
                               keep_raw=keep_raw, strict=not lenient)
    records, restricted = [], []
    for row in ex.rows:
        rec, res = conv.convert(row)
        records.append(rec)
        restricted.append(res)
    q1 = Counter(r.get("q1") for r in records)
    first_q = codebook.order[0]
    counts = {
        "total": len(records),
        "completed": sum(r["_meta"]["completed"] for r in records),
        "incomplete": sum(not r["_meta"]["completed"] for r in records),
        first_q: {str(k): v for k, v in sorted(q1.items(), key=lambda kv: str(kv[0]))},
        "unmatched_values": sum(conv.unmatched.values()),
        "unknown_attribute_values": dict(conv.unknown_attrs),
        "several_channels": sum(len(r["_meta"]["channels"]) > 1 for r in records),
    }
    manifest = {
        "snapshot": snapshot, "source": Path(export_path).name, "sha256": readers.sha256(export_path),
        "kind": ex.kind, "ui_language": None if ex.kind == "codes" else ex.lang, "delimiter": ex.delimiter,
        "fingerprint": ex.fingerprint(), "attributes": len(ex.attrs), "pages": len(ex.pages),
        "codebook_version": codebook.version.get("hash"), "slug_status": codebook.version.get("slug_status"),
        "toolbox": {"version": TOOLBOX_VERSION, "git": git_version()},
        "created": dt.datetime.now().isoformat(timespec="seconds"),
        "counts": counts,
        "restricted_fields": sorted(k for r in restricted[:1] for k in r if k != "rid"),
    }
    if check_only:
        return manifest, None
    out = Path(out_root) / snapshot
    out.mkdir(parents=True, exist_ok=True)
    header = {"snapshot": snapshot, "source": Path(export_path).name, "codebook": codebook.version.get("hash"),
              "source_kind": ex.kind,
              "fields": [f for f in codebook.fields if not codebook.is_pii(f)], "filters": []}
    with open(out / "responses.jsonl", "w", encoding="utf-8", newline="\n") as f:
        jsonl.write(records, f, header=header)
    with open(out / "restricted.jsonl", "w", encoding="utf-8", newline="\n") as f:
        jsonl.write(restricted, f)
    os.chmod(out / "restricted.jsonl", 0o600)
    if lenient:
        unmatched = [{"field": k[0], "normalised": k[1], "n": n} for k, n in conv.unmatched.most_common()]
        (out / "unmatched.json").write_text(json.dumps(unmatched, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    pointer = Path(out_root) / "latest.txt"
    current = pointer.read_text(encoding="utf-8").strip() if pointer.exists() else ""
    if set_latest or (set_latest is None and snapshot >= current):
        paths.write_pointer(out_root, snapshot)
    return manifest, out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("export", nargs="?", help="LamaPoll export (default: tools/select.py choice)")
    ap.add_argument("--codebook", default=str(paths.CODEBOOK))
    ap.add_argument("--out-root", default=str(paths.DERIVED))
    ap.add_argument("--snapshot", help="snapshot name (default: date in the file name)")
    ap.add_argument("--check-only", action="store_true")
    ap.add_argument("--lenient", action="store_true", help="collect unmatched values instead of stopping")
    ap.add_argument("--keep-raw", action="store_true", help="add _raw with the unchanged export values")
    ap.add_argument("--set-latest", action="store_true", default=None,
                    help="point latest.txt to this snapshot even if it is older")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    cb = Codebook.load(args.codebook)
    export = args.export
    if not export:
        try:
            export = selection.choose(selection.candidates(paths.DATA), codebook=cb).path
        except selection.SelectionError as exc:
            sys.exit(f"error: {exc}")
    if not paths.is_under(args.out_root, paths.DATA) and not os.environ.get("HERM_ALLOW_OUT_ROOT"):
        print(f"error: --out-root must be under {paths.DATA} (personal data)", file=sys.stderr)
        sys.exit(3)
    try:
        manifest, out = run(export, cb, args.out_root, snapshot=args.snapshot, check_only=args.check_only,
                            lenient=args.lenient, keep_raw=args.keep_raw, set_latest=args.set_latest)
    except (canonical.Unmatched, readers.ExportError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
    if args.json:
        print(json.dumps(manifest, ensure_ascii=False))
        return
    c = manifest["counts"]
    print(f"{manifest['source']} ({manifest['kind']}{'/' + manifest['ui_language'] if manifest['ui_language'] else ''})"
          f" -> {'(check only)' if out is None else out}")
    print(f"  responses {c['total']} · completed {c['completed']} · incomplete {c['incomplete']} · "
          f"q1 {c[next(k for k in c if k.startswith('q'))]}")
    print(f"  codebook {manifest['codebook_version']} (slugs {manifest['slug_status']}) · unmatched {c['unmatched_values']}"
          f" · several channels {c['several_channels']} · unknown attributes {c['unknown_attribute_values'] or 0}")


if __name__ == "__main__":
    main()
