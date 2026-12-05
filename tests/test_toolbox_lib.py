# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Unit tests of tools/lib and the codebook (no survey data needed)."""

import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from lib import jsonl, normalise, pdfcodebook, readers, selection  # noqa: E402
from lib.codebook import Codebook, CodebookError  # noqa: E402


class NormaliseTest(unittest.TestCase):
    def test_lamapoll_label_changes_match(self):
        self.assertEqual(normalise.norm("Risk, security or compliance analysis"),
                         normalise.norm("Risk security or compliance analysis"))
        self.assertEqual(normalise.norm("Zachman Framework "), normalise.norm("Zachman Framework"))
        self.assertEqual(normalise.norm("Leave the survey"), normalise.norm("Leave the survey"))
        self.assertEqual(normalise.norm("No formal framework; pragmatic"), normalise.norm("No formal framework pragmatic"))
        self.assertEqual(normalise.norm("Don’t know"), normalise.norm("Don't know"))

    def test_numbers_and_durations(self):
        self.assertEqual(normalise.number("63,4%"), 63.4)
        self.assertEqual(normalise.number("1043.25"), 1043.25)
        self.assertIsNone(normalise.number(""))
        self.assertEqual(normalise.hms(" 00:12:03"), 723)
        self.assertEqual(normalise.hms("123:04:05"), 123 * 3600 + 245)
        self.assertIsNone(normalise.hms(""))


class JsonlTest(unittest.TestCase):
    def test_line_separators_are_escaped_and_round_trip(self):
        rec = {"t": "a b c\u0085d\ne\r\nf\tg", "u": "Ümlaut"}
        line = jsonl.dumps(rec)
        self.assertEqual(len(line.splitlines()), 1)
        for raw in (" ", " ", "\u0085", "\n", "\r"):
            self.assertNotIn(raw, line)
        self.assertIn("Ümlaut", line)  # not ASCII-escaped
        back = list(jsonl.iter_lines(io.StringIO(line + "\n" + line + "\n")))
        self.assertEqual(back, [rec, rec])

    def test_stream_header(self):
        buf = io.StringIO()
        jsonl.write([{"rid": "1"}, {"rid": "2"}], buf, header={"snapshot": "x", "fields": ["q1"]})
        s = jsonl.Stream(io.StringIO(buf.getvalue()))
        self.assertEqual(s.header["snapshot"], "x")
        self.assertEqual([r["rid"] for r in s], ["1", "2"])
        s = jsonl.Stream(io.StringIO('{"rid":"1"}\n'))
        self.assertEqual(s.header, {})
        self.assertEqual([r["rid"] for r in s], ["1"])


