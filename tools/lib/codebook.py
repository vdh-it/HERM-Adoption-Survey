# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Load codebook/codebook.jsonl and resolve variable names and values.

Variables can be named as q11, Q11, V23, bp:2.1; sub-variables as
q12.central_it or V24.C1; "Other" texts as q5_other or V5.1.
Values resolve in this order: slug -> #code -> normalised full label ->
alias -> unique label prefix (only with prefix=True).
"""

import json
import re

from . import normalise, paths, readers


class CodebookError(Exception):
    """Unknown or ambiguous name or value (usage error, exit code 2)."""


class Codebook:
    def __init__(self, records, path=None):
        self.path = path
        self.questions, self.order = {}, []
        self.sets, self.presets, self.metas = {}, {}, {}
        self.missing_codes, self.version = {}, {}
        for r in records:
            kind = r.get("kind")
            if kind == "question":
                self.questions[r["id"]] = r
                self.order.append(r["id"])
            elif kind == "set":
                self.sets[r["name"]] = r
            elif kind == "preset":
                self.presets[r["name"]] = r
            elif kind == "meta":
                self.metas[r["role"]] = r
            elif kind == "missing_codes":
                self.missing_codes = {int(k): v for k, v in r["codes"].items()}
            elif kind == "version":
                self.version = r
        self._index()

    @classmethod
    def load(cls, path=None):
        path = path or paths.CODEBOOK
        try:
            with open(path, encoding="utf-8") as f:
                records = [json.loads(line) for line in f if line.strip()]
        except FileNotFoundError:
            raise SystemExit(f"error: codebook not found: {path} (run tools/build_codebook.py)")
        return cls(records, path)

    # -- indexes ---------------------------------------------------------------
    def _index(self):
        self.by_var, self.by_label_key, self.by_bp = {}, {}, {}
        self.field_index = {}  # canonical field -> (qid, role)
        for qid in self.order:
            q = self.questions[qid]
            for col in q["columns"]:
                self.by_var[col["var"]] = (qid, col)
                self.by_label_key[readers.label_key(col["header_en"])] = (qid, col)
            if q.get("bp"):
                self.by_bp.setdefault(q["bp"], []).append(qid)
            self.field_index[qid] = (qid, "value")
            if any(c["role"] == "other_text" for c in q["columns"]):
                self.field_index[qid + "_other"] = (qid, "other_text")

    @property
    def fields(self):
        """Canonical top-level answer fields in questionnaire order."""
        return list(self.field_index)

    @property
    def expected_vars(self):
        return [c["var"] for qid in self.order for c in self.questions[qid]["columns"]]

    @property
    def expected_label_keys(self):
        return [readers.label_key(c["header_en"]) for qid in self.order for c in self.questions[qid]["columns"]]

    def matches(self, export):
        if export.kind == "codes":
            return export.question_names == self.expected_vars
        return [readers.label_key(c) for c in export.question_names] == self.expected_label_keys

    def mismatch_summary(self, export):
        have = export.question_names if export.kind == "codes" else [readers.label_key(c) for c in export.question_names]
        want = self.expected_vars if export.kind == "codes" else self.expected_label_keys
        missing = [w for w in want if w not in set(have)]
        extra = [h for h in have if h not in set(want)]
        return {"columns_in_export": len(have), "columns_in_codebook": len(want),
                "missing": missing[:10], "extra": extra[:10], "n_missing": len(missing), "n_extra": len(extra)}

    # -- question and field lookup ----------------------------------------------
    def question(self, name):
        qid = self.resolve_question(name)
        return self.questions[qid]

    def resolve_question(self, name):
        text = name.strip()
        low = text.lower()
        if low.startswith("bp:"):
            hits = self.by_bp.get(text[3:], [])
            if len(hits) == 1:
                return hits[0]
            if not hits:
                raise CodebookError(f"unknown Blueprint number: {text}")
            raise CodebookError(f"{text} is ambiguous: {', '.join(hits)}")
        if re.fullmatch(r"q\d+", low) and low in self.questions:
            return low
        if text in self.by_var:
            return self.by_var[text][0]
        raise CodebookError(f"unknown question: {name}")

    def resolve_field(self, name):
        """Canonical path for any variable name: 'q12.central_it', 'q5_other', '_meta.channels'."""
        text = name.strip()
        if text.startswith("_meta."):
            return text
        if text.startswith("meta:"):
            return "_meta." + text[5:]
        if text.lower().startswith("bp:"):
            return self.resolve_question(text)  # Blueprint numbers contain a dot
        if text in self.by_var:
            qid, col = self.by_var[text]
            if col["role"] == "other_text":
                return qid + "_other"
            if col["role"] in ("item", "row"):
                return f"{qid}.{col['slug']}"
            return qid
        low = text.lower()
        if low in self.field_index:
            return low
        if "." in text:
            head, sub = text.split(".", 1)
            qid = self.resolve_question(head)
            q = self.questions[qid]
            subs = [c for c in q["columns"] if c["role"] in ("item", "row")]
            for c in subs:
                if sub == c["slug"] or sub in c.get("aliases", []):
                    return f"{qid}.{c['slug']}"
            raise CodebookError(f"unknown sub-variable {sub!r} of {qid}; valid: "
                                + ", ".join(c["slug"] for c in subs))
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", text) and not re.fullmatch(r"[qQ]\d+", text):
            return text  # derived variable (derive.py)
        return self.resolve_question(text)

    def field_question(self, field):
        if field.startswith("_meta."):
            return None
        base = field.split(".", 1)[0]
        if base in self.field_index:
            return self.questions[self.field_index[base][0]]
        return None

    def is_free_text(self, field):
        base = field.split(".", 1)[0]
        if base not in self.field_index:
            return False
        qid, role = self.field_index[base]
        q = self.questions[qid]
        return role == "other_text" or q.get("free_text", False)

    def is_pii(self, field):
        q = self.field_question(field)
        return bool(q and q.get("pii") and field.split(".", 1)[0] == q["id"])

    # -- values ------------------------------------------------------------------
    def choices(self, qid, sub=None):
        """The value domain of a question or sub-variable: list of {slug, code, label, aliases}."""
        q = self.questions[qid]
        if q["type"] in ("single", "matrix"):
            return q["options"]
        if q["type"] == "multi":
            return [c for c in q["columns"] if c["role"] == "item"]
        return []

    def resolve_value(self, qid, text, sub=None, prefix=False):
        options = self.choices(qid, sub)
        if not options:
            raise CodebookError(f"{qid} is a {self.questions[qid]['type']} question; it has no options")
        raw = text.strip()
        for o in options:
            if raw == o["slug"]:
                return o["slug"]
        if raw.startswith("#"):
            for o in options:
                if "code" in o and raw[1:] == str(o["code"]):
                    return o["slug"]
            raise CodebookError(f"{qid}: unknown code {raw}; valid: " + self._valid(options))
        key = normalise.norm(raw)
        for o in options:
            if key == normalise.norm(o["label"]):
                return o["slug"]
        for o in options:
            if raw in o.get("aliases", []):
                return o["slug"]
        if prefix:
            hits = [o for o in options if normalise.norm(o["label"]).startswith(key) and key]
            if len(hits) == 1:
                return hits[0]["slug"]
            if len(hits) > 1:
                raise CodebookError(f"{qid}: prefix {raw!r} is ambiguous: " + ", ".join(o["slug"] for o in hits))
        raise CodebookError(f"{qid}: unknown value {raw!r}; valid: " + self._valid(options))

    @staticmethod
    def _valid(options):
        return ", ".join(f"{o['slug']}" + (f" (#{o['code']})" if "code" in o else "") for o in options)

    def option(self, qid, slug):
        for o in self.choices(qid):
            if o["slug"] == slug:
                return o
        return None

    def ordinal(self, qid, slug):
        o = self.option(qid, slug)
        return o.get("ordinal") if o else None

    def label(self, qid, slug):
        o = self.option(qid, slug)
        return o["label"] if o else slug

    def code(self, qid, slug):
        o = self.option(qid, slug)
        return o.get("code") if o else None

    # -- sets --------------------------------------------------------------------
    def expand_selector(self, token):
        """'set:ea_core', 'page:6-8', 'q20-q28', 'q11', 'meta:channels' -> list of fields."""
        token = token.strip()
        if token.startswith("set:"):
            name = token[4:]
            if name not in self.sets:
                raise CodebookError(f"unknown set {name!r}; valid: {', '.join(sorted(self.sets))}")
            return [f for qid in self.sets[name]["members"] for f in self._fields_of(qid)]
        if token.startswith("page:"):
            lo, _, hi = token[5:].partition("-")
            lo, hi = int(lo), int(hi or lo)
            return [f for qid in self.order if lo <= (self.questions[qid].get("page") or 0) <= hi
                    for f in self._fields_of(qid)]
        if token.startswith("meta:"):
            return ["_meta." + token[5:]]
        m = re.fullmatch(r"[qQ](\d+)-[qQ]?(\d+)", token)
        if m:
            lo, hi = int(m.group(1)), int(m.group(2))
            return [f for qid in self.order if lo <= self.questions[qid]["n"] <= hi for f in self._fields_of(qid)]
        field = self.resolve_field(token)
        if field in self.questions:
            return self._fields_of(field)
        return [field]

    def _fields_of(self, qid):
        return [f for f, (q, _) in self.field_index.items() if q == qid]
