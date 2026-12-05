# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Parse LamaPoll's codebook PDF ("Übersicht der Fragen-Kodierungen").

`pdftotext -raw` interleaves the table columns when a cell wraps, so this
parser uses word boxes (`pdftotext -bbox`) instead. The table has fixed
columns on every page: question (x < 190), type, variables, details and
coding (x >= 420). Each column is read as one continuous text stream across
pages; questions are parsed from the left stream and codings from the right
stream, keyed by variable name.
"""

import html
import re
import subprocess

COLUMNS = (("question", 0, 190), ("type", 190, 290), ("vars", 290, 360),
           ("details", 360, 420), ("coding", 420, 10_000))
TYPES = {"Einfach-Auswahl": "single", "Mehrfach-Auswahl": "multi", "Eingabe-Frage": "text",
         "Matrix-Frage": "matrix", "DropDown-Liste": "dropdown"}
WORD_RE = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="[\d.]+" yMax="[\d.]+">([^<]*)</word>')
QUESTION_RE = re.compile(
    r'Frage (\d+) "(.*?)" \((' + "|".join(TYPES) + r')\)((?: Pflichtfrage| bedingt sichtbar)*)')
VAR_START_RE = re.compile(r'(?:(?<=\s)|^)(V\d+(?:\.\d+)?|C\d+) ?=(?= )')
OPTION_RE = re.compile(r'(\d+) = "(.*?)"(?= = \d+ = "|\s*$)')


class PdfError(Exception):
    pass


def words_from_pdf(path):
    try:
        out = subprocess.run(["pdftotext", "-bbox", str(path), "-"], check=True,
                             capture_output=True, text=True).stdout
    except FileNotFoundError as exc:
        raise PdfError("pdftotext not found (apt install poppler-utils)") from exc
    pages = out.split("<page ")[1:]
    return [[(float(x), float(y), html.unescape(w)) for x, y, w in WORD_RE.findall(p)] for p in pages]


def column_streams(pages):
    """One text per table column, read top to bottom across all pages."""
    streams = {}
    for name, lo, hi in COLUMNS:
        parts, last_y, last_word = [], None, ""
        for words in pages:
            col = sorted((w for w in words if lo <= w[0] < hi), key=lambda w: (round(w[1], 0), w[0]))
            last_y = None
            for x, y, w in col:
                new_line = last_y is None or abs(y - last_y) > 2
                if parts and new_line and len(last_word) > 1 and last_word[-1] == "-" and last_word[-2].isalnum():
                    parts[-1] += w  # hyphenated line wrap: "Einfach-" + "Auswahl"
                else:
                    parts.append(w)
                last_y, last_word = y, w
        streams[name] = " ".join(parts)
    return streams


def parse_questions(text):
    start = text.find("Frage 1 ")
    out = {}
    for m in QUESTION_RE.finditer(text, max(start, 0)):
        n = int(m.group(1))
        flags = m.group(4)
        out[n] = {"n": n, "title_pdf": m.group(2).strip(), "type_pdf": TYPES[m.group(3)],
                  "required": "Pflichtfrage" in flags, "conditional": "bedingt sichtbar" in flags}
    return out


def parse_codings(text):
    """{var: {"kind": "options"|"text"|"row"|"columns", ...}}"""
    end = text.find("Kodierungen resetten")
    text = text[:end] if end >= 0 else text
    starts = list(VAR_START_RE.finditer(text))
    out = {}
    for i, m in enumerate(starts):
        var = m.group(1)
        seg = text[m.end():starts[i + 1].start() if i + 1 < len(starts) else len(text)].strip()
        if seg.startswith("Text ("):
            out[var] = {"kind": "text", "multiline": "mehrzeilig" in seg}
        elif (r := re.match(r'Zeile (\d+) "(.*)"$', seg)):
            out[var] = {"kind": "row", "row": int(r.group(1)), "label": r.group(2).strip()}
        elif (c := re.match(r'([\d,]+) \(Block', seg)):
            out[var] = {"kind": "columns", "codes": [int(x) for x in c.group(1).split(",")]}
        else:
            options = {int(code): label.strip() for code, label in OPTION_RE.findall(seg)}
            if not options:
                raise PdfError(f"cannot parse the coding of {var}: {seg[:60]!r}")
            if sorted(options) != list(range(1, len(options) + 1)):
                raise PdfError(f"codes of {var} are not 1..{len(options)}: {sorted(options)}")
            if seg.count('= "') != len(options):
                raise PdfError(f"{var}: {seg.count('= \"')} labels but {len(options)} parsed options")
            out[var] = {"kind": "options", "options": options}
    return out


def parse(path):
    streams = column_streams(words_from_pdf(path))
    questions = parse_questions(streams["question"])
    codings = parse_codings(streams["coding"])
    if not questions:
        raise PdfError(f"{path}: no questions found")
    return questions, codings
