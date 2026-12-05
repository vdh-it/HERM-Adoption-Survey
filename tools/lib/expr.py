# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Filter expressions (DraftToolBox.md 7.2), validated against the codebook.

  q1=preview                      single select equals slug (or #code, or full label)
  q1!=preview                     not equal (true for missing values)
  q11 in established|early        one of several options; also q11=established|early
  q21 not in #2|#3                none of several options (true for missing values)
  q8 has architect                multi select contains item; has-all / has-any a|b
  q8.cio=true                     one multi-select item as a boolean
  q12.central_it<=early           ordinal comparison in codebook order
  q13 is answered | missing | not_seen | not_submitted | no_response | empty | no_answer_option
  q13 is not not_seen
  _meta.channels has ZKI          metadata (lists, numbers, booleans, text)
  _meta.duration_s>600
  EA_ACTIVE=1                     derived variable (derive.py)

An unknown or ambiguous value raises CodebookError (exit code 2) and lists the valid options.
"""

import re

from .codebook import CodebookError

STATUSES = ("answered", "missing", "not_seen", "not_submitted", "no_response", "empty", "no_answer_option")
_EXPR = re.compile(
    r"^\s*(?P<field>[^\s=!<>]+?)\s*"
    r"(?P<op>!=|<=|>=|=|<|>|\s+(?:not\s+in|in|has-all|has-any|has|is\s+not|is)\s+)"
    r"\s*(?P<value>.*?)\s*$", re.S)


def _literal(text):
    t = text.strip()
    if t.lower() in ("true", "false"):
        return t.lower() == "true"
    if t.lower() in ("null", "none"):
        return None
    try:
        return int(t)
    except ValueError:
        pass
    try:
        return float(t)
    except ValueError:
        return t


def split_values(text):
    return [v.strip() for v in text.split("|")] if "|" in text else [text.strip()]


def get_path(rec, field):
    """Value at a dotted path: 'q12.central_it', '_meta.channels', 'q8.cio' (multi item -> bool)."""
    if field in rec:
        return rec[field]
    head, _, sub = field.partition(".")
    if head not in rec:
        return None
    val = rec[head]
    if not sub:
        return val
    if isinstance(val, dict):
        return val.get(sub)
    if isinstance(val, list):  # multi-select item
        return sub in val
    return None


class Expr:
    def __init__(self, text, cb, prefix=False):
        self.text = text
        m = _EXPR.match(text)
        if not m:
            raise CodebookError(f"cannot parse filter {text!r} (expected FIELD OP VALUE, e.g. q1=preview)")
        self.op = " ".join(m.group("op").split())
        self.field = cb.resolve_field(m.group("field"))
        raw_value = m.group("value")
        if raw_value.startswith('"') and raw_value.endswith('"') and len(raw_value) > 1:
            raw_value = raw_value[1:-1]
        self.cb = cb
        self.q = cb.field_question(self.field)
        self.base = self.field.split(".", 1)[0]
        self.sub = self.field.split(".", 1)[1] if "." in self.field and self.q else None
        if self.q and cb.is_free_text(self.field) and self.op not in ("is", "is not"):
            raise CodebookError(f"{self.field} is free text; only 'is answered/missing/<status>' is allowed")
        if self.op in ("is", "is not"):
            v = raw_value.strip()
            if v not in STATUSES:
                raise CodebookError(f"unknown status {v!r}; valid: {', '.join(STATUSES)}")
            self.values = [v]
            return
        self.values = [self._resolve(v, prefix) for v in split_values(raw_value)]
        if self.op in ("<", "<=", ">", ">="):
            if len(self.values) != 1:
                raise CodebookError(f"{text}: an ordinal comparison takes one value")
            if self.q is not None:
                rank = self._rank(self.values[0])
                if rank is None:
                    raise CodebookError(f"{text}: {self.values[0]!r} has no ordinal position "
                                        f"(set ordinal = true for {self.q['id']} in overrides.toml)")
                self.rank = rank

    # -- value resolution --------------------------------------------------------
    def _resolve(self, text, prefix):
        q = self.q
        if q is None:
            return _literal(text)
        qid, qtype = q["id"], q["type"]
        if qtype == "multi" and self.sub:
            v = _literal(text)
            if not isinstance(v, bool):
                raise CodebookError(f"{self.field} is a multi-select item; compare with true or false")
            return v
        if qtype == "multi":
            if self.op not in ("has", "has-all", "has-any", "=", "in", "!=", "not in"):
                raise CodebookError(f"{qid} is a multi select; use 'has', 'has-all' or 'has-any'")
            return self.cb.resolve_value(qid, text, prefix=prefix)
        if qtype == "matrix" and not self.sub:
            raise CodebookError(f"{qid} is a matrix; filter on a row, e.g. {qid}."
                                + next(c["slug"] for c in q["columns"] if c["role"] == "row"))
        if qtype == "text":
            raise CodebookError(f"{qid} is free text")
        return self.cb.resolve_value(qid, text, prefix=prefix)

    def _rank(self, slug):
        return self.cb.ordinal(self.q["id"], slug) if self.q else slug

    # -- evaluation --------------------------------------------------------------
    def __call__(self, rec):
        if self.op in ("is", "is not"):
            hit = self._status(rec) == self.values[0] or (
                self.values[0] == "missing" and self._value(rec) is None)
            if self.values[0] == "answered":
                hit = self._value(rec) is not None
            return hit if self.op == "is" else not hit
        val = self._value(rec)
        op = self.op
        if self.q is not None and self.q["type"] == "multi" and not self.sub:
            items = val or []
            if op in ("has", "=", "in", "has-any"):
                return any(v in items for v in self.values) if op != "has" or len(self.values) > 1 \
                    else self.values[0] in items
            if op == "has-all":
                return all(v in items for v in self.values)
            if op in ("!=", "not in"):
                return not any(v in items for v in self.values)
        if op in ("!=", "not in"):
            if isinstance(val, list):
                return not any(v in val for v in self.values)
            return val not in self.values
        if val is None:
            return False
        if op in ("=", "in", "has", "has-any"):
            if isinstance(val, list):
                return any(v in val for v in self.values)
            return val in self.values
        if op == "has-all":
            return isinstance(val, list) and all(v in val for v in self.values)
        if self.q is not None:
            r = self._rank(val)
            if r is None:
                return False
            a, b = r, self.rank
        else:
            a, b = val, self.values[0]
            if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
                a, b = str(a), str(b)
        return {"<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[op]

    def _value(self, rec):
        if self.q is not None and self.q["type"] == "multi" and self.sub:
            items = rec.get(self.base)
            return None if items is None and rec.get("_status", {}).get(self.base) == "not_seen" else \
                (self.sub in (items or []))
        return get_path(rec, self.field)

    def _status(self, rec):
        st = rec.get("_status", {})
        if self.q is None:
            return "answered" if get_path(rec, self.field) is not None else "missing"
        return st.get(self.q["id"], "answered" if self._value(rec) is not None else "missing")

    def __repr__(self):
        return self.text


def compile_all(texts, cb, prefix=False):
    return [Expr(t, cb, prefix=prefix) for t in texts]
