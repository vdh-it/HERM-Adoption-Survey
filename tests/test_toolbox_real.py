# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Regression tests on the real exports in data/ (gitignored; skipped when absent).

Only aggregates are asserted and printed (AGENTS.md rule 2). Anchor values come from the analyses
recorded in DraftToolBox.md 3.5 (F11) and Duration.md, not from the tools under test.
"""

import re
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import duration  # noqa: E402
from lib import canonical, jsonl, normalise, readers, selection  # noqa: E402
from lib.codebook import Codebook  # noqa: E402

DATA = ROOT / "data"
F_1028_CODES = DATA / "2026-10-28-Rohdaten von Umfrage EA-and-HERM-Adoption (gefiltert) (1).csv"
F_1028_LABELS = DATA / "2026-10-28-Rohdaten von Umfrage EA-and-HERM-Adoption (gefiltert).csv"
F_1202 = DATA / "2026-12-02-Raw data from survey EA-and-HERM-Adoption (filtered).csv"
F_1203 = DATA / "2026-12-03-Raw data from survey EA-and-HERM-Adoption (filtered).csv"


def convert(cb, path):
    ex = readers.Export(path)
    conv = canonical.Converter(cb, ex, ex.date, salt=b"test")
    return {r["rid"]: r for r in (conv.convert(row)[0] for row in ex.rows)}, conv


@unittest.skipUnless(DATA.is_dir(), "data/ not present")
class RealDataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cb = Codebook.load(ROOT / "codebook" / "codebook.jsonl")

    def test_every_matching_export_transforms_strictly(self):
        n = 0
        for c in selection.candidates(DATA):
            if c.export is None or not self.cb.matches(c.export):
                continue
            _, conv = convert(self.cb, c.path)  # strict: raises on any unmatched choice value
            self.assertEqual(sum(conv.unmatched.values()), 0, c.path.name)
            self.assertEqual(dict(conv.unknown_attrs), {}, c.path.name)
            n += 1
        self.assertGreater(n, 0)

    def test_prefield_variants_do_not_match(self):
        for c in selection.candidates(DATA):
            if c.date == "2026-10-07" and c.export is not None:
                self.assertFalse(self.cb.matches(c.export), c.path.name)

    @unittest.skipUnless(F_1028_CODES.exists() and F_1028_LABELS.exists(), "10-28 export pair not present")
    def test_same_day_code_and_label_export_give_identical_values(self):
        a, _ = convert(self.cb, F_1028_CODES)
        b, _ = convert(self.cb, F_1028_LABELS)
        self.assertEqual(set(a), set(b))
        diffs = Counter()
        for rid in a:
            for f in self.cb.fields:
                if self.cb.is_pii(f):
                    continue
                x, y = a[rid].get(f), b[rid].get(f)
                if self.cb.is_free_text(f) and x and y:
                    same = normalise.norm(x) == normalise.norm(y)  # LamaPoll drops the delimiter character
                else:
                    same = x == y
                diffs[f] += not same
            for m in ("completed", "pages_s", "abandoned_page", "channels", "country", "wave"):
                diffs["_meta." + m] += a[rid]["_meta"][m] != b[rid]["_meta"][m]
        self.assertEqual(+diffs, Counter(), "differences per field")

    @unittest.skipUnless(F_1203.exists(), "2026-12-03 export not present")
    def test_f11_anchor_counts(self):
        recs, _ = convert(self.cb, F_1203)
        q3 = Counter()
        for r in recs.values():
            submitted = r["_meta"]["pages_s"][1] > 0
            state = "answered" if r["q3"] else r["_status"]["q3"]
            q3[(state, submitted)] += 1
        self.assertEqual(q3[("answered", True)], 142)
        self.assertEqual(q3[("no_response", True)], 95)
        self.assertEqual(q3[("not_submitted", False)], 42)
        self.assertEqual(q3[("not_seen", False)], 8)
        q11 = Counter(r["_status"].get("q11") for r in recs.values() if r["_meta"]["pages_s"][2] == 0)
        self.assertEqual(q11["not_submitted"], 8)
        self.assertEqual(sum(len(r["_meta"]["channels"]) > 1 for r in recs.values()), 2)

    @unittest.skipUnless((ROOT / "Duration.md").exists(), "Duration.md not present")
    def test_duration_report_reproduces_duration_md(self):
        # Duration.md names its source export; compare with the report built from that same export
        m = re.search(r"Source: `([^`]+)`", (ROOT / "Duration.md").read_text(encoding="utf-8"))
        self.assertIsNotNone(m, "Duration.md has no 'Source:' line")
        src = DATA / m.group(1)
        if not src.exists():
            self.skipTest("the export named in Duration.md is not present")
        recs, _ = convert(self.cb, src)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "r.jsonl"
            with open(p, "w", encoding="utf-8") as f:
                jsonl.write(recs.values(), f, header={"snapshot": src.name[:10], "source": src.name})
            with open(p, encoding="utf-8") as f:
                report = duration.build_report(jsonl.Stream(f), self.cb)

        def rows(text):
            out = []
            for line in text.splitlines():
                if line.startswith("|") and not re.fullmatch(r"[|:\-\s]+", line):
                    out.append(tuple(c.strip() for c in line.strip("|").split("|")))
                elif line.strip() and not line.startswith("|"):
                    out.append(" ".join(line.split()))
            return out
        new = rows(report)
        for line in rows((ROOT / "Duration.md").read_text(encoding="utf-8")):
            self.assertIn(line, new)

    @unittest.skipUnless(F_1203.exists() and (ROOT / ".venv" / "bin" / "python").exists(),
                         "2026-12-03 export or .venv not present")
    def test_dotplot_counts_match_records(self):
        """tools/dotplot.py q13 by q3: dots and groups equal the counts taken directly from the records."""
        import json
        import os
        import subprocess
        recs, _ = convert(self.cb, F_1203)
        plotted = Counter(r["q3"] for r in recs.values()
                          if r["q1"] == "participate" and r["q13"] is not None and r["q3"] is not None)
        own = {c: n for c, n in plotted.items() if n > 5}
        with tempfile.TemporaryDirectory() as d:
            snap = Path(d) / "derived" / "2026-12-03"
            snap.mkdir(parents=True)
            with open(snap / "responses.jsonl", "w", encoding="utf-8") as f:
                jsonl.write(recs.values(), f, header={"snapshot": "2026-12-03", "source": F_1203.name,
                                                      "codebook": self.cb.version["hash"]})
            out = snap / "fig" / "age.svg"
            env = {**os.environ, "HERM_DERIVED_DIR": str(Path(d) / "derived")}
            p = subprocess.run([sys.executable, str(ROOT / "tools" / "dotplot.py"), "q13", "by", "q3",
                                "--group-min", "6", "--input", str(snap / "responses.jsonl"), "-o", str(out)],
                               capture_output=True, text=True, env=env)
            self.assertEqual(p.returncode, 0, "dotplot.py failed")  # stderr may name values: not printed
            table = json.loads(out.with_suffix(".table.json").read_text(encoding="utf-8"))
            spec = json.loads(out.with_suffix(".vl.json").read_text(encoding="utf-8"))
        self.assertEqual(len(spec["data"]["values"]), sum(plotted.values()))
        self.assertEqual({r: n for r, n in table["row_totals"].items() if r != "__other__"}, own)
        self.assertEqual(table["row_totals"].get("__other__", 0), sum(plotted.values()) - sum(own.values()))
        self.assertEqual(table["rows"][-1], "__other__")

    @unittest.skipUnless(F_1203.exists(), "2026-12-03 export not present")
    def test_country_groups_match_records(self):
        """derive.py COUNTRY_GROUP on 2026-12-03 equals the rule of 2026-12-04/05 applied to the records here."""
        import json
        import os
        import subprocess
        recs, _ = convert(self.cb, F_1203)
        options = {o["slug"] for o in self.cb.choices("q3")} - {"other"}
        counted, inst = Counter(), {}
        for r in recs.values():
            if r["q1"] != "participate" or r["_meta"]["pages_s"][1] <= 0:
                continue
            links = {c.upper() for c in r["_meta"]["countries"]} - {"EU", "XX"}
            c = r["q3"] or (links.pop().lower() if len(links) == 1 else None)
            if c in options:
                counted[c] += 1
                inst.setdefault(c, set()).add(r["_meta"]["inst_key"] or r["rid"])
        expected = {c for c, n in counted.items() if n >= 5 and len(inst[c]) >= 5}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "r.jsonl"
            with open(p, "w", encoding="utf-8") as f:
                jsonl.write(recs.values(), f, header={"snapshot": "2026-12-03", "codebook": self.cb.version["hash"]})
            out = subprocess.run([sys.executable, str(ROOT / "tools" / "derive.py"), str(p), "--jsonl"],
                                 capture_output=True, text=True, env={**os.environ, "HERM_DERIVED_DIR": d})
        self.assertEqual(out.returncode, 0, "derive.py failed")
        header = json.loads(out.stdout.split("\n", 1)[0])["_stream"]
        self.assertEqual(set(header["derived"]["COUNTRY_GROUP"]["groups"]), expected)

    def test_select_prefers_newest_code_export(self):
        cands = selection.candidates(DATA)
        best = selection.choose(cands, codebook=self.cb)
        newest = max(c.date for c in cands if c.export is not None and self.cb.matches(c.export))
        self.assertEqual(best.date, newest)
        same_day = [c for c in cands if c.date == newest and c.export is not None]
        if any(c.export.kind == "codes" for c in same_day):
            self.assertEqual(best.export.kind, "codes")


if __name__ == "__main__":
    unittest.main()
