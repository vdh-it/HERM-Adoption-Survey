# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Turn one export row into the canonical record (DraftToolBox.md 5.3, 5.4).

Answer values are identical for label and code exports (D1). Only `_status`
is more precise with a code export:

  status           code export                                   label export
  not_seen         -2; text: page not shown                      page not shown (no time, not abandoned)
  not_submitted    on the abandoned page of an incomplete response
  no_response      -1 on a submitted page                         empty on a submitted page
  empty            -3 / -4 on a submitted page                    (folded into no_response)
  no_answer_option -5                                             –

A multi select or matrix with nothing ticked/answered is null; `_status` says why.
"""

import hashlib
import re
from collections import Counter

from . import normalise

MISSING = {"-1", "-2", "-3", "-4", "-5"}


class Unmatched(Exception):
    pass


class Converter:
    def __init__(self, codebook, export, snapshot, salt=b"", keep_raw=False, strict=True):
        self.cb, self.ex, self.snapshot = codebook, export, snapshot
        self.salt, self.keep_raw, self.strict = salt, keep_raw, strict
        self.unmatched = Counter()          # (field, normalised text) -> n, choice columns only
        self.unknown_attrs = Counter()
        self.kind = export.kind
        if not codebook.matches(export):
            raise Unmatched(f"{export.path.name} does not match the codebook: {codebook.mismatch_summary(export)}")
        # column index per codebook column, by position (checked by matches())
        self.col_index = {}
        cols = [c for qid in codebook.order for c in codebook.questions[qid]["columns"]]
        for (i, _), c in zip(export.questions, cols):
            self.col_index[c["var"]] = i
        self.n_pages = len(export.pages)
        self.inst_qid = next((qid for qid in codebook.order
                              if normalise.norm(codebook.questions[qid]["title"]) == "institution name"), None)
        self.label_maps = {}
        for qid in codebook.order:
            q = codebook.questions[qid]
            if q.get("options"):
                self.label_maps[qid] = {normalise.norm(o["label"]): o["slug"] for o in q["options"]}
                self.label_maps[qid + "#code"] = {str(o["code"]): o["slug"] for o in q["options"]}

    # -- metadata -------------------------------------------------------------------
    def meta(self, row):
        ex = self.ex
        v = lambda role: ex.value(row, role)  # noqa: E731
        pages = [int(normalise.number(row[i]) or 0) for _, i in ex.pages]
        completed = (v("completed") or "").strip() == "1"
        visited = [k + 1 for k, t in enumerate(pages) if t > 0]
        last = visited[-1] if visited else 0
        abandoned = last + 1 if (not completed and last < len(pages)) else None
        country, countries, channels, wave, phase, other = None, [], [], None, None, []
        for _, i in ex.attrs:
            a = (row[i] or "").strip()
            if not a or a in MISSING:
                continue
            if a.startswith("Country_"):
                country = a[len("Country_"):]
                countries.append(country)  # every link country: "country" keeps only the last one
            elif a.startswith("Distribution_"):
                channels.append(a[len("Distribution_"):])
            elif a in ("main", "reminder"):
                wave = a
            elif re.fullmatch(r"Phase_\d+", a):
                phase = int(a[len("Phase_"):])  # field phase marker of the link (Distribution.md rule 8)
            else:
                other.append(a)
                self.unknown_attrs[re.sub(r"_.*", "_*", a)] += 1
        meta = {
            "completed": completed,
            "terminated": (v("finished") or "").strip() == "1",
            "response_rate": normalise.number(v("rate")),
            "response_time_s": normalise.number(v("duration")),
            "duration_s": sum(pages),
            "pages_s": pages,
            "last_page": last,
            "abandoned_page": abandoned,
            "start": (v("start") or "").strip() or None,
            "end": (v("end") or "").strip() or None,
            "date": (v("date") or "").strip() or None,
            "language": (v("language") or "").strip() or None,
            "device": (v("device") or "").strip() or None,
            "runtime_s": normalise.hms(v("runtime")),
            "country": country,
            "countries": countries,
            "channels": channels,
            "wave": wave,
            "phase": phase,
            "attributes_other": other,
        }
        return meta

    def page_state(self, q, meta):
        p = q.get("page")
        if not p or p > len(meta["pages_s"]):
            return "unknown"
        if meta["pages_s"][p - 1] > 0:
            return "submitted"
        if meta["abandoned_page"] == p:
            return "abandoned"
        return "unseen"

    # -- one question -----------------------------------------------------------------
    def _single(self, qid, raw, field):
        if self.kind == "codes":
            if raw in MISSING or raw == "":
                return None
            slug = self.label_maps[qid + "#code"].get(raw.strip())
        else:
            if not raw.strip():
                return None
            slug = self.label_maps[qid].get(normalise.norm(raw))
        if slug is None:
            self._unmatch(field, raw)
        return slug

    def _unmatch(self, field, raw):
        key = (field, normalise.norm(raw))
        self.unmatched[key] += 1
        if self.strict:
            raise Unmatched(f"{field}: value not in the codebook (normalised: {key[1][:60]!r}); "
                            "use --lenient to collect such values in unmatched.json")

    def question(self, q, row, meta):
        qid, kind = q["id"], self.kind
        cols = q["columns"]
        raw = {c["var"]: row[self.col_index[c["var"]]] for c in cols}
        out, codes = {}, []
        value = None
        if q["type"] == "single":
            c = cols[0]
            r = raw[c["var"]]
            codes.append(r.strip())
            value = self._single(qid, r, qid)
        elif q["type"] == "multi":
            ticked = []
            for c in (c for c in cols if c["role"] == "item"):
                r = raw[c["var"]].strip()
                codes.append(r)
                if kind == "codes":
                    if r == "1":
                        ticked.append(c["slug"])
                    elif r not in MISSING and r != "":
                        self._unmatch(f"{qid}.{c['slug']}", r)
                elif r:
                    if normalise.norm(r) == normalise.norm(c["label"]):
                        ticked.append(c["slug"])
                    else:
                        self._unmatch(f"{qid}.{c['slug']}", r)
            value = ticked or None
        elif q["type"] == "matrix":
            cells = {}
            for c in (c for c in cols if c["role"] == "row"):
                r = raw[c["var"]]
                codes.append(r.strip())
                cells[c["slug"]] = self._single(qid, r, f"{qid}.{c['slug']}")
            value = cells if any(v is not None for v in cells.values()) else None
        else:  # text
            r = raw[cols[0]["var"]]
            codes.append(r.strip())
            value = None if (r.strip() == "" or (kind == "codes" and r.strip() in MISSING)) else r
        out[qid] = value
        for c in (c for c in cols if c["role"] == "other_text"):
            r = raw[c["var"]]
            out[qid + "_other"] = None if (r.strip() == "" or (kind == "codes" and r.strip() in MISSING)) else r
        status = None if value is not None else self.status(q, codes, meta)
        return out, status, raw

    def status(self, q, codes, meta):
        state = self.page_state(q, meta)
        if self.kind == "codes":
            if codes and all(c == "-2" for c in codes):
                return "not_seen"
            if "-5" in codes:
                return "no_answer_option"
            if state == "abandoned":
                return "not_submitted"
            if q["type"] == "text" or all(c in ("-3", "-4") for c in codes):
                return {"submitted": "empty", "unseen": "not_seen"}.get(state, "empty")
            return "no_response"
        return {"submitted": "no_response", "abandoned": "not_submitted",
                "unseen": "not_seen"}.get(state, "no_response")

    # -- one row ----------------------------------------------------------------------
    def convert(self, row):
        rid = self.ex.value(row, "id").strip()
        meta = self.meta(row)
        rec = {"rid": rid, "snapshot": self.snapshot, "source_kind": self.kind}
        statuses, raws = {}, {}
        restricted = {"rid": rid}
        for role in ("email", "name", "nr", "os", "browser", "referrer"):
            val = self.ex.value(row, role)
            restricted[role] = None if val is None or val.strip() in ("",) or val.strip() in MISSING else val
        for qid in self.cb.order:
            q = self.cb.questions[qid]
            values, status, raw = self.question(q, row, meta)
            if q.get("pii"):
                restricted.update(values)
                if status:
                    restricted.setdefault("_status", {})[qid] = status
            else:
                rec.update(values)
                if status:
                    statuses[qid] = status
            if self.keep_raw and not q.get("pii"):
                raws.update(raw)
        meta["inst_key"] = self.inst_key(restricted.get(self.inst_qid) if self.inst_qid else None)
        rec["_meta"] = meta
        rec["_status"] = statuses
        if self.keep_raw:
            rec["_raw"] = raws
        return rec, restricted

    def inst_key(self, name):
        if not name or not str(name).strip():
            return None
        key = normalise.norm(name)
        return hashlib.sha256(self.salt + key.encode("utf-8")).hexdigest()[:16]
