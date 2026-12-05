# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later

"""End-to-end tests of the toolbox on synthetic exports (tools/synth.py).

Expected values come from the generator's ground truth, not from the tools under test.
"""

import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))

import synth  # noqa: E402
import transform  # noqa: E402
from lib import jsonl, normalise  # noqa: E402
from lib.codebook import Codebook  # noqa: E402

N, SEED = 120, 3


def expected_value(q, ans, delim):
    if ans is None:
        return None
    t = q["type"]
    if t == "single":
        return next(o["slug"] for o in q["options"] if o["code"] == ans["code"])
    if t == "multi":
        return [c["slug"] for c in q["columns"] if c["role"] == "item" and c["var"] in ans["ticked"]] or None
    if t == "matrix":
        slug = {o["code"]: o["slug"] for o in q["options"]}
        return {c["slug"]: slug.get(ans["cells"].get(c["var"])) for c in q["columns"] if c["role"] == "row"}
    return ans["text"].replace(delim, "")


def expected_status(q, state, answered, kind, page_state):
    """What _status must say for an unanswered question (DraftToolBox.md 5.4), given the generator's
    question state (shown/hidden) and page state (submitted/abandoned/unseen)."""
    if answered:
        return None
    text = q["type"] == "text"
    if kind == "codes":
        if state == "hidden" and not text:
            return "not_seen"
        if state == "hidden":  # LamaPoll codes a hidden text field -4, never -2: only the page tells
            state = page_state
        if state == "unseen":
            return "not_seen"
        if state == "abandoned":
            return "not_submitted"
        return "empty" if text else "no_response"
    return {"unseen": "not_seen", "abandoned": "not_submitted"}.get(page_state, "no_response")


class SynthTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        base = Path(cls.tmp.name)
        cls.data = base / "data"
        cls.derived = cls.data / "derived"
        cls.data.mkdir()
        cls.cb = Codebook.load(ROOT / "codebook" / "codebook.jsonl")
        cls.truth = synth.generate(cls.cb, N, SEED)
        cls.env = {**os.environ, "HERM_DATA_DIR": str(cls.data), "HERM_DERIVED_DIR": str(cls.derived)}
        cls.files = {}
        for kind, delim, date in (("codes", ",", "2026-12-30"), ("en", ",", "2026-12-29"), ("de", ",", "2026-12-28"),
                                  ("codes", ";", "2026-12-27"), ("de", ";", "2026-12-26")):
            name = {"codes": "Raw data from survey SYNTH", "en": "Raw data from survey SYNTH",
                    "de": "Rohdaten von Umfrage SYNTH"}[kind]
            p = cls.data / f"{date}-{name} ({kind}{'' if delim == ',' else ' semicolon'}).csv"
            synth.write_export(cls.cb, cls.truth, p, kind, delim, SEED)
            cls.files[(kind, delim)] = p
        cls.records, cls.restricted = {}, {}
        for key, p in cls.files.items():
            _, out = transform.run(p, cls.cb, cls.derived, salt_bytes=b"test")
            with open(out / "responses.jsonl", encoding="utf-8") as f:
                recs = list(jsonl.Stream(f))
            cls.records[key] = {r["rid"]: r for r in recs}
            with open(out / "restricted.jsonl", encoding="utf-8") as f:
                cls.restricted[key] = {r["rid"]: r for r in jsonl.iter_lines(f)}
        cls.D = str(cls.derived / "2026-12-30" / "responses.jsonl")  # code export, comma

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def cli(self, tool, *args, stdin=None, check=False):
        p = subprocess.run([sys.executable, str(TOOLS / tool), *args], input=stdin, capture_output=True,
                           text=True, env=self.env, cwd=ROOT)
        if check and p.returncode:
            self.fail(f"{tool} {args} -> {p.returncode}: {p.stderr}")
        return p

    # -- format independence (D1) --------------------------------------------------
    def test_answer_values_identical_across_export_kinds(self):
        fields = [f for f in self.cb.fields if not self.cb.is_pii(f)]
        ref = self.records[("codes", ",")]
        for key, recs in self.records.items():
            for rid, r in recs.items():
                for f in fields:
                    a, b = r.get(f), ref[rid].get(f)
                    if self.cb.is_free_text(f) and a and b:
                        self.assertEqual(normalise.norm(a), normalise.norm(b), (key, rid, f))
                    else:
                        self.assertEqual(a, b, (key, rid, f))
                for m in ("completed", "pages_s", "duration_s", "last_page", "abandoned_page", "country",
                          "channels", "wave", "response_rate"):
                    self.assertEqual(r["_meta"][m], ref[rid]["_meta"][m], (key, rid, m))

    def test_values_match_ground_truth(self):
        for (kind, delim), recs in self.records.items():
            for t in self.truth:
                r = recs[t.id]
                for qid in self.cb.order:
                    q = self.cb.questions[qid]
                    if q.get("pii"):
                        continue
                    self.assertEqual(r[qid], expected_value(q, t.answers.get(qid), delim), (kind, delim, t.id, qid))

    def test_status_matches_ground_truth(self):
        for (kind, _), recs in self.records.items():
            restricted = self.restricted[(kind, _)]
            for t in self.truth:
                r = recs[t.id]
                for qid in self.cb.order:
                    q = self.cb.questions[qid]
                    exp = expected_status(q, t.codes[qid], t.answers.get(qid) is not None,
                                          "codes" if kind == "codes" else "labels", t.page_state[qid])
                    got = restricted[t.id].get("_status", {}).get(qid) if q.get("pii") else r["_status"].get(qid)
                    self.assertEqual(got, exp, (kind, t.id, qid, t.codes[qid]))

    def test_meta_pages_and_attributes(self):
        recs = self.records[("codes", ",")]
        several = phase2 = 0
        for t in self.truth:
            m = recs[t.id]["_meta"]
            self.assertEqual(m["completed"], t.completed)
            self.assertEqual(m["pages_s"], t.pages)
            self.assertEqual(m["abandoned_page"], None if t.completed else t.stop)
            self.assertEqual(m["last_page"], max([i + 1 for i, x in enumerate(t.pages) if x > 0], default=0))
            exp_channels = sorted(a[len("Distribution_"):] for a in t.attrs if a.startswith("Distribution_"))
            self.assertEqual(sorted(m["channels"]), exp_channels)
            exp_country = next((a[len("Country_"):] for a in t.attrs if a.startswith("Country_")), None)
            self.assertEqual(m["country"], exp_country)
            self.assertEqual(m["phase"], 2 if "Phase_2" in t.attrs else None)
            self.assertNotIn("Phase_2", m["attributes_other"])
            several += len(exp_channels) > 1
            phase2 += "Phase_2" in t.attrs
        self.assertGreater(several, 0, "the fixture must contain links with two Distribution_* values")
        self.assertGreater(phase2, 0, "the fixture must contain links with the Phase_2 marker")

    def test_free_text_survives_line_separators(self):
        recs = self.records[("codes", ";")]
        q48 = self.cb.order[-1]
        seen = Counter()
        for t in self.truth:
            ans = t.answers.get(q48)
            if ans:
                self.assertEqual(recs[t.id][q48], ans["text"].replace(";", ""))
                seen.update(c for c in (" ", "\n", "\r") if c in ans["text"])
        self.assertTrue(seen, "fixture should contain multi-line free text")

    # -- personal data ----------------------------------------------------------------
    def test_pii_split(self):
        out = self.derived / "2026-12-30"
        text = (out / "responses.jsonl").read_text(encoding="utf-8")
        self.assertFalse("@example.org" in text, "e-mail addresses in responses.jsonl")
        self.assertFalse('"q2"' in text, "q2 (institution name) in responses.jsonl")
        self.assertFalse('"q46"' in text, "q46 (contact e-mail) in responses.jsonl")
        restricted = (out / "restricted.jsonl").read_text(encoding="utf-8")
        self.assertIn("@example.org", restricted)
        self.assertEqual(oct((out / "restricted.jsonl").stat().st_mode & 0o777), "0o600")

    def test_filter_terminal_output_has_no_records(self):
        p = self.cli("filter.py", self.D, check=True)
        self.assertIn(f"n={N}", p.stdout)
        for t in self.truth[:20]:
            self.assertNotIn(t.id, p.stdout)
        self.assertEqual(self.cli("filter.py", self.D, "-o", "/tmp/elsewhere.jsonl").returncode, 3)
        self.assertEqual(self.cli("filter.py", self.D, "--text", "--jsonl").returncode, 3)

    def test_filter_drops_free_text_by_default(self):
        p = self.cli("filter.py", self.D, "--jsonl", "--plain", check=True)
        recs = [json.loads(line) for line in p.stdout.splitlines()]
        self.assertEqual(len(recs), N)
        for f in self.cb.fields:
            if self.cb.is_free_text(f):
                self.assertNotIn(f, recs[0])

    # -- filters --------------------------------------------------------------------------
    def count(self, *args, stdin=None, source=None):
        p = self.cli("filter.py", source or self.D, *args, "--count", stdin=stdin)
        self.assertEqual(p.returncode, 0, p.stderr)
        return int(p.stdout.strip())

    def test_presets_and_expressions_against_truth(self):
        part = [t for t in self.truth if t.answers.get("q1") and t.answers["q1"]["code"] == 3]
        self.assertEqual(self.count("--preset", "analysis"), len(part))
        self.assertEqual(self.count("--preset", "participants_completed"), sum(t.completed for t in part))
        q11 = lambda t: (t.answers.get("q11") or {}).get("code")  # noqa: E731
        self.assertEqual(self.count("-w", "q11 in #1|#2"), sum(q11(t) in (1, 2) for t in self.truth))
        self.assertEqual(self.count("-w", "q11 not in #1|#2"), sum(q11(t) not in (1, 2) for t in self.truth))
        established = self.cb.resolve_value("q11", "#1")
        self.assertEqual(self.count("-w", f"q11={established}"), sum(q11(t) == 1 for t in self.truth))
        self.assertEqual(self.count("-w", "q11=Established operational practice"), sum(q11(t) == 1 for t in self.truth))
        self.assertEqual(self.count("-w", "q11=#1", "-w", "q1=#3"),
                         sum(q11(t) == 1 and t in part for t in self.truth))
        self.assertEqual(self.count("--any", "-w", "q11=#1", "-w", "q11=#2"),
                         sum(q11(t) in (1, 2) for t in self.truth))
        cio = next(c for c in self.cb.questions["q8"]["columns"] if c["var"] == "V10")
        has = sum(1 for t in self.truth if t.answers.get("q8") and "V10" in t.answers["q8"]["ticked"])
        self.assertEqual(self.count("-w", f"q8 has {cio['slug']}"), has)
        self.assertEqual(self.count("-w", f"q8.{cio['slug']}=true"), has)
        self.assertEqual(self.count("-w", "q3 is not_submitted"),
                         sum(t.codes["q3"] == "abandoned" and not t.answers.get("q3") for t in self.truth))
        self.assertEqual(self.count("-w", "_meta.duration_s>3000"), sum(sum(t.pages) > 3000 for t in self.truth))
        channel = "SIG"
        self.assertEqual(self.count("-w", f"_meta.channels has {channel}"),
                         sum(f"Distribution_{channel}" in t.attrs for t in self.truth))

    def test_ordinal_comparison(self):
        rows = [c for c in self.cb.questions["q12"]["columns"] if c["role"] == "row"]
        early = self.cb.resolve_value("q12", "#2")
        exp = sum(1 for t in self.truth if t.answers.get("q12") and
                  t.answers["q12"]["cells"].get(rows[0]["var"]) in (1, 2))
        self.assertEqual(self.count("-w", f"q12.{rows[0]['slug']}<={early}"), exp)

    def test_chained_pipe(self):
        p1 = self.cli("filter.py", self.D, "--preset", "analysis", "--keep", "q1,q11,q21", "--jsonl", check=True)
        self.assertEqual(self.count("-w", "q11 in #1|#2", source="-", stdin=p1.stdout),
                         sum(1 for t in self.truth if t.answers.get("q1") and t.answers["q1"]["code"] == 3
                             and (t.answers.get("q11") or {}).get("code") in (1, 2)))
        p = self.cli("filter.py", "-", "-w", "q20=#1", stdin=p1.stdout)
        self.assertEqual(p.returncode, 2)
        self.assertIn("q20 was dropped in stage 1", p.stderr)

    def test_usage_errors(self):
        p = self.cli("filter.py", self.D, "-w", "q11=establishd")
        self.assertEqual(p.returncode, 2)
        self.assertIn("valid:", p.stderr)
        self.assertEqual(self.cli("filter.py", self.D, "-w", "q99=1").returncode, 2)
        self.assertEqual(self.cli("filter.py", self.D, "--preset", "nope").returncode, 2)
        self.assertEqual(self.cli("filter.py", self.D, "-w", "q30=abc").returncode, 2)  # free text

    def test_csv_round_trip_with_english_headers(self):
        out = self.derived / "2026-12-30" / "rt.csv"
        self.cli("filter.py", self.D, "--keep", "q1,q11,q8", "--format", "csv", "--headers", "en", "--labels",
                 "full", "-o", str(out), check=True)
        with open(out, encoding="utf-8", newline="") as f:
            rows = list(csv.reader(f))
        q11 = self.cb.questions["q11"]
        self.assertIn(q11["columns"][0]["header_en"], rows[0])
        col = rows[0].index(q11["columns"][0]["header_en"])
        labels = {o["code"]: o["label"] for o in q11["options"]}
        by_id = {t.id: t for t in self.truth}
        for row in rows[1:]:
            ans = by_id[row[0]].answers.get("q11")
            self.assertEqual(row[col], labels[ans["code"]] if ans else "")
        self.assertEqual(len(rows) - 1, N)

    # -- tables ------------------------------------------------------------------------------
    def test_tab_counts_and_suppression(self):
        p = self.cli("tab.py", self.D, "q1", "--format", "json", check=True)
        res = json.loads(p.stdout)
        exp = Counter(self.cb.resolve_value("q1", f"#{t.answers['q1']['code']}")
                      for t in self.truth if t.answers.get("q1"))
        self.assertEqual({r["value"]: r["n"] for r in res["rows"] if r["n"]}, dict(exp))
        for r in res["rows"]:
            self.assertEqual(r["suppressed"], 0 < r["n"] < 5)
        md = self.cli("tab.py", self.D, "q1", check=True).stdout
        small = [v for v, n in exp.items() if n < 5]
        for v in small:
            self.assertIn(f"| {v} | <5 |", md)

    def test_tab_multi_select_base(self):
        res = json.loads(self.cli("tab.py", self.D, "q8", "--format", "json", check=True).stdout)
        saw = sum(1 for t in self.truth if t.codes["q8"] == "submitted")
        self.assertEqual(res["base"], saw)
        cio = next(c for c in self.cb.questions["q8"]["columns"] if c["var"] == "V10")
        self.assertEqual(next(r["n"] for r in res["rows"] if r["value"] == cio["slug"]),
                         sum(1 for t in self.truth if t.answers.get("q8") and "V10" in t.answers["q8"]["ticked"]))

    def test_tab_cross_table_and_privacy(self):
        res = json.loads(self.cli("tab.py", self.D, "q21", "by", "q11", "--format", "json", check=True).stdout)
        cell = Counter((t.answers["q21"]["code"], t.answers["q11"]["code"]) for t in self.truth
                       if t.answers.get("q21") and t.answers.get("q11"))
        for c in res["cells"]:
            code_r = self.cb.code("q21", c["row"])
            code_c = self.cb.code("q11", c["col"])
            self.assertEqual(c["n"], cell.get((code_r, code_c), 0))
        self.assertEqual(self.cli("tab.py", self.D, "q30").returncode, 3)
        p = self.cli("filter.py", self.D, "--preset", "analysis", "--jsonl", check=True)
        md = self.cli("tab.py", "_meta.channels", stdin=p.stdout, check=True).stdout
        self.assertIn("more than n", md)
        self.assertIn("filters: q1=#3", md)

    def test_duration_report_on_synthetic_data(self):
        out = self.cli("duration.py", self.D, check=True).stdout
        part_done = sum(1 for t in self.truth if t.answers.get("q1") and t.answers["q1"]["code"] == 3 and t.completed)
        self.assertIn(f"| All completed | {part_done} |", out)
        broken = Counter(t.stop for t in self.truth
                         if t.answers.get("q1") and t.answers["q1"]["code"] == 3 and not t.completed)
        for page, n in broken.items():
            self.assertRegex(out, rf"\| {page} \| {n} \| ")

    def test_transform_cli_and_latest_pointer(self):
        p = self.cli("transform.py", str(self.files[("en", ",")]), "--snapshot", "cli-test", "--out-root",
                     str(self.derived), check=True)
        self.assertIn(f"responses {N}", p.stdout)
        self.assertEqual((self.derived / "latest.txt").read_text().strip(), "cli-test")
        p = self.cli("transform.py", str(self.files[("en", ",")]), "--out-root", "/tmp/not-data")
        self.assertEqual(p.returncode, 3)

    def test_build_codebook_from_synthetic_exports(self):
        """build_codebook reads headers and choice codes only: no free text reaches the codebook, and the
        codebook rebuilt from synthetic exports has the committed structure, slugs and pages."""
        out = Path(self.tmp.name) / "cb"
        p = self.cli("build_codebook.py", "--codes", str(self.files[("codes", ",")]),
                     "--labels", str(self.files[("en", ",")]), "--labels-de", str(self.files[("de", ",")]),
                     "--out-dir", str(out))
        self.assertEqual(p.returncode, 0, p.stdout[-2000:] + p.stderr[-2000:])
        produced = (out / "codebook.jsonl").read_text(encoding="utf-8") + \
            (out / "codebook.md").read_text(encoding="utf-8") + p.stdout + p.stderr
        for text in synth.TEXTS:
            for variant in {text, text.replace(",", ""), text.split("\n")[0]}:
                self.assertNotIn(variant, produced)
        self.assertNotIn("@example.org", produced)
        rebuilt = Codebook.load(out / "codebook.jsonl")
        self.assertEqual(rebuilt.expected_vars, self.cb.expected_vars)
        for qid in self.cb.order:
            a, b = self.cb.questions[qid], rebuilt.questions[qid]
            self.assertEqual([o["slug"] for o in a.get("options", [])], [o["slug"] for o in b.get("options", [])])
            self.assertEqual([c.get("slug") for c in a["columns"]], [c.get("slug") for c in b["columns"]])
            if a["type"] != "text" and not a["conditional"]:
                self.assertEqual(a["page"], b["page"], qid)

    def test_stale_snapshot_is_refused_after_a_slug_change(self):
        """A snapshot built with another codebook must fail loudly, not filter to n=0."""
        ov = (ROOT / "codebook" / "overrides.toml").read_text(encoding="utf-8")
        old = self.cb.resolve_value("q11", "#1")
        changed = ov.replace(f'"1" = "{old}"', '"1" = "renamed_slug"', 1)
        self.assertNotEqual(ov, changed)
        tmp = Path(self.tmp.name) / "cb_renamed"
        tmp.mkdir()
        (tmp / "overrides.toml").write_text(changed, encoding="utf-8")
        self.cli("build_codebook.py", "--codes", str(self.files[("codes", ",")]), "--labels",
                 str(self.files[("en", ",")]), "--labels-de", str(self.files[("de", ",")]),
                 "--overrides", str(tmp / "overrides.toml"), "--out-dir", str(tmp), check=True)
        p = self.cli("filter.py", self.D, "--codebook", str(tmp / "codebook.jsonl"), "-w", "q11=renamed_slug",
                     "--count")
        self.assertEqual(p.returncode, 1)
        self.assertIn("Re-run tools/transform.py", p.stderr)

    def test_codebook_hash_is_stable_across_data(self):
        """Rebuilding on other exports with the same structure keeps the version hash."""
        out = Path(self.tmp.name) / "cb_semicolon"
        self.cli("build_codebook.py", "--codes", str(self.files[("codes", ";")]), "--labels",
                 str(self.files[("en", ",")]), "--out-dir", str(out), check=True)
        out2 = Path(self.tmp.name) / "cb_comma"
        self.cli("build_codebook.py", "--codes", str(self.files[("codes", ",")]), "--labels",
                 str(self.files[("en", ",")]), "--labels-de", str(self.files[("de", ",")]), "--out-dir", str(out2),
                 check=True)
        self.assertEqual(Codebook.load(out / "codebook.jsonl").version["hash"],
                         Codebook.load(out2 / "codebook.jsonl").version["hash"])

    def test_tab_refuses_identifying_fields(self):
        for field in ("rid", "_meta.start", "_meta.inst_key", "_meta.duration_s"):
            self.assertEqual(self.cli("tab.py", self.D, field).returncode, 3, field)
        self.assertEqual(self.cli("tab.py", self.D, "_meta.channels").returncode, 0)
        self.assertEqual(self.cli("tab.py", self.D, "_meta.completed").returncode, 0)

    def test_select_prefers_code_export(self):
        p = self.cli("select.py", "--data-dir", str(self.data), check=True)
        self.assertTrue(p.stdout.strip().endswith("(codes).csv"))
        p = self.cli("select.py", "--data-dir", str(self.data), "--kind", "labels", check=True)
        self.assertIn("2026-12-29", p.stdout)


if __name__ == "__main__":
    unittest.main()
