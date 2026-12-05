# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Normal forms for matching LamaPoll texts and parsing LamaPoll numbers.

LamaPoll alters option texts in label exports: it removes the delimiter
character (commas in comma exports, semicolons in semicolon exports), leaves
trailing spaces and inserts non-breaking spaces. `norm()` maps the codebook
label and the exported text to the same key.
"""

import re
import unicodedata

_SPACES = re.compile(r"\s+")
_APOSTROPHES = str.maketrans({"’": "'", "‘": "'", "´": "'", "`": "'"})


def norm(text):
    """Matching key: NFC, NBSP -> space, commas and semicolons removed, whitespace collapsed, casefold."""
    if text is None:
        return ""
    text = unicodedata.normalize("NFC", str(text)).translate(_APOSTROPHES)
    text = text.replace(" ", " ").replace(" ", " ").replace(",", "").replace(";", "")
    return _SPACES.sub(" ", text).strip().casefold()


def number(value):
    """'63,4%' -> 63.4, '1043.21' -> 1043.21, '' -> None."""
    if value is None:
        return None
    text = str(value).strip().replace("%", "").replace(" ", "").replace(" ", "")
    if not text:
        return None
    if "," in text and "." not in text:
        text = text.replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return None


def hms(value):
    """' 00:12:03' or '123:04:05' -> seconds as int; '' -> None."""
    text = (value or "").strip()
    if not text:
        return None
    parts = text.split(":")
    if not all(p.isdigit() for p in parts):
        return None
    seconds = 0
    for p in parts:
        seconds = seconds * 60 + int(p)
    return seconds


_STOP = {
    "a", "an", "the", "of", "or", "and", "in", "for", "to", "with", "our", "my", "your",
    "is", "are", "at", "on", "as", "by", "e", "g", "eg", "etc", "incl", "please", "from",
    "this", "that", "these", "be", "been", "it", "its", "we", "us", "has", "have", "into",
}
_TRANSLIT = str.maketrans({"ß": "ss", "æ": "ae", "ø": "o", "œ": "oe", "ł": "l", "đ": "d", "ı": "i"})


def ascii_words(text):
    """Lower-case ASCII words of a label (accents stripped, punctuation dropped)."""
    text = unicodedata.normalize("NFKD", norm(text).translate(_TRANSLIT))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.findall(r"[a-z0-9]+", text)


def slug_words(text):
    """Significant words for slug proposals (stop words removed)."""
    words = ascii_words(text)
    significant = [w for w in words if w not in _STOP]
    return significant or words


SLUG_RE = re.compile(r"^[a-z][a-z0-9_]*$")


def is_slug(text):
    return bool(SLUG_RE.match(text or ""))