class ReadersTest(unittest.TestCase):
    def test_delimiter_with_commas_inside_quotes(self):
        line = 'ID;"Question 1 - A, B";"Question 2 - C"'
        self.assertEqual(readers.sniff_delimiter(line), ";")
        self.assertEqual(readers.sniff_delimiter('ID,"Frage 1 - X; Y",Typ'), ",")

    def test_label_key_is_language_neutral(self):
        self.assertEqual(readers.label_key("Frage 5 - Eingabe für Other"),
                         readers.label_key("Question 5 - Input for Other"))
        self.assertEqual(readers.label_key("Frage 24 - HERM artefacts - Data Reference Model (DRM) / (Spalten 1-5)"),
                         readers.label_key("Question 24 - HERM artefacts - Data Reference Model (DRM) / (Columns 1-5)"))
        self.assertNotEqual(readers.label_key("Question 5 - Input for Other"),
                            readers.label_key("Question 8 - Input for Other"))

    def test_attributes_and_pages_by_pattern(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "2026-01-01-Raw data x.csv"
            p.write_text("﻿vID,V1,vATTR1,vATTR7,vPAGETIME1,vPAGETIME12,vCOMPLETED\n1,2,a,b,3,4,1\n",
                         encoding="utf-8")
            e = readers.Export(p)
            self.assertEqual(e.kind, "codes")
            self.assertEqual([n for n, _ in e.attrs], [1, 7])
            self.assertEqual([n for n, _ in e.pages], [1, 12])
            self.assertEqual(e.question_names, ["V1"])

    def test_ragged_row_is_an_error(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "2026-01-01-Raw data x.csv"
            p.write_text("vID,V1\n1,2,3\n", encoding="utf-8")
            with self.assertRaises(readers.ExportError):
                readers.Export(p)


class SelectionTest(unittest.TestCase):
    def make(self, d, name, header="vID,V1,vCOMPLETED", rows=1, delim=","):
        p = Path(d) / name
        body = "\n".join(delim.join(["1", "2", "1"]) for _ in range(rows))
        p.write_text(header.replace(",", delim) + "\n" + body + "\n", encoding="utf-8")
        return p

    def test_ranking(self):
        label_header = "ID,Question 1 - X,completed"
        with tempfile.TemporaryDirectory() as d:
            self.make(d, "2026-12-01-Raw data a.csv")
            self.make(d, "2026-12-02-Raw data labels.csv", label_header)
            self.make(d, "2026-12-02-Raw data codes.csv")
            self.make(d, "2026-12-02-Raw data codes (1).csv")
            self.make(d, "notes.csv")
            cands = selection.candidates(d)
            self.assertNotIn("notes.csv", [c.path.name for c in cands])
            self.assertEqual(selection.choose(cands).path.name, "2026-12-02-Raw data codes.csv")
            self.assertEqual(selection.choose(cands, kind="labels").path.name, "2026-12-02-Raw data labels.csv")
            self.assertEqual(selection.choose(cands, date="2026-12-01").path.name, "2026-12-01-Raw data a.csv")

    def test_more_rows_then_tie_stops(self):
        with tempfile.TemporaryDirectory() as d:
            self.make(d, "2026-11-03-Rohdaten a.csv", rows=5)
            self.make(d, "2026-11-03-Rohdaten b.csv", rows=2)
            self.assertEqual(selection.choose(selection.candidates(d)).path.name, "2026-11-03-Rohdaten a.csv")
            self.make(d, "2026-11-03-Rohdaten c.csv", rows=5)
            with self.assertRaises(selection.SelectionError):
                selection.choose(selection.candidates(d))


class PdfCodebookTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.questions, cls.codings = pdfcodebook.parse(ROOT / "LamaPoll_Codebook.pdf")

    def test_all_questions(self):
        self.assertEqual(sorted(self.questions), list(range(1, 49)))
        self.assertTrue(self.questions[1]["required"])
        self.assertTrue(self.questions[13]["conditional"])
        self.assertEqual(self.questions[3]["type_pdf"], "dropdown")
        self.assertEqual(self.questions[12]["type_pdf"], "matrix")

    def test_codes(self):
        self.assertEqual(self.codings["V1"]["options"][2],
                         "Preview the questionnaire only. My responses will not be included in the study.")
        self.assertEqual(len(self.codings["V3"]["options"]), 48)
        self.assertEqual(self.codings["V3"]["options"][3], "AT - Österreich")  # wrapped after a lone '-'
        self.assertEqual(len(self.codings["V58"]["options"]), 10)  # 'V58.1=' without a space follows
        self.assertEqual(self.codings["V58"]["options"][10], "Other")
        self.assertEqual(self.codings["C1"]["codes"], [1, 2, 3, 4, 5])
        self.assertEqual(self.codings["V185"]["kind"], "text")


class CodebookFileTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cb = Codebook.load(ROOT / "codebook" / "codebook.jsonl")

    def test_structure(self):
        cb = self.cb
        self.assertEqual(len(cb.order), 48)
        self.assertEqual(len(cb.expected_vars), 204)
        self.assertEqual(len(set(cb.expected_vars)), 204)
        pages = [cb.questions[q]["page"] for q in cb.order]
        self.assertEqual(pages, sorted(pages), "pages must not decrease along the questionnaire")
        for qid in cb.order:
            q = cb.questions[qid]
            for group in (q.get("options", []), [c for c in q["columns"] if c["role"] in ("item", "row")]):
                slugs = [o["slug"] for o in group]
                self.assertEqual(len(slugs), len(set(slugs)), qid)
                for s in slugs:
                    self.assertTrue(normalise.is_slug(s), f"{qid}: {s}")
            if q["type"] == "single":
                self.assertEqual([o["code"] for o in q["options"]], list(range(1, len(q["options"]) + 1)))
        self.assertTrue(cb.questions["q2"]["pii"])
        self.assertTrue(cb.questions["q46"]["pii"])
        for name in ("analysis", "completed", "previews", "leavers", "heavy_users", "short_path"):
            self.assertIn(name, cb.presets)
        self.assertEqual(cb.missing_codes[-2], "not_seen")

    def test_name_resolution(self):
        cb = self.cb
        self.assertEqual(cb.resolve_field("V23"), "q11")
        self.assertEqual(cb.resolve_field("Q11"), "q11")
        self.assertEqual(cb.resolve_field("bp:2.1"), "q11")
        self.assertEqual(cb.resolve_field("V5.1"), "q5_other")
        self.assertEqual(cb.resolve_field("_meta.channels"), "_meta.channels")
        row = next(c for c in cb.questions["q12"]["columns"] if c["var"] == "V24.C1")
        self.assertEqual(cb.resolve_field("V24.C1"), f"q12.{row['slug']}")
        with self.assertRaises(CodebookError):
            cb.resolve_question("q99")
        with self.assertRaises(CodebookError):
            cb.resolve_question("bp:2.4")  # four questions share Blueprint 2.4

    def test_value_resolution(self):
        cb = self.cb
        preview = cb.resolve_value("q1", "#2")
        self.assertEqual(cb.resolve_value(
            "q1", "Preview the questionnaire only. My responses will not be included in the study."), preview)
        self.assertEqual(cb.resolve_value("q1", "Preview the questionnaire only. My responses will not be "
                                                "included in the study. "), preview)
        self.assertEqual(cb.resolve_value("q1", "Preview", prefix=True), preview)
        self.assertEqual(cb.resolve_value("q21", "Previously used but no longer in use"),
                         cb.resolve_value("q21", "#6"))  # comma removed by LamaPoll
        with self.assertRaises(CodebookError) as ctx:
            cb.resolve_value("q1", "previw")
        self.assertIn(preview, str(ctx.exception))  # lists the valid options

    def test_codebook_holds_no_response_values(self):
        text = (ROOT / "codebook" / "codebook.jsonl").read_text(encoding="utf-8")
        self.assertNotIn("@", text.replace("e-mail", ""))


if __name__ == "__main__":
    unittest.main()
