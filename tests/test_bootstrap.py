"""Cluster bootstrap must widen the interval, and must refuse to invent a zero-event bound.

The LUMI campaign repeats 12 templates; a Wilson interval over 70,342 records says ±0.2 percentage
points and is wrong by a factor of ~2,400. These tests pin the arithmetic and the honesty rule: with no
events the bootstrap returns [0,0] and says so, instead of printing a confident bound.
"""
from __future__ import annotations

import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("boot", ROOT / "tools" / "bootstrap_ci.py")
boot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(boot)


def clusters(events_per_cluster: list[int], per_cluster: int = 100) -> dict[str, list[bool]]:
    return {f"c{i}": [True] * bad + [False] * (per_cluster - bad)
            for i, bad in enumerate(events_per_cluster)}


class Arithmetic(unittest.TestCase):
    def test_wilson_matches_known_values(self):
        low, high = boot.wilson(29, 30)
        self.assertAlmostEqual(low, 0.833, places=3)
        self.assertAlmostEqual(high, 0.994, places=3)

    def test_bootstrap_widens_when_clusters_disagree(self):
        data = clusters([0, 0, 0, 100, 100, 100])
        result = boot.bootstrap(data, iterations=500)
        naive_low, naive_high = boot.wilson(sum(sum(1 for v in c if v) for c in data.values()),
                                            sum(len(c) for c in data.values()))
        self.assertGreater(result["ci95_high"] - result["ci95_low"],
                           naive_high - naive_low)

    def test_bootstrap_is_deterministic(self):
        data = clusters([1, 2, 3, 4, 5])
        first = boot.bootstrap(data, iterations=200)
        second = boot.bootstrap(data, iterations=200)
        self.assertEqual(first, second)

    def test_zero_events_yield_a_degenerate_interval(self):
        result = boot.bootstrap(clusters([0, 0, 0]), iterations=200)
        self.assertEqual(result["ci95_low"], 0.0)
        self.assertEqual(result["ci95_high"], 0.0)

    def test_a_single_all_bad_cluster_is_one(self):
        result = boot.bootstrap(clusters([100]), iterations=100)
        self.assertEqual(result["ci95_high"], 1.0)


class Cli(unittest.TestCase):
    def test_the_lumi_file_produces_a_wider_cluster_interval(self):
        path = ROOT / "dataset" / "lumi" / "raw" / "lumi_guard_model_101140.jsonl.gz"
        if not path.exists():
            self.skipTest("LUMI archive not present")
        data = boot.load_clusters(path, "case", False)
        self.assertEqual(len(data), 12)
        result = boot.bootstrap(data, iterations=300)
        naive_low, naive_high = boot.wilson(
            sum(sum(1 for v in c if v) for c in data.values()),
            sum(len(c) for c in data.values()))
        self.assertGreater(result["ci95_high"] - result["ci95_low"],
                           10 * (naive_high - naive_low))


if __name__ == "__main__":
    unittest.main()
