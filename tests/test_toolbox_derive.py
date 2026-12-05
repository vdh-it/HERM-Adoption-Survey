# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Tests of tools/derive.py (COUNTRY, COUNTRY_SOURCE, CHANNEL_COUNTRY_MISMATCH, COUNTRY_GROUP).

Decisions of 2026-12-04/05: a country is its own group with at least 5 consented records that submitted
page 2 and come from at least 5 institutions (the promise to participants wins); q3 is filled from the
link country only where q3 is unanswered and the link is unambiguous.
Expected values are written down from the construction of the hand-built stream below.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
VENV_PY = ROOT / ".venv" / "bin" / "python"
sys.path.insert(0, str(TOOLS))

import synth  # noqa: E402
from lib import canonical, jsonl, readers  # noqa: E402
from lib.codebook import Codebook  # noqa: E402

SUB, NOSUB = True, False
# de: 6 counted records, but four of them from one institution (3 institutions) -> "Other countries"
# name: (count, q1, q3, page 2 submitted, link countries, channels, expected
#        (COUNTRY, COUNTRY_SOURCE, CHANNEL_COUNTRY_MISMATCH, COUNTRY_GROUP))
CASES = {
    "de_agree":     (4, "participate", "de", SUB, ["DE"], ["ZKI"], ("de", "q3", 0, "_other")),
    "de_mismatch":  (1, "participate", "de", SUB, ["AT"], ["ArgeZID"], ("de", "q3", 1, "_other")),
    "de_nolink":    (1, "participate", "de", SUB, [], [], ("de", "q3", None, "_other")),
    # at: 4 counted; the 5th abandoned page 2, so it does not count although its link says AT
    "at_q3":        (4, "participate", "at", SUB, ["AT"], ["ArgeZID"], ("at", "q3", 0, "_other")),
    "at_abandoned": (1, "participate", None, NOSUB, ["AT"], ["ArgeZID"], ("at", "link", None, "_other")),
    # fr: 3 from q3, lifted to 5 by two unambiguous link fill-ins (one next to a neutral EU link)
    "fr_q3":        (3, "participate", "fr", SUB, ["FR"], ["AMUE"], ("fr", "q3", 0, "fr")),
    "fr_link":      (1, "participate", None, SUB, ["FR"], ["AMUE"], ("fr", "link", None, "fr")),
    "fr_link_eu":   (1, "participate", None, SUB, ["EU", "FR"], ["SIG", "AMUE"], ("fr", "link", None, "fr")),
    # not unambiguous: no fill-in
    "eu":           (1, "participate", None, SUB, ["EU"], ["SIG"], (None, None, None, None)),
    "xx":           (1, "participate", None, SUB, ["XX"], ["Projects"], (None, None, None, None)),
    "two":          (1, "participate", None, SUB, ["DE", "AT"], ["ZKI", "ArgeZID"], (None, None, None, None)),
    "platform":     (1, "participate", None, SUB, ["FR"], ["LinkedIn"], (None, None, None, None)),
    "unknown":      (1, "participate", None, SUB, ["ZZ"], ["Foo"], (None, None, None, None)),
    # q3 = Other (please specify): never a group of its own, even with 5 records
    "other":        (5, "participate", "other", SUB, ["IT"], ["CINECA"], ("other", "q3", None, "_other")),
    # no consent: not counted for the groups
    "preview_it":   (6, "preview", "it", SUB, ["IT"], ["CINECA"], ("it", "q3", 0, "_other")),
}


def page_times(submitted):
    return [12, 40 if submitted else 0] + [0] * 10


