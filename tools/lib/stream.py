# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Common helpers for pipeline tools: input stream, privacy guard, output files, exit codes."""

import sys
from pathlib import Path

from . import jsonl, paths
from .codebook import Codebook, CodebookError

EXIT_DATA, EXIT_USAGE, EXIT_PRIVACY = 1, 2, 3


def die(msg, code):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(code)


def open_stream(path):
    path = paths.resolve_input(path)
    try:
        fp = jsonl.open_input(path)
    except FileNotFoundError:
        die(f"input not found: {path}", EXIT_DATA)
    return jsonl.Stream(fp)


def load_codebook(path=None, header=None):
    """Load the codebook and refuse a stream built with another codebook version: its records may hold
    slugs that the current codebook no longer knows, and filters would silently match nothing."""
    cb = Codebook.load(path)
    if header and header.get("codebook") and cb.version.get("hash") and header["codebook"] != cb.version["hash"]:
        die(f"this stream was built with codebook {header['codebook']}, the current codebook is "
            f"{cb.version['hash']}. Re-run tools/transform.py for snapshot {header.get('snapshot')}.", EXIT_DATA)
    return cb


def check_output_path(path):
    """Record files may only be written under data/derived/ (personal data stays out of git).

    Resolves 'latest' first and returns the path to write to; never creates a directory called 'latest'."""
    path = paths.resolve(path)
    if not paths.is_under(path, paths.DERIVED):
        die(f"records may only be written under {paths.DERIVED} (got {path})", EXIT_PRIVACY)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    return path


def guard_terminal():
    """True when stdout is an interactive terminal."""
    return sys.stdout.isatty()


def usage_errors(fn):
    def wrapped(*a, **k):
        try:
            return fn(*a, **k)
        except CodebookError as exc:
            die(str(exc), EXIT_USAGE)
        except BrokenPipeError:
            sys.exit(0)
    return wrapped
