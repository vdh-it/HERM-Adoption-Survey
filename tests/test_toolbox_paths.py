# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Tests of the `latest` snapshot pointer (tools/lib/paths.py) and its use by the tools.

Decision of 2026-12-05: data/derived/latest.txt (a plain file, not a symbolic link) names the newest
snapshot; every tool resolves the word `latest` itself, as input and as output, and never creates a
directory called `latest`.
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
sys.path.insert(0, str(TOOLS))

from lib import jsonl, paths  # noqa: E402
from lib.codebook import Codebook  # noqa: E402

SNAP = "2026-12-31"


class PointerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.derived = Path(self.tmp.name) / "data" / "derived"
        (self.derived / SNAP).mkdir(parents=True)
        paths.write_pointer(self.derived, SNAP)
        self.saved, paths.DERIVED = paths.DERIVED, self.derived
        self.cwd = os.getcwd()

    def tearDown(self):
        os.chdir(self.cwd)
        paths.DERIVED = self.saved
        self.tmp.cleanup()

    def test_forms_of_latest(self):
        snap = self.derived / SNAP
        self.assertEqual(paths.resolve("latest"), str(snap))
        self.assertEqual(paths.resolve("latest/fig/x.svg"), str(snap / "fig" / "x.svg"))
        self.assertEqual(paths.resolve(str(self.derived / "latest" / "responses.jsonl")),
                         str(snap / "responses.jsonl"))
        self.assertEqual(paths.resolve_input("latest"), str(snap / "responses.jsonl"))
        self.assertEqual(paths.resolve_input(str(snap)), str(snap / "responses.jsonl"))
        for p in (None, "-", "x/y.jsonl"):
            self.assertEqual(paths.resolve(p), p)

    def test_relative_path_from_another_working_directory(self):
        os.chdir(self.derived.parent.parent)
        self.assertEqual(paths.resolve("data/derived/latest/r.jsonl"), str(Path("data/derived") / SNAP / "r.jsonl"))
        os.chdir(self.derived)
        self.assertEqual(paths.resolve("latest/r.jsonl"), str(Path(".") / SNAP / "r.jsonl"))

    def test_unrelated_directory_called_latest_is_left_alone(self):
        other = Path(self.tmp.name) / "elsewhere" / "latest"
        other.mkdir(parents=True)
        self.assertEqual(paths.resolve(str(other / "a.json")), str(other / "a.json"))

    def test_relative_derived_path_from_outside_the_repository(self):
        os.chdir(self.tmp.name)  # no ./data/derived/latest.txt here: falls back to the configured DERIVED
        Path("elsewhere").mkdir()
        os.chdir("elsewhere")
        self.assertEqual(paths.resolve("data/derived/latest/r.jsonl"), str(self.derived / SNAP / "r.jsonl"))

    def test_real_latest_directory_next_to_the_pointer_is_refused(self):
        (self.derived / "latest" / "fig").mkdir(parents=True)  # e.g. mkdir -p data/derived/latest/fig
        with self.assertRaises(SystemExit):
            paths.resolve("latest/fig/x.svg")

    def test_bad_pointer_is_refused(self):
        for content in ("", "../outside", "a/b", "a\\b", "latest", "2099-01-01"):
            (self.derived / "latest.txt").write_text(content + "\n", encoding="utf-8")
            with self.assertRaises(SystemExit, msg=content):
                paths.resolve("latest")

    def test_windows_line_end_and_atomic_write(self):
        (self.derived / "latest.txt").write_bytes(f"{SNAP}\r\n".encode())
        self.assertEqual(paths.resolve("latest"), str(self.derived / SNAP))
        paths.write_pointer(self.derived, SNAP)
        self.assertEqual(sorted(p.name for p in self.derived.iterdir()), [SNAP, "latest.txt"])

    def test_missing_pointer(self):
        (self.derived / "latest.txt").unlink()
        with self.assertRaises(SystemExit):
            paths.resolve("latest")


class ToolsUseLatestTest(unittest.TestCase):
    """The CLI tools accept `latest` as input and output and never create a `latest` directory."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.derived = Path(cls.tmp.name) / "data" / "derived"
        (cls.derived / SNAP).mkdir(parents=True)
        (cls.derived / "latest.txt").write_text(SNAP + "\n", encoding="utf-8")
        cb = Codebook.load(ROOT / "codebook" / "codebook.jsonl")
        recs = [{"rid": f"r{i}", "snapshot": SNAP, "source_kind": "codes", "q1": "participate", "q3": "fr",
                 "_meta": {"pages_s": [10, 20], "inst_key": f"i{i}", "countries": ["FR"], "channels": ["AMUE"]},
                 "_status": {}} for i in range(6)]
        with open(cls.derived / SNAP / "responses.jsonl", "w", encoding="utf-8") as f:
            jsonl.write(recs, f, header={"snapshot": SNAP, "codebook": cb.version["hash"],
                                         "fields": [x for x in cb.fields if not cb.is_pii(x)], "filters": []})
        cls.env = {**os.environ, "HERM_DATA_DIR": str(cls.derived.parent), "HERM_DERIVED_DIR": str(cls.derived)}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_tool(self, *args, cwd=None):
        return subprocess.run([sys.executable, str(TOOLS / args[0]), *args[1:]], capture_output=True, text=True,
                              env=self.env, cwd=cwd)

    def assert_no_latest_dir(self):
        self.assertFalse((self.derived / "latest").exists(), "a directory called 'latest' was created")

    def test_derive_accepts_bare_latest_and_snapshot_directory(self):
        for arg in ("latest", str(self.derived / "latest"), str(self.derived / SNAP)):
            p = self.run_tool("derive.py", arg, cwd=self.tmp.name)
            self.assertEqual(p.returncode, 0, (arg, p.stderr))
            self.assertIn("n=6", p.stdout)

    def test_outputs_to_latest_go_into_the_snapshot(self):
        p = self.run_tool("filter.py", "latest", "-o", str(self.derived / "latest" / "sub" / "f.jsonl"))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue((self.derived / SNAP / "sub" / "f.jsonl").exists())
        p = self.run_tool("derive.py", "latest", "-o", "latest/d.jsonl", cwd=self.derived)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue((self.derived / SNAP / "d.jsonl").exists())
        self.assert_no_latest_dir()

    def test_duration_default_input_from_another_directory(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.run_tool("duration.py", cwd=d)
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_tab_reads_latest(self):
        p = self.run_tool("tab.py", "latest", "q1", "--format", "json", "--min-cell", "1", cwd=self.tmp.name)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(sum(r["n"] for r in json.loads(p.stdout)["rows"]), 6)


if __name__ == "__main__":
    unittest.main()
