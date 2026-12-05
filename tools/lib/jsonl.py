# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later

"""JSONL reading and writing that survives any text content.

`json.dumps` escapes \\n, \\r and \\t. With ensure_ascii=False three line
separators stay raw (U+2028, U+2029, U+0085); `str.splitlines()` would split
on them, so the writer escapes them explicitly. Readers iterate over the file
object and never call `splitlines()`.

A pipe stream may start with a header line {"_stream": {...}} that carries
the snapshot, the codebook version, the field list and the filter chain.
"""

import json
import sys

_RAW_SEPARATORS = {" ": "\\u2028", " ": "\\u2029", "\u0085": "\\u0085"}


def dumps(obj):
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    for raw, escaped in _RAW_SEPARATORS.items():
        if raw in text:
            text = text.replace(raw, escaped)
    return text


def write(records, fp, header=None):
    if header is not None:
        fp.write(dumps({"_stream": header}) + "\n")
    n = 0
    for rec in records:
        fp.write(dumps(rec) + "\n")
        n += 1
    return n


def iter_lines(fp):
    for line in fp:  # file iteration splits on \n only
        line = line.rstrip("\n").rstrip("\r")
        if line.strip():
            yield json.loads(line)


class Stream:
    """A JSONL stream: optional `_stream` header plus records."""

    def __init__(self, fp):
        self._it = iter_lines(fp)
        self.header = {}
        self._first = None
        for obj in self._it:
            if "_stream" in obj:
                self.header = obj["_stream"]
            else:
                self._first = obj
            break

    def __iter__(self):
        if self._first is not None:
            yield self._first
            self._first = None
        for obj in self._it:
            if "_stream" in obj:
                raise ValueError("a second _stream header inside the stream")
            yield obj


def open_input(path):
    """'-' or None -> stdin, else the file (UTF-8)."""
    if path in (None, "-"):
        if sys.stdin.isatty():
            raise SystemExit("error: no input. Pass a JSONL file or pipe one in.")
        return sys.stdin
    return open(path, encoding="utf-8", newline="\n")


def read_all(path):
    with open(path, encoding="utf-8", newline="\n") as fp:
        return list(iter_lines(fp))
