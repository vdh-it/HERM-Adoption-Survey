# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Readers for the three LamaPoll export dialects.

- label export, English UI:  'Question 11 - …', 'completed', 'Duration for Page 1 (in s)'
- label export, German UI:   'Frage 11 - …', 'abgeschlossen', 'Dauer für Seite 1 (in s)'
- code export:               'V23', 'V24.C1', 'vCOMPLETED', 'vPAGETIME1'

Each reader classifies the columns by role. Question columns keep their
order; link attributes and page times are recognised by pattern for any N.
"""

import csv
import hashlib
import re
from pathlib import Path

from . import normalise

# role: (code export, English UI, German UI)
META = {
    "id": ("vID", "ID", "ID"),
    "nr": ("vNR", "No.", "Nr."),
    "email": ("vEMAIL", "e-mail", "E-Mail"),
    "name": ("vNAME", "Name", "Name"),
    "type": ("vTYPE", "Type", "Typ"),
    "date": ("vDATE", "Date", "Datum"),
    "anonymous": ("vANONYM", "is anonymous", "ist anonym"),
    "completed": ("vCOMPLETED", "completed", "abgeschlossen"),
    "finished": ("vFINISHED", "terminated", "beendet"),
    "duration": ("vDURATION", "Response time (in s)", "Beantwortungsdauer (in s)"),
    "rate": ("vQUOTE", "Response rate", "Antwort-Quote"),
    "language": ("vLANG", "Language", "Sprache"),
    "start": ("vSTART", "Start time", "Startzeit"),
    "end": ("vEND", "End time", "Endzeit"),
    "device": ("vDEVICE", "Device", "Gerät"),
    "os": ("vOS", "Operating system", "Betriebssystem"),
    "browser": ("vBROWSER", "Browser", "Browser"),
    "referrer": ("vREFERER", "Referrer", "Referrer"),
    "runtime": ("vRUNTIME", "Runtime", "Laufzeit"),
}
LANG_INDEX = {"codes": 0, "en": 1, "de": 2}
ATTR_RE = re.compile(r"^(?:vATTR|Attribute |Attribut )(\d+)$")
PAGE_RE = re.compile(r"^(?:vPAGETIME(\d+)|Duration for Page (\d+) \(in s\)|Dauer für Seite (\d+) \(in s\))$")
CODE_VAR_RE = re.compile(r"^V\d+(?:\.\d+)?(?:\.C\d+)?$")
LABEL_Q_RE = re.compile(r"^(Question|Frage) (\d+) - (.*)$", re.S)
INPUT_PREFIX = {"en": "Input for ", "de": "Eingabe für "}
MATRIX_SUFFIX_RE = re.compile(r" / \((?:Columns|Spalten) \d+-\d+\)$")
DATE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})")
EXPORT_NAME_RE = re.compile(r"(Rohdaten|Raw data)", re.I)


class ExportError(Exception):
    pass


def attr_template(lang, n):
    return ("vATTR{}", "Attribute {}", "Attribut {}")[LANG_INDEX[lang]].format(n)


def page_template(lang, n):
    return ("vPAGETIME{}", "Duration for Page {} (in s)", "Dauer für Seite {} (in s)")[LANG_INDEX[lang]].format(n)


def sniff_delimiter(first_line):
    """The delimiter that splits the header line into the most fields."""
    best, width = ",", 0
    for d in (",", ";", "\t"):
        try:
            n = len(next(csv.reader([first_line], delimiter=d)))
        except (csv.Error, StopIteration):
            continue
        if n > width:
            best, width = d, n
    return best


def read_header_line(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        # the header has no embedded line breaks
        return f.readline().rstrip("\r\n")


class Export:
    """One LamaPoll export file, columns classified, rows as lists of strings."""

    def __init__(self, path, header_only=False):
        self.path = Path(path)
        first = read_header_line(self.path)
        self.delimiter = sniff_delimiter(first)
        with open(self.path, encoding="utf-8-sig", newline="") as f:
            reader = csv.reader(f, delimiter=self.delimiter)
            self.header = next(reader)
            self.rows = [] if header_only else list(reader)
        self._classify()
        for i, row in enumerate(self.rows, start=2):
            if len(row) != len(self.header):
                raise ExportError(f"{self.path.name}: line {i} has {len(row)} fields, "
                                  f"header has {len(self.header)}")

    # -- classification ------------------------------------------------------
    def _classify(self):
        h = self.header
        if h and h[0] == "vID":
            self.kind, self.lang = "codes", "codes"
        elif any(c.startswith("Question 1 - ") for c in h):
            self.kind, self.lang = "labels", "en"
        elif any(c.startswith("Frage 1 - ") for c in h):
            self.kind, self.lang = "labels", "de"
        else:
            raise ExportError(f"{self.path.name}: not a LamaPoll raw export (no vID / Question 1 / Frage 1)")
        li = LANG_INDEX[self.lang]
        names = {v[li]: role for role, v in META.items()}
        self.meta, self.attrs, self.pages, self.questions, self.unknown = {}, [], [], [], []
        for i, col in enumerate(h):
            if col in names and names[col] not in self.meta:
                self.meta[names[col]] = i
            elif (m := ATTR_RE.match(col)):
                self.attrs.append((int(m.group(1)), i))
            elif (m := PAGE_RE.match(col)):
                self.pages.append((int(next(g for g in m.groups() if g)), i))
            elif self.kind == "codes" and CODE_VAR_RE.match(col):
                self.questions.append((i, col))
            elif self.kind == "labels" and LABEL_Q_RE.match(col):
                self.questions.append((i, col))
            else:
                self.unknown.append((i, col))
        self.attrs.sort()
        self.pages.sort()
        if "id" not in self.meta:
            raise ExportError(f"{self.path.name}: no ID column")

    # -- convenience -----------------------------------------------------------
    @property
    def date(self):
        m = DATE_RE.match(self.path.name)
        return m.group(1) if m else None

    @property
    def question_names(self):
        return [c for _, c in self.questions]

    def fingerprint(self):
        """Hash of the question columns and metadata roles; ignores the number of
        attribute and page-time columns."""
        if self.kind == "codes":
            keys = self.question_names
        else:
            keys = [label_key(c, self.lang) for c in self.question_names]
        text = "\n".join(keys) + "\n#" + ",".join(sorted(self.meta))
        return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]

    def value(self, row, role):
        i = self.meta.get(role)
        return row[i] if i is not None else None


def label_key(header, lang=None):
    """Language-neutral key of a label-export question header:
    'Frage 5 - Eingabe für Other' -> '5|input:other'."""
    m = LABEL_Q_RE.match(header)
    if not m:
        return normalise.norm(header)
    n, rest = m.group(2), m.group(3)
    rest = MATRIX_SUFFIX_RE.sub("", rest)
    for prefix in INPUT_PREFIX.values():
        if rest.startswith(prefix):
            return f"{n}|input:{normalise.norm(rest[len(prefix):])}"
    return f"{n}|{normalise.norm(rest)}"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def is_export_name(name):
    return bool(DATE_RE.match(name) and EXPORT_NAME_RE.search(name) and name.lower().endswith(".csv"))