@unittest.skipUnless(VENV_PY.exists(), ".venv not present")
class DeriveTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        base = Path(cls.tmp.name)
        cls.derived = base / "data" / "derived"
        cls.snap = cls.derived / "2026-12-31"
        cls.snap.mkdir(parents=True)
        (cls.derived / "latest.txt").write_text("2026-12-31\n", encoding="utf-8")
        cls.cb = Codebook.load(ROOT / "codebook" / "codebook.jsonl")
        cls.expected, recs, i = {}, [], 0
        for name, (n, q1, q3, sub, countries, channels, exp) in CASES.items():
            for _ in range(n):
                i += 1
                rid = f"{name}-{i}"
                cls.expected[rid] = exp
                key = "inst-de" if name == "de_agree" else f"inst-{i}"  # four de records: one institution
                recs.append({"rid": rid, "snapshot": "2026-12-31", "source_kind": "codes", "q1": q1, "q3": q3,
                             "q13": "n1_3" if sub else None,
                             "_meta": {"completed": False, "pages_s": page_times(sub), "inst_key": key,
                                       "countries": countries, "channels": channels,
                                       "country": countries[-1] if countries else None},
                             "_status": {} if q3 else {"q3": "no_response" if sub else "not_submitted"}})
        header = {"snapshot": "2026-12-31", "source": "hand-built", "codebook": cls.cb.version["hash"],
                  "fields": [f for f in cls.cb.fields if not cls.cb.is_pii(f)], "filters": []}
        cls.path = cls.snap / "responses.jsonl"
        with open(cls.path, "w", encoding="utf-8") as f:
            jsonl.write(recs, f, header=header)
        cls.env = {**os.environ, "HERM_DATA_DIR": str(base / "data"), "HERM_DERIVED_DIR": str(cls.derived)}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_tool(self, tool, *args, stdin=None):
        return subprocess.run([sys.executable, str(TOOLS / tool), *args], input=stdin, capture_output=True,
                              text=True, env=self.env)

    def derive(self, *args, stdin=None):
        p = self.run_tool("derive.py", *args, "--jsonl", stdin=stdin)
        self.assertEqual(p.returncode, 0, p.stderr)
        lines = [json.loads(x) for x in p.stdout.splitlines() if x.strip()]
        return lines[0]["_stream"], {r["rid"]: r for r in lines[1:]}, p.stdout

    def test_every_record_gets_the_expected_values(self):
        _, recs, _ = self.derive(str(self.path))
        self.assertEqual(set(recs), set(self.expected))
        for rid, exp in self.expected.items():
            r = recs[rid]
            got = (r["COUNTRY"], r["COUNTRY_SOURCE"], r["CHANNEL_COUNTRY_MISMATCH"], r["COUNTRY_GROUP"])
            self.assertEqual(got, exp, rid)

    def test_group_definition_in_header(self):
        header, _, _ = self.derive(str(self.path))
        g = header["derived"]["COUNTRY_GROUP"]
        self.assertEqual(g["groups"], ["fr"])  # fr 5/5; de 6 records but 3 institutions; at 4; other never
        self.assertEqual(g["pooled_by_institutions"], ["de"])
        self.assertEqual(g["records"]["de"], 6)
        self.assertEqual(g["records"]["fr"], 5)
        self.assertEqual(g["records"]["at"], 4)
        self.assertEqual(g["institutions"]["de"], 3)  # four records from one institution + two others
        self.assertEqual(g["filled_from_link"]["fr"], 2)
        self.assertNotIn("it", g["records"])  # previews do not count
        for f in ("COUNTRY", "COUNTRY_SOURCE", "CHANNEL_COUNTRY_MISMATCH", "COUNTRY_GROUP"):
            self.assertIn(f, header["fields"])

    def test_one_country_variable_only(self):
        # COUNTRY_GROUP_REPORT (2026-12-04) was merged into COUNTRY_GROUP on 2026-12-05
        header, recs, _ = self.derive(str(self.path))
        self.assertNotIn("COUNTRY_GROUP_REPORT", header["fields"])
        self.assertFalse(any("COUNTRY_GROUP_REPORT" in r for r in recs.values()))

    def test_groups_do_not_depend_on_an_earlier_filter(self):
        p = self.run_tool("filter.py", str(self.path), "-w", "q3 = fr", "--jsonl")
        self.assertEqual(p.returncode, 0, p.stderr)
        header, recs, _ = self.derive(stdin=p.stdout)
        self.assertEqual(header["derived"]["COUNTRY_GROUP"]["groups"], ["fr"])
        self.assertEqual({r["COUNTRY_GROUP"] for r in recs.values()}, {"fr"})

    def test_chain_derive_filter_tab(self):
        _, _, out = self.derive(str(self.path))
        p = self.run_tool("filter.py", "-", "--preset", "analysis", "--keep", "COUNTRY_GROUP,q13", "--jsonl",
                          stdin=out)
        self.assertEqual(p.returncode, 0, p.stderr)
        t = self.run_tool("tab.py", "COUNTRY_GROUP", "--format", "json", "--min-cell", "1", stdin=p.stdout)
        self.assertEqual(t.returncode, 0, t.stderr)
        rows = {r["value"]: r["n"] for r in json.loads(t.stdout)["rows"]}
        # consented records with a group: fr 5, _other: de 6 + at 4 + the at abandoner + q3 other 5
        self.assertEqual(rows, {"fr": 5, "_other": 16})

    def test_summary_shows_aggregates_only(self):
        p = self.run_tool("derive.py", str(self.path))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertNotIn("de_agree-", p.stdout)
        self.assertIn("CHANNEL_COUNTRY_MISMATCH = 1: 1", p.stdout)
        self.assertIn("DE - Deutschland: 6 records, 3 institutions, 0 from link  ! fewer than 5 institutions: "
                      "pooled into Other countries", p.stdout)
        self.assertIn("FR - France: 5 records, 5 institutions, 2 from link", p.stdout)

    def test_records_only_to_pipe_or_derived(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.run_tool("derive.py", str(self.path), "-o", str(Path(d) / "x.jsonl"))
            self.assertEqual(p.returncode, 3)
            self.assertFalse((Path(d) / "x.jsonl").exists())

    def test_stale_snapshot_without_link_countries_is_refused(self):
        stale = self.snap / "stale.jsonl"
        with open(self.path, encoding="utf-8") as f, open(stale, "w", encoding="utf-8") as g:
            for line in f:
                rec = json.loads(line)
                if "_meta" in rec:
                    del rec["_meta"]["countries"]
                g.write(json.dumps(rec, ensure_ascii=False) + "\n")
        p = self.run_tool("derive.py", str(stale))
        self.assertEqual(p.returncode, 1)
        self.assertIn("re-run tools/transform.py", p.stderr)

    def test_dotplot_by_country_group(self):
        out = self.snap / "fig" / "cg.svg"
        p = self.run_tool("dotplot.py", "q13", "by", "COUNTRY_GROUP", "-o", str(out))
        self.assertEqual(p.returncode, 0, p.stderr)
        table = json.loads(out.with_suffix(".table.json").read_text(encoding="utf-8"))
        # plotted: consented with a q13 answer and a group: fr 5, _other de 6 + at 4 + other 5
        self.assertEqual(table["rows"], ["fr", "_other"])
        self.assertEqual(table["row_totals"], {"fr": 5, "_other": 15})
        self.assertEqual(table["groups"]["_other"], "Other countries")
        notes = "\n".join(table["notes"])
        self.assertIn("at least 5 responses (q1 = participate, page 2 submitted) from at least 5 institutions",
                      notes)
        self.assertIn("for 2 of all", notes)
        self.assertIn("pooled for fewer than 5 institutions: DE - Deutschland", notes)


class LinkCountriesTest(unittest.TestCase):
    def test_canonical_keeps_every_link_country(self):
        cb = Codebook.load(ROOT / "codebook" / "codebook.jsonl")
        truth = synth.generate(cb, 40, 5)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "2026-12-30-Raw data from survey SYNTH (codes).csv"
            synth.write_export(cb, truth, p, "codes", ",", 5)
            ex = readers.Export(p)
            conv = canonical.Converter(cb, ex, ex.date, salt=b"t")
            recs = [conv.convert(row)[0] for row in ex.rows]
        for t, r in zip(truth, recs):
            exp = [a[len("Country_"):] for a in t.attrs if a.startswith("Country_")]
            self.assertEqual(sorted(r["_meta"]["countries"]), sorted(exp))



class FieldPhaseTest(unittest.TestCase):
    """FIELD_PHASE (decided 2026-12-04): 2 only for links with Phase_2; everything else is phase 1."""

    def test_field_phase(self):
        from lib import derived
        self.assertEqual(derived.field_phase({"_meta": {"phase": 2}}), 2)
        self.assertEqual(derived.field_phase({"_meta": {"phase": None}}), 1)
        self.assertEqual(derived.field_phase({"_meta": {}}), 1)
        self.assertEqual(derived.field_phase({}), 1)


if __name__ == "__main__":
    unittest.main()
