#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Build codebook/codebook.jsonl and codebook/codebook.md (DraftToolBox.md section 6).

Sources:
  1. LamaPoll_Codebook.pdf: types, flags, codes and labels of single selects, matrix rows
  2. export headers: code export + English and German label export (column mapping, titles,
     multi-select items)
  3. choice codes only: page inference from the code export; matrix column labels and a
     cross-check of single-select codes by joining a code and a label export on the response ID.
     Values of text variables are never read; for text fields only "empty or not" is used.
  4. codebook/overrides.toml (hand-maintained): slugs, short names, Blueprint numbers, pages,
     matrix column labels, sets, presets.

Usage:
  tools/build_codebook.py                       rebuild, print the mismatch report
  tools/build_codebook.py --propose-slugs       write rule-based proposals to overrides.toml
  tools/build_codebook.py --check               rebuild in memory, exit 1 if the files would change
  tools/build_codebook.py --show q11            one question, readable
  tools/build_codebook.py --search HERM         find questions by title, option or variable
"""

import argparse
import hashlib
import json
import re
import sys
import tomllib
from collections import Counter, OrderedDict, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import normalise, paths, pdfcodebook, readers, selection  # noqa: E402
from lib.codebook import Codebook  # noqa: E402
from lib.jsonl import dumps  # noqa: E402

STANDARD_SLUGS = (  # (normalised label prefix, slug)
    ("don't know", "dk"),
    ("not applicable", "na"),
    ("none currently", "none"),
    ("none of these", "none"),
    ("other", "other"),
)
GENERIC = {  # a slug needs at least one word outside this set
    "no", "not", "yes", "less", "more", "fewer", "primarily", "just", "being", "had", "was", "very",
    "only", "all", "some", "new", "using", "previously", "active", "central", "improved", "insufficient",
    "lack", "herm", "participating", "structuring", "better", "good", "strong", "concrete", "used",
    "under", "appears", "does", "know", "work", "general", "limited", "receiving", "being", "ea",
    "institution", "do", "too", "available", "availability", "individual", "national", "am",
}
MISSING_RE = re.compile(r"(no response|not seen|empty number input|empty text input|'no answer' option)\D*?(-?\d+)", re.I)
MISSING_NAMES = {"no response": "no_response", "not seen": "not_seen", "empty number input": "empty_number",
                 "empty text input": "empty_text", "'no answer' option": "no_answer_option"}
DEFAULT_SETS = {  # name: (Blueprint section, description)
    "consent": ("0", "Consent and routing (0.x)"),
    "profile": ("1", "Institution and respondent profile (1.x)"),
    "ea_core": ("2", "EA status and practice (2.x)"),
    "herm_status": ("3", "HERM awareness and adoption status (3.x)"),
    "herm_usage": ("4", "HERM usage, for adopters (4.x)"),
    "barriers": ("5", "Barriers and future consideration (5.x)"),
    "support": ("6", "Open questions and support needs (6.x)"),
    "community": ("7", "Community exchange (7.x)"),
    "follow_up": ("8", "Contact and naming permission (8.x)"),
    "feedback": ("9", "Feedback (9.x)"),
}


DEFAULT_FLAGS = {  # proposals written to overrides.toml; reviewed there
    "q2": {"pii": True}, "q46": {"pii": True},
    "q6": {"ordinal": True}, "q7": {"ordinal": True}, "q10": {"ordinal": True}, "q11": {"ordinal": True},
    "q12": {"ordinal": True}, "q13": {"ordinal": True}, "q20": {"ordinal": True}, "q22": {"ordinal": True},
    "q24": {"ordinal": True}, "q37": {"ordinal": True},
}
HERM_SECTION4 = "#2|#3|#4|#5"  # q21: evaluated, pilot, active, embedded
DEFAULT_PRESETS = {
    "analysis": {"description": "Participants only: Preview and Leave excluded (Blueprint data rule 13)",
                 "filters": ["q1=#3"]},
    "completed": {"description": "Completed responses (any q1)", "filters": ["_meta.completed=true"]},
    "incomplete": {"description": "Not completed (any q1)", "filters": ["_meta.completed=false"]},
    "participants_completed": {"description": "Participants who completed",
                               "filters": ["q1=#3", "_meta.completed=true"]},
    "breakoffs": {"description": "Participants who did not complete",
                  "filters": ["q1=#3", "_meta.completed=false"]},
    "previews": {"description": "Preview responses (q1 = Preview)", "filters": ["q1=#2"]},
    "leavers": {"description": "Leave responses (q1 = Leave)", "filters": ["q1=#1"]},
    "heavy_users": {"description": "Completed participants, EA operational and HERM Section 4 (Duration.md)",
                    "filters": ["q1=#3", "_meta.completed=true", "q11 in #1|#2", "q21 in " + HERM_SECTION4]},
    "short_path": {"description": "Completed participants, no EA practice / don't know and HERM not in use "
                                  "(Duration.md)",
                   "filters": ["q1=#3", "_meta.completed=true", "q11 in #4|#5", "q21 not in " + HERM_SECTION4]},
}


DIAGNOSTIC_KEYS = {"page_fit", "page_ties", "page_candidates", "page_rule"}


class Report:
    def __init__(self):
        self.lines = []
        self.errors = 0

    def add(self, level, text):
        self.lines.append((level, text))
        if level == "error":
            self.errors += 1

    def render(self):
        if not self.lines:
            return "Mismatch report: no findings.\n"
        out = [f"Mismatch report: {self.errors} error(s), {len(self.lines) - self.errors} note(s)."]
        out += [f"  [{level}] {text}" for level, text in self.lines]
        return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# sources
# ---------------------------------------------------------------------------

def load_overrides(path):
    if not path.exists():
        return {}
    with open(path, "rb") as f:
        return tomllib.load(f)


def missing_codes(doc_path):
    codes = {}
    if doc_path.exists():
        for m in MISSING_RE.finditer(doc_path.read_text(encoding="utf-8")):
            codes[str(int(m.group(2)))] = MISSING_NAMES[m.group(1).lower()]
    return codes or {"-1": "no_response", "-2": "not_seen", "-3": "empty_number",
                     "-4": "empty_text", "-5": "no_answer_option"}


def blueprint_numbers(path):
    """{normalised title: bp number} from '## 2.1 Title' and '### Title' (under 2.4) headings."""
    out, current = {}, None
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        if (m := re.match(r"^## (\d+\.\d+) (.+?)\s*$", line)):
            current = m.group(1)
            out.setdefault(normalise.norm(m.group(2)), current)
        elif (m := re.match(r"^### (.+?)\s*$", line)) and current:
            out.setdefault(normalise.norm(m.group(1)), current)
        elif line.startswith("## "):
            current = None
    return out


def german_header(header_en):
    h = re.sub(r"^Question (\d+) - ", r"Frage \1 - ", header_en)
    h = h.replace(" - Input for ", " - Eingabe für ")
    return re.sub(r" / \(Columns (\d+-\d+)\)$", r" / (Spalten \1)", h)


def common_title(rests):
    """Longest prefix P (ending before ' - ') shared by all rests as 'P - …'."""
    first = rests[0]
    best = None
    for m in re.finditer(r" - ", first):
        p = first[:m.start()]
        if all(r.startswith(p + " - ") for r in rests):
            best = p
    return best


# ---------------------------------------------------------------------------
# structure from headers
# ---------------------------------------------------------------------------

def structure(code_exp, label_en, label_de, pdf_q, pdf_c, report):
    cq, lq = code_exp.question_names, label_en.question_names
    if len(cq) != len(lq):
        raise SystemExit(f"error: code export has {len(cq)} question columns, label export {len(lq)}")
    dq = label_de.question_names if label_de else [german_header(h) for h in lq]
    if len(dq) != len(lq):
        raise SystemExit("error: German label export has a different number of question columns")
    groups = OrderedDict()
    for var, hen, hde in zip(cq, lq, dq):
        m = readers.LABEL_Q_RE.match(hen)
        n = int(m.group(2))
        if readers.label_key(hen) != readers.label_key(hde):
            raise SystemExit(f"error: English and German headers disagree: {hen!r} / {hde!r}")
        base = var.split(".")[0]
        groups.setdefault(n, []).append({"var": var, "base": base, "header_en": hen, "header_de": hde,
                                         "rest": m.group(3)})
    questions = []
    for n, cols in groups.items():
        info = pdf_q.get(n)
        if info is None:
            report.add("error", f"question {n} is in the exports but not in the PDF")
            continue
        qtype = "single" if info["type_pdf"] == "dropdown" else info["type_pdf"]
        prefix_in = ("Input for ",)
        values = [c for c in cols if not c["rest"].startswith(prefix_in)]
        inputs = [c for c in cols if c["rest"].startswith(prefix_in)]
        q = {"kind": "question", "id": f"q{n}", "n": n, "type": qtype, "widget": info["type_pdf"],
             "required": info["required"], "conditional": info["conditional"]}
        columns = []
        if qtype in ("single", "text"):
            if len(values) != 1:
                report.add("error", f"q{n}: {qtype} question with {len(values)} value columns")
            title = values[0]["rest"]
            columns.append(dict(values[0], role="value" if qtype == "single" else "text"))
        else:
            rests = [readers.MATRIX_SUFFIX_RE.sub("", c["rest"]) for c in values]
            title = common_title(rests) if len(rests) > 1 else None
            if title is None:
                title = info["title_pdf"]
                report.add("error", f"q{n}: no common title in the item headers")
            for c, rest in zip(values, rests):
                label = rest[len(title) + 3:]
                if qtype == "matrix":
                    pdf_row = pdf_c.get(c["base"])
                    if pdf_row and pdf_row.get("kind") == "row":
                        if normalise.norm(pdf_row["label"]) != normalise.norm(label):
                            report.add("error", f"q{n} {c['var']}: row label differs between PDF and header")
                        label = pdf_row["label"]
                columns.append(dict(c, role="row" if qtype == "matrix" else "item", label=label.strip()))
        for c in inputs:
            columns.append(dict(c, role="other_text", label=c["rest"][len("Input for "):].strip()))
        tp = info["title_pdf"].rstrip(".").rstrip()
        if not normalise.norm(title).startswith(normalise.norm(tp)):
            report.add("error", f"q{n}: header title {title!r} does not start with PDF title {tp!r}")
        q["title"] = title.strip()
        q["header_en"] = f"Question {n} - {q['title']}"
        q["header_de"] = f"Frage {n} - {q['title']}"
        for c in columns:
            c.pop("rest", None)
            c.pop("base", None)
        q["columns"] = columns
        if qtype == "single":
            coding = pdf_c.get(columns[0]["var"])
            if not coding or coding["kind"] != "options":
                report.add("error", f"q{n}: no option codes for {columns[0]['var']} in the PDF")
                q["options"] = []
            else:
                q["options"] = [{"code": k, "label": v} for k, v in coding["options"].items()]
        elif qtype == "matrix":
            col_var = next((v for v in (columns[0]["var"].split(".")[-1],) if v.startswith("C")), None)
            coding = pdf_c.get(col_var) if col_var else None
            codes = coding["codes"] if coding and coding["kind"] == "columns" else []
            if not codes:
                report.add("error", f"q{n}: no matrix column codes in the PDF")
            q["options"] = [{"code": k, "label": None} for k in codes]
        if qtype == "text" or any(c["role"] == "other_text" for c in columns):
            pass
        pdf_text = pdf_c.get(columns[0]["var"]) if qtype == "text" else None
        q["free_text"] = qtype == "text"
        if pdf_text:
            q["multiline"] = pdf_text.get("multiline", False)
        questions.append(q)
    return questions


# ---------------------------------------------------------------------------
# ID join: matrix column labels and single-select cross-check (choice columns only)
# ---------------------------------------------------------------------------

def join_choices(questions, code_exp, label_exp, report):
    """Counter of (code, label text) per choice column, on completed responses present in both."""
    if code_exp is None or label_exp is None:
        return {}
    lid = {r[label_exp.meta["id"]]: r for r in label_exp.rows}
    ci = {v: i for i, v in code_exp.questions}
    li = {readers.label_key(h): i for i, h in label_exp.questions}
    done_c, done_l = code_exp.meta.get("completed"), label_exp.meta.get("completed")
    pairs = defaultdict(Counter)
    n = 0
    for row in code_exp.rows:
        other = lid.get(row[code_exp.meta["id"]])
        if other is None or row[done_c] != "1" or other[done_l] != "1":
            continue
        n += 1
        for q in questions:
            if q["type"] not in ("single", "matrix"):
                continue
            for c in q["columns"]:
                if c["role"] not in ("value", "row"):
                    continue
                code = row[ci[c["var"]]]
                text = other[li[readers.label_key(c["header_en"])]]
                pairs[c["var"]][(code, text)] += 1
    report.add("note", f"ID join of {code_exp.path.name} and {label_exp.path.name}: {n} completed responses in both")
    return pairs


def apply_join(questions, pairs, overrides, report):
    for q in questions:
        if q["type"] == "single":
            var = q["columns"][0]["var"]
            by_code = {str(o["code"]): o for o in q["options"]}
            by_label = {normalise.norm(o["label"]): str(o["code"]) for o in q["options"]}
            bad = changed = 0
            for (code, text), k in pairs.get(var, {}).items():
                answered_c, answered_l = bool(code) and not code.startswith("-"), bool(text.strip())
                if not answered_c and not answered_l:
                    continue
                if answered_c != answered_l:
                    changed += k  # answered in one export only: the response changed between the exports
                    continue
                o = by_code.get(code)
                if o is not None and normalise.norm(o["label"]) == normalise.norm(text):
                    continue
                if o is not None and normalise.norm(text) in by_label:
                    changed += k  # another valid option: the response changed between the exports
                else:
                    bad += k  # code or label unknown to the PDF
            if bad:
                report.add("error", f"{q['id']}: {bad} joined values match no PDF code/label pair")
            if changed:
                report.add("note", f"{q['id']}: {changed} joined values differ between the two exports "
                                   "(response changed in between)")
        elif q["type"] == "matrix":
            seen = defaultdict(Counter)  # code -> normalised label -> n
            display = {}  # normalised label -> exported spellings
            for c in q["columns"]:
                if c["role"] != "row":
                    continue
                for (code, text), k in pairs.get(c["var"], {}).items():
                    if code and not code.startswith("-") and text.strip():
                        seen[int(code)][normalise.norm(text)] += k
                        display.setdefault(normalise.norm(text), Counter())[
                            " ".join(text.replace("\u00a0", " ").split())] += k
            fixed = overrides.get(q["id"], {}).get("columns", {})
            for o in q["options"]:
                if str(o["code"]) in fixed:
                    o["label"] = fixed[str(o["code"])]
                    src = "overrides.toml"
                elif seen.get(o["code"]):
                    o["label"] = display[seen[o["code"]].most_common(1)[0][0]].most_common(1)[0][0]
                    src = "ID join"
                else:
                    o["label"] = f"Column {o['code']}"
                    src = None
                    report.add("error", f"{q['id']}: no label for matrix column {o['code']} "
                                        f"(set [{q['id']}.columns] in overrides.toml)")
                if seen.get(o["code"]) and len(seen[o["code"]]) > 1:
                    top, k = seen[o["code"]].most_common(1)[0]
                    share = k / sum(seen[o["code"]].values())
                    level = "note" if share >= 0.9 else "error"
                    top = display[top].most_common(1)[0][0]
                    report.add(level, f"{q['id']}: matrix column {o['code']}: {share:.0%} of joined cells say {top!r}"
                                      + (" (others: responses changed between the exports)" if level == "note" else ""))
                if src == "ID join" and not fixed:
                    report.add("note", f"{q['id']}: matrix column {o['code']} = {o['label']!r} (from ID join; "
                                       "confirm in overrides.toml)")
                elif fixed and seen.get(o["code"]) and normalise.norm(fixed.get(str(o["code"]), "")) != \
                        normalise.norm(seen[o["code"]].most_common(1)[0][0]):
                    report.add("error", f"{q['id']}: column {o['code']} in overrides.toml differs from the ID join")


# ---------------------------------------------------------------------------
# page inference (code export, status codes only)
# ---------------------------------------------------------------------------

def infer_pages(questions, code_exp, overrides, report):
    if code_exp is None or not code_exp.pages:
        report.add("error", "no code export with page times: pages cannot be inferred")
        return
    ci = {v: i for i, v in code_exp.questions}
    done = code_exp.meta["completed"]
    rows = code_exp.rows
    pages = [n for n, _ in code_exp.pages]
    times = []
    for r in rows:
        t = [(normalise.number(r[i]) or 0) > 0 for _, i in code_exp.pages]
        # a page is shown when it was submitted (time > 0) or when it is the abandoned page
        # of an incomplete response: the first page after the last page with a time (F11)
        if r[done] != "1":
            last = max((k for k, on in enumerate(t) if on), default=-1)
            if last + 1 < len(t):
                t[last + 1] = True
        times.append(t)
    choice = [q for q in questions if q["type"] != "text"]
    agree = {}
    for q in choice:
        vars_ = [c["var"] for c in q["columns"] if c["role"] in ("value", "item", "row")]
        seen = [any(r[ci[v]] != "-2" for v in vars_) for r in rows]
        agree[q["id"]] = [sum(s == t[p] for s, t in zip(seen, times)) / max(len(rows), 1)
                          for p in range(len(pages))]
    # monotone assignment maximising total agreement (dynamic programming)
    best = [[0.0] * len(pages) for _ in choice]
    back = [[0] * len(pages) for _ in choice]
    for k, q in enumerate(choice):
        for p in range(len(pages)):
            if k == 0:
                best[k][p] = agree[q["id"]][p]
            else:
                j = max(range(p + 1), key=lambda j: best[k - 1][j])
                best[k][p], back[k][p] = best[k - 1][j] + agree[q["id"]][p], j
    p = max(range(len(pages)), key=lambda p: best[-1][p]) if choice else 0
    for k in range(len(choice) - 1, -1, -1):
        q = choice[k]
        q["page"], q["page_fit"] = pages[p], round(agree[q["id"]][p], 3)
        ties = [pages[j] for j, a in enumerate(agree[q["id"]]) if abs(a - agree[q["id"]][p]) < 1e-9 and j != p]
        if ties:
            q["page_ties"] = ties
        p = back[k][p]
    # text questions: between the neighbouring choice pages, narrowed by "text not empty"
    by_n = {q["n"]: q for q in questions}
    for q in questions:
        if q["type"] != "text":
            continue
        prev = max((c["page"] for c in choice if c["n"] < q["n"]), default=pages[0])
        nxt = min((c["page"] for c in choice if c["n"] > q["n"]), default=pages[-1])
        cands = [p for p in pages if prev <= p <= nxt]
        if len(cands) > 1:
            # a text is saved only when its page is submitted: every non-empty text needs a time on its
            # page. Of the pages consistent with that, the latest is the most specific one.
            i = ci[q["columns"][0]["var"]]
            filled = [[(normalise.number(r[j]) or 0) > 0 for _, j in code_exp.pages]
                      for r in code_exp.rows if r[i] not in ("-4", "-2", "")]
            ok = [p for p in cands if filled and all(t[pages.index(p)] for t in filled)] or cands
            # tie-break by Blueprint section: a text question shares the page of the neighbour
            # question of its own section
            sec = (q.get("bp") or "").split(".")[0]
            prev_q = max((c for c in choice if c["n"] < q["n"]), key=lambda c: c["n"], default=None)
            next_q = min((c for c in choice if c["n"] > q["n"]), key=lambda c: c["n"], default=None)
            same_next = next_q and sec and (next_q.get("bp") or "").split(".")[0] == sec and nxt in ok
            same_prev = prev_q and sec and (prev_q.get("bp") or "").split(".")[0] == sec and prev in ok
            if same_next and not same_prev:
                q["page_rule"], ok = "section of the next question", [nxt]
            elif same_prev and not same_next:
                q["page_rule"], ok = "section of the previous question", [prev]
            elif same_prev and same_next and prev == nxt:
                ok = [prev]
            else:
                ok = ok[::-1]  # latest consistent page first
            cands = ok
        q["page"] = cands[0]
        q["page_fit"] = None
        if len(cands) > 1:
            q["page_candidates"] = cands
    for q in questions:
        conf = overrides.get(q["id"], {}).get("page")
        if conf is not None:
            if conf != q["page"]:
                report.add("note", f"{q['id']}: page {conf} from overrides.toml (inferred {q['page']})")
            q["page"], q["page_source"] = conf, "confirmed"
            q.pop("page_candidates", None)
        else:
            q["page_source"] = "inferred"
            if q.get("page_candidates"):
                report.add("note", f"{q['id']}: page ambiguous {sorted(q['page_candidates'])}, using {q['page']} "
                                   "(latest page consistent with the data; confirm in overrides.toml)")
            elif q.get("page_rule"):
                report.add("note", f"{q['id']}: page {q['page']} by {q['page_rule']} (confirm in overrides.toml)")
            elif q.get("page_ties"):
                report.add("note", f"{q['id']}: page {q['page']} ties with {q['page_ties']} (confirm in overrides.toml)")
            elif q.get("page_fit") is not None and q["page_fit"] < 0.9:
                report.add("note", f"{q['id']}: page {q['page']} fits {q["page_fit"]:.0%} of responses "
                                   "(conditional question?)")
    _ = by_n


# ---------------------------------------------------------------------------
# slugs
# ---------------------------------------------------------------------------

def standard_slug(label):
    key = normalise.norm(label)
    for prefix, slug in STANDARD_SLUGS:
        if key.startswith(prefix):
            return slug
    if key.startswith("no ea") or key == "none":
        return "none"
    return None


def numeric_slug(label):
    """'Fewer than 1,000' -> 'lt1000', '1,000–4,999' -> 'n1000_4999', '80,000 or more' -> 'n80000_plus',
    'Less than 1 year' -> 'lt1', 'More than 7 years' -> 'gt7'."""
    t = normalise.norm(label)
    if (m := re.match(r"^(?:fewer|less) than (\d+)", t)):
        return f"lt{m.group(1)}"
    if (m := re.match(r"^more than (\d+)", t)):
        return f"gt{m.group(1)}"
    if (m := re.match(r"^(\d+) or more", t)):
        return f"n{m.group(1)}_plus"
    if (m := re.match(r"^(\d+)\s*[–-]\s*(\d+)", t)):
        return f"n{m.group(1)}_{m.group(2)}"
    return None


def word_slug(label, k):
    acronym = re.search(r"\(([A-Z]{2,6})\)", label)
    if acronym:
        return acronym.group(1).lower()
    if (num := numeric_slug(label)):
        return num
    if (m := re.match(r"^(yes|no)\b", normalise.norm(label))) and "," in label[:5]:
        return m.group(1)
    text = re.sub(r"\([^)]*\)", " ", label)
    words = normalise.slug_words(text) or normalise.slug_words(label) or ["x"]
    if len(words) > 1 and words[0] == "i":
        words = words[1:]
    while k < len(words) and all(w in GENERIC for w in words[:k]):
        k += 1
    slug = "_".join(words[:k])[:32].strip("_")
    if slug[0].isdigit():
        slug = "n" + slug
    return slug


def propose(labels, country=False):
    """Slugs for a list of labels, unique within the list."""
    out = [None] * len(labels)
    for i, label in enumerate(labels):
        if country and (m := re.match(r"^([A-Z]{2}) - ", label)):
            out[i] = m.group(1).lower()
        else:
            out[i] = standard_slug(label)
    k = {i: 1 for i in range(len(labels)) if out[i] is None}
    for _ in range(8):
        for i in k:
            out[i] = word_slug(labels[i], k[i])
        counts = Counter(out)
        clash = [i for i in k if counts[out[i]] > 1]
        if not clash:
            break
        for i in clash:
            k[i] += 1
    counts = Counter(out)
    seen = Counter()
    for i, s in enumerate(out):
        if counts[s] > 1:
            seen[s] += 1
            out[i] = f"{s}_{seen[s]}"
    return out


def short_name(title, limit=40):
    if len(title) <= limit:
        return title
    cut = title[:limit].rsplit(" ", 1)[0]
    return cut.rstrip(" /-:,") + "…"


def apply_slugs(questions, overrides, report):
    proposed = 0
    for q in questions:
        ov = overrides.get(q["id"], {})
        slugs = {str(k): v for k, v in ov.get("slugs", {}).items()}
        aliases = ov.get("aliases", {})
        groups = []
        if q.get("options"):
            groups.append(([str(o["code"]) for o in q["options"]], [o["label"] for o in q["options"]], q["options"]))
        subs = [c for c in q["columns"] if c["role"] in ("item", "row")]
        if subs:
            groups.append(([c["var"] for c in subs], [c["label"] for c in subs], subs))
        for keys, labels, targets in groups:
            auto = propose(labels, country=q["n"] == 3 or "country" in normalise.norm(q["title"]))
            for key, slug, target in zip(keys, auto, targets):
                if key in slugs:
                    target["slug"] = slugs[key]
                else:
                    target["slug"] = slug
                    proposed += 1
            used = Counter(t["slug"] for t in targets)
            for t in targets:
                if used[t["slug"]] > 1:
                    report.add("error", f"{q['id']}: slug {t['slug']!r} is not unique")
                if not normalise.is_slug(t["slug"]):
                    report.add("error", f"{q['id']}: slug {t['slug']!r} is not lower-case snake_case ASCII")
                t["aliases"] = [old for old, new in aliases.items() if new == t["slug"]]
                if not t["aliases"]:
                    del t["aliases"]
        for c in q["columns"]:
            if c["role"] == "other_text":
                c["slug"] = "other_text"
        q["short"] = ov.get("short") or short_name(q["title"])
    if proposed:
        report.add("note", f"{proposed} slugs are not in overrides.toml and were proposed on the fly "
                           "(run --propose-slugs to write them for review)")


def apply_flags(questions, overrides, bp_map, report):
    for q in questions:
        ov = {**DEFAULT_FLAGS.get(q["id"], {}), **overrides.get(q["id"], {})}
        q["bp"] = ov.get("bp", bp_map.get(normalise.norm(q["title"])))
        q["pii"] = bool(ov.get("pii", False))
        if "free_text" in ov:
            q["free_text"] = bool(ov["free_text"])
        ordinal = ov.get("ordinal", False)
        q["ordinal"] = bool(ordinal)
        if ordinal and q.get("options"):
            rank = 0
            for o in q["options"]:
                if o["slug"] in ("dk", "na", "other"):
                    continue
                rank += 1
                o["ordinal"] = rank
        for o in q.get("options", []):
            if o["slug"] == "dk":
                o["dont_know"] = True
            if o["slug"] == "other":
                o["other"] = True
        if q["bp"] is None and q["type"] != "text":
            report.add("note", f"{q['id']}: no Blueprint number found by title")


def sets_and_presets(questions, overrides):
    records = []
    sets = {}
    for name, (section, desc) in DEFAULT_SETS.items():
        sets[name] = ([q["id"] for q in questions if (q.get("bp") or "").split(".")[0] == section], desc)
    for name, spec in overrides.get("sets", {}).items():
        sets[name] = (list(spec.get("members", [])), spec.get("description", ""))
    sets["free_text"] = ([q["id"] for q in questions if q["free_text"]], "Free-text questions")
    sets["pii"] = ([q["id"] for q in questions if q["pii"]], "Personal data (restricted.jsonl only)")
    for page in sorted({q["page"] for q in questions if q.get("page")}):
        sets[f"page{page}"] = ([q["id"] for q in questions if q.get("page") == page], f"Questions on page {page}")
    member_of = defaultdict(list)
    for name, (members, desc) in sets.items():
        records.append({"kind": "set", "name": name, "description": desc, "members": members})
        for m in members:
            member_of[m].append(name)
    for q in questions:
        q["sets"] = member_of.get(q["id"], [])
    for name, spec in (overrides.get("presets") or DEFAULT_PRESETS).items():
        records.append({"kind": "preset", "name": name, "description": spec.get("description", ""),
                        "filters": list(spec.get("filters", [])), "any": bool(spec.get("any", False))})
    return records


def meta_records():
    out = []
    fields = {"id": "rid", "completed": "_meta.completed", "finished": "_meta.terminated",
              "duration": "_meta.response_time_s", "rate": "_meta.response_rate",
              "language": "_meta.language", "start": "_meta.start", "end": "_meta.end",
              "device": "_meta.device", "runtime": "_meta.runtime_s", "date": "_meta.date",
              "type": "_meta.type", "anonymous": "_meta.anonymous",
              "email": "restricted", "name": "restricted", "os": "restricted", "browser": "restricted",
              "referrer": "restricted", "nr": "restricted"}
    for role, (code, en, de) in readers.META.items():
        out.append({"kind": "meta", "role": role, "code": code, "en": en, "de": de, "field": fields.get(role)})
    out.append({"kind": "meta", "role": "attribute", "code": "vATTR<N>", "en": "Attribute <N>", "de": "Attribut <N>",
                "field": "_meta.country / _meta.channels / _meta.wave",
                "parse": {"Country_": "country", "Distribution_": "channels", "main": "wave", "reminder": "wave"}})
    out.append({"kind": "meta", "role": "page_time", "code": "vPAGETIME<N>", "en": "Duration for Page <N> (in s)",
                "de": "Dauer für Seite <N> (in s)", "field": "_meta.pages_s"})
    return out


# ---------------------------------------------------------------------------
# outputs
# ---------------------------------------------------------------------------

def render_md(records):
    cb = Codebook(records)
    v = cb.version
    out = ["# Codebook: EA and HERM Adoption Survey", "",
           "Generated by `tools/build_codebook.py` from `LamaPoll_Codebook.pdf`, the export headers and "
           "`codebook/overrides.toml`. Do not edit by hand.", "",
           f"Version `{v.get('hash')}` · slugs: **{v.get('slug_status')}** · "
           f"{len(cb.order)} questions, {len(cb.expected_vars)} export columns.", "",
           "Variable IDs: `q<N>` (LamaPoll question), `V…` (code export), `bp` (Blueprint). "
           "Filters accept slug, `#code` or full label (DraftToolBox.md §7.2).", ""]
    for qid in cb.order:
        q = cb.questions[qid]
        flags = [f for f, on in (("required", q["required"]), ("conditional", q["conditional"]),
                                  ("free text", q["free_text"]), ("PII", q["pii"]), ("ordinal", q.get("ordinal")))
                 if on]
        out += [f"## {qid} · {q['title']}", "",
                f"`{qid}` · bp `{q.get('bp') or '–'}` · {q['type']} ({q['widget']}) · page {q.get('page')} "
                f"({q.get('page_source')}) · short: *{q['short']}*" + (f" · {', '.join(flags)}" if flags else ""), ""]
        if q.get("options"):
            out += ["| slug | code | label |", "| --- | ---: | --- |"]
            out += [f"| `{o['slug']}` | {o['code']} | {o['label']} |" for o in q["options"]]
            out.append("")
        subs = [c for c in q["columns"] if c["role"] in ("item", "row")]
        if subs:
            kind = "row" if q["type"] == "matrix" else "item"
            out += [f"| {kind} slug | variable | label |", "| --- | --- | --- |"]
            out += [f"| `{c['slug']}` | `{c['var']}` | {c['label']} |" for c in subs]
            out.append("")
        others = [c for c in q["columns"] if c["role"] in ("other_text",)]
        vars_ = ", ".join(f"`{c['var']}`" for c in q["columns"] if c["role"] in ("value", "text"))
        if vars_:
            out.append(f"Variable: {vars_}" + (f" · other text: `{qid}_other` (`{others[0]['var']}`)" if others else ""))
            out.append("")
        elif others:
            out += [f"Other text: `{qid}_other` (`{others[0]['var']}`)", ""]
    out += ["## Sets", "", "| set | members |", "| --- | --- |"]
    out += [f"| `{n}` | {', '.join(s['members'])} |" for n, s in cb.sets.items()]
    out += ["", "## Presets", "", "| preset | filters | description |", "| --- | --- | --- |"]
    out += [f"| `{n}` | `{' ; '.join(p['filters'])}` | {p['description']} |" for n, p in cb.presets.items()]
    out += ["", "## Missing-value codes", "", "| code | meaning |", "| ---: | --- |"]
    out += [f"| {k} | {v} |" for k, v in sorted(cb.missing_codes.items(), reverse=True)]
    return "\n".join(out) + "\n"


def toml_str(s):
    return json.dumps(s, ensure_ascii=False)


def write_proposal(questions, path, overrides):
    meta = overrides.get("meta", {})
    if meta.get("slug_status") == "frozen":
        raise SystemExit(f"error: {path} is frozen; edit it by hand (renames need an alias)")
    lines = ["# codebook/overrides.toml: hand-maintained input of tools/build_codebook.py",
             "# (DraftToolBox.md 6.5). Generated by --propose-slugs; review, then set slug_status = \"frozen\".",
             "# Keys: options by code (\"1\"), multi-select items and matrix rows by variable (\"V8\", \"V24.C1\").",
             "# A renamed slug keeps its old name in [qN.aliases]: old = \"new\".", "",
             "[meta]", 'slug_status = "proposed"', ""]
    for q in questions:
        ov = overrides.get(q["id"], {})
        lines.append(f"[{q['id']}]  # {q['title']}")
        lines.append(f"short = {toml_str(ov.get('short', q['short']))}")
        if q.get("bp"):
            lines.append(f"bp = {toml_str(q['bp'])}")
        else:
            lines.append("# bp = \"\"")
        if "page" in ov:
            lines.append(f"page = {ov['page']}")
        else:
            fit = f", fit {q['page_fit']:.0%}" if q.get("page_fit") is not None else ""
            cands = f", candidates {q['page_candidates']}" if q.get("page_candidates") else ""
            lines.append(f"# page = {q.get('page')}  (inferred{fit}{cands})")
        if ov.get("pii", q.get("pii")):
            lines.append("pii = true")
        if ov.get("ordinal", q.get("ordinal")):
            lines.append("ordinal = true")
        if q["type"] == "matrix":
            lines.append(f"[{q['id']}.columns]  # column labels, confirmed from the ID join")
            lines += [f"{toml_str(str(o['code']))} = {toml_str(o['label'])}" for o in q["options"]]
        entries = []
        for o in q.get("options", []):
            entries.append((str(o["code"]), o["slug"], o["label"]))
        for c in q["columns"]:
            if c["role"] in ("item", "row"):
                entries.append((c["var"], c["slug"], c["label"]))
        if entries:
            lines.append(f"[{q['id']}.slugs]")
            width = max(len(toml_str(k)) + 3 + len(toml_str(s)) for k, s, _ in entries)
            for k, s, label in entries:
                left = f"{toml_str(k)} = {toml_str(s)}"
                lines.append(f"{left.ljust(width)}  # {label}")
        lines.append("")
    lines += ["[sets]  # extra sets; section sets (profile, ea_core, …) come from the Blueprint numbers", ""]
    presets = overrides.get("presets") or DEFAULT_PRESETS
    lines.append("# Presets use codes (#N), so they survive slug renames.")
    for name, spec in presets.items():
        lines.append(f"[presets.{name}]")
        lines.append(f"description = {toml_str(spec.get('description', ''))}")
        lines.append("filters = [" + ", ".join(toml_str(f) for f in spec.get("filters", [])) + "]")
        if spec.get("any"):
            lines.append("any = true")
        lines.append("")
    Path(path).write_text("\n".join(lines), encoding="utf-8")


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def pick(path, kind, lang, report):
    if path:
        ex = readers.Export(path)
        if ex.kind != kind or (lang and ex.lang != lang):
            raise SystemExit(f"error: {Path(path).name} is a {ex.kind} export"
                             + (f" ({ex.lang})" if ex.kind == "labels" else "")
                             + f"; expected {kind}" + (f" ({lang})" if lang else ""))
        return ex
    try:
        c = selection.choose(selection.candidates(paths.DATA), kind=kind, lang=lang, allow_mismatch=True)
    except selection.SelectionError as exc:
        report.add("note", f"no {kind}/{lang} export found: {exc}")
        return None
    return c.export


def build(args, report):
    overrides = load_overrides(Path(args.overrides))
    code_exp = pick(args.codes, "codes", None, report)
    label_en = pick(args.labels, "labels", "en", report)
    label_de = pick(args.labels_de, "labels", "de", report)
    if code_exp is None or label_en is None:
        raise SystemExit("error: a code export and an English label export are needed (--codes, --labels)")
    if label_de is not None and [readers.label_key(h) for h in label_de.question_names] != \
            [readers.label_key(h) for h in label_en.question_names]:
        report.add("note", f"German export {label_de.path.name} has a different header; German headers are derived")
        label_de = None
    pdf_q, pdf_c = pdfcodebook.parse(args.pdf)
    questions = structure(code_exp, label_en, label_de, pdf_q, pdf_c, report)
    known = {c["var"].split(".")[0] for q in questions for c in q["columns"]} | {
        c["var"] for q in questions for c in q["columns"]}
    for var in pdf_c:
        if var.startswith("V") and var not in known:
            report.add("error", f"{var} is in the PDF but not in the code export")
    pairs = join_choices(questions, code_exp, label_en, report)
    apply_join(questions, pairs, overrides, report)
    bp_map = blueprint_numbers(paths.BLUEPRINT)
    for q in questions:
        q["bp"] = overrides.get(q["id"], {}).get("bp", bp_map.get(normalise.norm(q["title"])))
    infer_pages(questions, code_exp, overrides, report)
    apply_slugs(questions, overrides, report)
    apply_flags(questions, overrides, bp_map, report)
    for q in questions:
        for c in q["columns"]:
            c["header_de"] = c["header_de"]
    extra = sets_and_presets(questions, overrides)
    body = [*questions, *extra, *meta_records(),
            {"kind": "missing_codes", "codes": missing_codes(paths.EXPORT_CODES_DOC)}]
    # The hash identifies what records depend on (slugs, codes, pages, flags). Data-dependent
    # diagnostics of the page inference are left out, so a rebuild on a newer export keeps the hash.
    stable = [{k: v for k, v in r.items() if k not in DIAGNOSTIC_KEYS} for r in body]
    digest = hashlib.sha256("\n".join(dumps(r) for r in stable).encode()).hexdigest()[:12]
    sources = {"pdf": Path(args.pdf).name, "pdf_sha256": readers.sha256(args.pdf)[:16],
               "codes": code_exp.path.name, "labels_en": label_en.path.name,
               "labels_de": label_de.path.name if label_de else None}
    version = {"kind": "version", "hash": digest, "slug_status": overrides.get("meta", {}).get("slug_status", "proposed"),
               "sources": sources, "fingerprint_codes": code_exp.fingerprint(),
               "fingerprint_labels": label_en.fingerprint()}
    return [version, *body], questions, overrides


def cmd_show(args):
    cb = Codebook.load(Path(args.out_dir) / "codebook.jsonl")
    qid = cb.resolve_question(args.show)
    q = cb.questions[qid]
    if args.json:
        print(dumps(q))
        return
    md = render_md([cb.version, q])
    start = md.index(f"## {qid} ")
    print(md[start:md.index("## Sets")].rstrip())
    print(f"\nsets: {', '.join(q['sets'])} · fields: {', '.join(cb._fields_of(qid))}")


def cmd_search(args):
    cb = Codebook.load(Path(args.out_dir) / "codebook.jsonl")
    key = normalise.norm(args.search)
    hits = []
    for qid in cb.order:
        q = cb.questions[qid]
        texts = [q["title"], q["short"], *[o["label"] for o in q.get("options", [])],
                 *[c.get("label") or "" for c in q["columns"]], *[c["var"] for c in q["columns"]]]
        where = [t for t in texts if key in normalise.norm(t)]
        if where:
            hits.append((qid, q, where))
    if args.json:
        print(dumps([{"id": qid, "title": q["title"], "matches": w} for qid, q, w in hits]))
        return
    for qid, q, where in hits:
        print(f"{qid:5} {q['type']:7} p{q.get('page')}  {q['title']}" +
              (f"   [{'; '.join(w for w in where if w != q['title'])[:80]}]" if any(w != q['title'] for w in where) else ""))
    if not hits:
        print("no match")
        sys.exit(1)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("--pdf", default=str(paths.CODEBOOK_PDF))
    ap.add_argument("--codes", help="code export (default: newest in data/)")
    ap.add_argument("--labels", help="English label export (default: newest in data/)")
    ap.add_argument("--labels-de", help="German label export (default: newest in data/)")
    ap.add_argument("--overrides", default=str(paths.OVERRIDES))
    ap.add_argument("--out-dir", default=str(paths.CODEBOOK_DIR))
    ap.add_argument("--propose-slugs", action="store_true")
    ap.add_argument("--check", action="store_true", help="exit 1 if codebook.jsonl would change")
    ap.add_argument("--show", metavar="QUESTION")
    ap.add_argument("--search", metavar="TEXT")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if args.show:
        return cmd_show(args)
    if args.search:
        return cmd_search(args)
    report = Report()
    records, questions, overrides = build(args, report)
    out_dir = Path(args.out_dir)
    if args.propose_slugs:
        write_proposal(questions, args.overrides, overrides)
        print(f"wrote {args.overrides}; review it, then run tools/build_codebook.py")
        report = Report()
        records, questions, overrides = build(args, report)
    text = "".join(dumps(r) + "\n" for r in records)
    target = out_dir / "codebook.jsonl"
    if args.check:
        same = target.exists() and target.read_text(encoding="utf-8") == text
        sys.stdout.write(report.render())
        print("codebook is up to date" if same else "codebook would change")
        sys.exit(0 if same and not report.errors else 1)
    out_dir.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    (out_dir / "codebook.md").write_text(render_md(records), encoding="utf-8")
    if args.json:
        print(dumps({"version": records[0], "report": report.lines}))
    else:
        sys.stdout.write(report.render())
        print(f"wrote {target} and codebook.md: {len(questions)} questions, version {records[0]['hash']}")
    sys.exit(1 if report.errors else 0)


if __name__ == "__main__":
    main()
