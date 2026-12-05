# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Tests of tools/plot.py and the meta-script tools/dotplot.py on a hand-built stream.

The stream has known counts per country and q13 category, so every expected value below is written
down from the construction, not taken from the tools under test.
"""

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
VENV_PY = ROOT / ".venv" / "bin" / "python"
sys.path.insert(0, str(TOOLS))

from lib import jsonl  # noqa: E402
from lib.codebook import Codebook  # noqa: E402


def has_vl_convert():
    if not VENV_PY.exists():
        return False
    return subprocess.run([str(VENV_PY), "-c", "import vl_convert"], capture_output=True).returncode == 0


# (q1, q3, q13 or a status) -> number of responses
DESIGN = {
    ("participate", "fr", "gt7"): 3, ("participate", "fr", "n4_7"): 2, ("participate", "fr", "dk"): 2,  # fr 7
    ("participate", "de", "lt1"): 1, ("participate", "de", "n1_3"): 5,                               # de 6
    ("participate", "at", "n4_7"): 5,                                                                  # at 5 -> Other
    ("participate", "it", "gt7"): 1, ("participate", "es", "dk"): 1,                                  # -> Other
    ("participate", "de", "not_seen"): 9, ("participate", "fr", "no_response"): 4,                   # not plotted
    ("participate", None, "n1_3"): 2,                                                                  # q3 missing
    ("preview", "de", "gt7"): 8, ("leave", "fr", "lt1"): 3,                                          # no consent
}
STATUSES = {"not_seen", "no_response"}


@unittest.skipUnless(has_vl_convert(), ".venv with vl-convert not present (DraftToolBox.md D15)")
class DotplotTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        base = Path(cls.tmp.name)
        cls.derived = base / "data" / "derived"
        snap = cls.derived / "2026-12-31"
        snap.mkdir(parents=True)
        (cls.derived / "latest.txt").write_text("2026-12-31\n", encoding="utf-8")
        cls.cb = Codebook.load(ROOT / "codebook" / "codebook.jsonl")
        recs, i = [], 0
        for (q1, q3, q13), n in DESIGN.items():
            for _ in range(n):
                i += 1
                st = {}
                if q13 in STATUSES:
                    st["q13"] = q13
                if q3 is None:
                    st["q3"] = "no_response"
                # the three fr/gt7 responses come from one institution
                key = "inst-a" if (q3, q13) == ("fr", "gt7") else f"inst-{i}"
                recs.append({"rid": str(i), "snapshot": "2026-12-31", "source_kind": "codes",
                             "q1": q1, "q3": q3, "q13": None if q13 in STATUSES else q13,
                             "_meta": {"completed": True, "inst_key": key, "countries": []}, "_status": st})
        header = {"snapshot": "2026-12-31", "source": "hand-built", "codebook": cls.cb.version["hash"],
                  "fields": [f for f in cls.cb.fields if not cls.cb.is_pii(f)], "filters": []}
        with open(snap / "responses.jsonl", "w", encoding="utf-8") as f:
            jsonl.write(recs, f, header=header)
        cls.env = {**os.environ, "HERM_DATA_DIR": str(base / "data"), "HERM_DERIVED_DIR": str(cls.derived)}
        cls.out = snap / "fig" / "age.svg"
        # pooling by plotted responses is an option since 2026-12-04 (default off): request it explicitly
        cls.p = cls.dotplot("q13", "by", "q3", "--group-min", "6", "-o", str(cls.out))
        cls.spec = json.loads(cls.out.with_suffix(".vl.json").read_text(encoding="utf-8"))
        cls.table = json.loads(cls.out.with_suffix(".table.json").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @classmethod
    def dotplot(cls, *args):
        return subprocess.run([sys.executable, str(TOOLS / "dotplot.py"), *args], capture_output=True,
                              text=True, env=cls.env)

    def test_runs_and_writes_chart_spec_and_table(self):
        self.assertEqual(self.p.returncode, 0, self.p.stderr)
        self.assertTrue(self.out.read_text(encoding="utf-8").startswith("<svg"))

    def test_groups_threshold_and_order(self):
        # fr 7 and de 6 have "more than five"; at (exactly 5), it and es are pooled; Other comes last
        self.assertEqual(self.table["rows"], ["fr", "de", "__other__"])
        self.assertEqual(self.table["row_totals"], {"fr": 7, "de": 6, "__other__": 7})
        self.assertEqual(self.table["pooled"], {"group_min": 6, "groups": 3, "n": 7})

    def test_one_dot_per_consented_answer(self):
        dots = self.spec["data"]["values"]
        self.assertEqual(len(dots), 20)  # 7 + 6 + 7; no preview/leave, no status, no missing q3
        got = Counter((d["group"], d["category"]) for d in dots)
        self.assertEqual(got[("FR - France", "More than 7 years")], 3)
        self.assertEqual(got[("FR - France", "Don't know")], 2)
        self.assertEqual(got[("DE - Deutschland", "1–3 years")], 5)
        self.assertEqual(got[("Other", "4–7 years")], 5)
        self.assertEqual(got[("Other", "Don't know")], 1)

    def test_y_positions_follow_ordinal_rank_and_dont_know_band(self):
        for d in self.spec["data"]["values"]:
            if d["category"] == "Don't know":
                self.assertIsNone(d["rank"])
                self.assertLess(d["y"], 0.5)
            else:
                self.assertAlmostEqual(d["y"], d["rank"], delta=0.45)

    def test_spec_holds_aggregates_only(self):
        keys = {k for d in self.spec["data"]["values"] for k in d}
        self.assertEqual(keys, {"x", "y", "group", "category", "cell_n", "rank"})
        text = json.dumps(self.spec)
        self.assertNotIn('"rid"', text)

    def test_footnote_names_filter_pooling_and_missing(self):
        notes = "\n".join(self.table["notes"])
        self.assertIn("n = 20 responses", notes)
        self.assertIn("consent: q1 = participate", notes)
        self.assertIn("3 of the 20 responses come from institutions with more than one plotted response", notes)
        self.assertIn("3 groups with fewer than 6 responses each, n = 7", notes)
        self.assertIn("not_seen 9", notes)
        self.assertIn("no_response 4", notes)
        self.assertIn("q3 missing 2", notes)

    def test_terminal_shows_aggregates_only(self):
        self.assertIn("FR - France: n = 7", self.p.stdout)
        self.assertIn("Other: n = 7", self.p.stdout)
        self.assertNotIn("AT", self.p.stdout)  # a pooled country is not named

    def test_group_min_parameter(self):
        out = self.derived / "2026-12-31" / "fig" / "age5.svg"
        p = self.dotplot("q13", "by", "q3", "--group-min", "5", "-o", str(out))
        self.assertEqual(p.returncode, 0, p.stderr)
        table = json.loads(out.with_suffix(".table.json").read_text(encoding="utf-8"))
        self.assertEqual(table["rows"], ["fr", "de", "at", "__other__"])

    def test_small_cells_only_under_derived(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "age.svg"
            p = self.dotplot("q13", "by", "q3", "--group-min", "6", "-o", str(out))
            self.assertEqual(p.returncode, 3, p.stderr)
            self.assertFalse(out.exists())
            self.assertFalse(out.with_suffix(".vl.json").exists())

    def test_usage_errors(self):
        self.assertEqual(self.dotplot("q999", "by", "q3").returncode, 2)
        self.assertEqual(self.dotplot("q8", "by", "q3").returncode, 2)  # multi select on the y axis
        self.assertEqual(self.dotplot("q13", "by", "q3", "-w", "q1 = nonsense").returncode, 2)


if __name__ == "__main__":
    unittest.main()
