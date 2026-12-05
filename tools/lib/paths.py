# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Repository paths and the `latest` snapshot pointer.

`latest` is a word the tools understand, not a directory: data/derived/latest.txt holds the name of the
newest snapshot (decided 2026-12-05: a plain file, not a symbolic link, because symbolic links need extra
rights on Windows, are skipped or copied by sync services and archives, and are followed differently by
agents and editors). Every tool resolves `latest` through resolve()/resolve_input(); in a shell use
`data/derived/$(cat data/derived/latest.txt)`.
"""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("HERM_DATA_DIR", ROOT / "data"))
DERIVED = Path(os.environ.get("HERM_DERIVED_DIR", DATA / "derived"))
CODEBOOK_DIR = Path(os.environ.get("HERM_CODEBOOK_DIR", ROOT / "codebook"))
CODEBOOK = CODEBOOK_DIR / "codebook.jsonl"
OVERRIDES = CODEBOOK_DIR / "overrides.toml"
EXPORT_CODES_DOC = ROOT / "LamaPoll_ExportCodes.md"
CODEBOOK_PDF = ROOT / "LamaPoll_Codebook.pdf"
BLUEPRINT = ROOT / "Blueprint.md"
SALT = Path(os.environ.get("HERM_SALT_FILE", DATA / ".inst_salt"))


LATEST = "latest"
POINTER = "latest.txt"
DEFAULT_RECORDS = "responses.jsonl"


def read_pointer(base):
    """The snapshot directory named in BASE/latest.txt; refuses anything but one existing directory name."""
    pointer = Path(base) / POINTER
    name = pointer.read_text(encoding="utf-8").strip()  # strip() also removes a Windows line end
    if not name or name in (".", "..", LATEST) or any(c in name for c in "/\\:"):
        raise SystemExit(f"error: {pointer} must hold one snapshot name, got {name!r}")
    target = Path(base) / name
    if not target.is_dir():
        raise SystemExit(f"error: {pointer} names snapshot {name}, but {target} does not exist; "
                         "re-run tools/transform.py")
    return target


def write_pointer(base, snapshot):
    """Point BASE/latest.txt to SNAPSHOT; atomic, so a reader never sees a half-written file."""
    tmp = Path(base) / (POINTER + ".tmp")
    tmp.write_text(snapshot + "\n", encoding="utf-8")
    os.replace(tmp, Path(base) / POINTER)


def latest_snapshot_dir():
    if not (DERIVED / POINTER).exists():
        raise SystemExit("error: no snapshot yet; run tools/transform.py first "
                         f"({DERIVED / POINTER} is missing)")
    return read_pointer(DERIVED)


def _same_dir(a, b):
    try:
        return Path(a).resolve() == Path(b).resolve()
    except OSError:
        return False


def resolve(path):
    """Resolve 'latest' as a path component to the snapshot named in latest.txt.

    'latest'                               -> data/derived/2026-12-03
    'latest/fig/x.svg'                     -> data/derived/2026-12-03/fig/x.svg
    'data/derived/latest/responses.jsonl'  -> data/derived/2026-12-03/responses.jsonl
    A relative '.../data/derived/latest/...' falls back to DERIVED when run from another directory.
    A directory called 'latest' elsewhere (no latest.txt next to it, not data/derived) is left alone.
    A real directory 'latest' next to latest.txt is refused: files put there would never be read.
    """
    if path in (None, "-"):
        return path
    p = Path(path)
    if LATEST not in p.parts:
        return str(p)
    i = p.parts.index(LATEST)
    base = Path(*p.parts[:i]) if i else Path(".")
    rest = p.parts[i + 1:]
    if (base / POINTER).is_file():
        snap = read_pointer(base)
    elif i == 0 or _same_dir(base, DERIVED) or base.parts[-2:] == ("data", "derived"):
        base, snap = DERIVED, latest_snapshot_dir()
    else:
        return str(p)
    if (base / LATEST).exists():
        raise SystemExit(f"error: {base / LATEST} exists as a real directory or link next to {POINTER}; "
                         "move its files into the snapshot directory and remove it")
    return str(snap.joinpath(*rest))


def resolve_input(path):
    """resolve(), and a snapshot directory (e.g. 'latest') stands for its responses.jsonl."""
    r = resolve(path)
    if r not in (None, "-") and Path(r).is_dir():
        return str(Path(r) / DEFAULT_RECORDS)
    return r


def is_under(path, parent):
    try:
        Path(path).resolve().relative_to(Path(parent).resolve())
        return True
    except ValueError:
        return False
