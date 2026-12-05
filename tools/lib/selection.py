# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Find and rank LamaPoll raw exports in data/ (shared by select.py and build_codebook.py).

Ranking (DraftToolBox.md 5.1):
1. date in the file name, newest first (mtime is unreliable under the sync tool)
2. export kind: code export preferred (precise status), unless a kind is requested
3. plain file name over variants: no '(1)', no '_AllgCSV' / '_WindowsCSV' / '_OpenOffice-…'
4. comma over semicolon delimiter
5. more data rows (an export-dialogue filter only removes rows)
A tie after these rules stops with a list instead of guessing.
"""

import re
from pathlib import Path

from . import readers

VARIANT_RE = re.compile(r"(\(\d+\)|_[A-Za-z][\w-]*CSV|_OpenOffice[\w-]*)\.csv$", re.I)


class Candidate:
    def __init__(self, path):
        self.path = Path(path)
        self.error = None
        try:
            self.export = readers.Export(self.path)
        except (readers.ExportError, OSError, UnicodeDecodeError) as exc:
            self.export, self.error = None, str(exc)

    @property
    def date(self):
        m = readers.DATE_RE.match(self.path.name)
        return m.group(1) if m else None

    @property
    def variant(self):
        return bool(VARIANT_RE.search(self.path.name))

    def info(self, codebook=None):
        e = self.export
        out = {"path": str(self.path), "file": self.path.name, "date": self.date, "variant": self.variant}
        if e is None:
            out["error"] = self.error
            return out
        out.update({"kind": e.kind, "ui_language": None if e.kind == "codes" else e.lang,
                    "delimiter": e.delimiter, "rows": len(e.rows), "columns": len(e.header),
                    "question_columns": len(e.questions), "attributes": len(e.attrs),
                    "pages": len(e.pages), "fingerprint": e.fingerprint()})
        if codebook is not None:
            out["matches_codebook"] = codebook.matches(e)
        return out

    def rank_key(self, prefer_kind):
        e = self.export
        return (self.date or "",
                1 if e and e.kind == prefer_kind else 0,
                0 if self.variant else 1,
                1 if e and e.delimiter == "," else 0,
                len(e.rows) if e else -1)


def candidates(data_dir):
    return [Candidate(p) for p in sorted(Path(data_dir).glob("*.csv")) if readers.is_export_name(p.name)]


class SelectionError(Exception):
    pass


def choose(cands, prefer_kind="codes", kind=None, date=None, codebook=None, allow_mismatch=False,
           lang=None):
    pool = [c for c in cands if c.export is not None]
    if kind:
        pool = [c for c in pool if c.export.kind == kind]
    if lang:
        pool = [c for c in pool if c.export.lang == lang]
    if date:
        pool = [c for c in pool if c.date == date]
    if codebook is not None and not allow_mismatch:
        pool = [c for c in pool if codebook.matches(c.export)]
    if not pool:
        raise SelectionError("no matching export" + (f" for {date}" if date else "")
                             + ("" if allow_mismatch or codebook is None else
                                " that matches the codebook (try --allow-schema-mismatch or --list)"))
    pool.sort(key=lambda c: c.rank_key(kind or prefer_kind), reverse=True)
    best = pool[0]
    ties = [c for c in pool if c.rank_key(kind or prefer_kind) == best.rank_key(kind or prefer_kind)]
    if len(ties) > 1:
        raise SelectionError("cannot decide between: " + "; ".join(c.path.name for c in ties))
    return best
