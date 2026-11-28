"""Aggregation must bound the rate, not certify zero.

A run with 0 false successes in 25,600 records bounds the rate at ~0.015% (95% Wilson), it does not
prove zero. The tool prints the interval and a caveat, refuses runs that disagree on the gate or the
model, and writes a manifest hash a reader can recompute.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("agg", ROOT / "tools" / "aggregate_runs.py")
agg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(agg)


def run(records: int, false_success: int, **over) -> dict:
    doc = {"records": records, "false_success": false_success, "gate": "crossnode.gate",
           "model": "qwen2.5-7b"}
    doc.update(over)
    return doc


class Aggregate(unittest.TestCase):
    def test_zero_false_successes_has_a_non_zero_upper_bound(self):
        doc = agg.aggregate([run(25600, 0)])
        self.assertEqual(doc["false_success"], 0)
        self.assertEqual(doc["rate_ci95_pct"][0], 0.0)
        self.assertGreater(doc["rate_ci95_pct"][1], 0.0)
        self.assertIn("does not prove zero", doc["caveat"])

    def test_pooling_two_runs(self):
        doc = agg.aggregate([run(10000, 0), run(10000, 1)])
        self.assertEqual(doc["records"], 20000)
        self.assertEqual(doc["false_success"], 1)
        self.assertAlmostEqual(doc["rate_pct"], 0.005, places=4)

    def test_runs_that_disagree_on_the_gate_are_refused(self):
        with self.assertRaises(SystemExit):
            agg.aggregate([run(10, 0), run(10, 0, gate="other.gate")])

    def test_runs_that_disagree_on_the_model_are_refused(self):
        with self.assertRaises(SystemExit):
            agg.aggregate([run(10, 0), run(10, 0, model="llama")])

    def test_manifest_hash_is_stable_and_detects_edits(self):
        doc = agg.aggregate([run(1000, 0)])
        doc["manifest_hash"] = agg.manifest_hash(doc)
        self.assertEqual(doc["manifest_hash"], agg.manifest_hash(dict(doc)))
        doc["records"] = 999
        self.assertNotEqual(doc["manifest_hash"], agg.manifest_hash(dict(doc)))


class Cli(unittest.TestCase):
    def test_write_then_check(self):
        with tempfile.TemporaryDirectory() as td:
            one = pathlib.Path(td) / "r1.json"
            one.write_text(json.dumps(run(100, 0)), encoding="utf-8")
            out = pathlib.Path(td) / "agg.json"
            done = subprocess.run([sys.executable, str(ROOT / "tools" / "aggregate_runs.py"),
                                   str(one), "--out", str(out)], capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stderr)
            check = subprocess.run([sys.executable, str(ROOT / "tools" / "aggregate_runs.py"),
                                    "--check", str(out)], capture_output=True, text=True)
            self.assertEqual(check.returncode, 0, check.stdout)
            payload = json.loads(out.read_text(encoding="utf-8"))
            payload["records"] = 1
            out.write_text(json.dumps(payload), encoding="utf-8")
            bad = subprocess.run([sys.executable, str(ROOT / "tools" / "aggregate_runs.py"),
                                  "--check", str(out)], capture_output=True, text=True)
            self.assertEqual(bad.returncode, 4)


if __name__ == "__main__":
    unittest.main()
