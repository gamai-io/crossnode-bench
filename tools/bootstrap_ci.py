#!/usr/bin/env python3
"""Cluster bootstrap CI: the number the paper should quote, because templates are the clusters.

The LUMI runs repeat 12 prompt templates ~833 times each. A plain Wilson interval over 70,342 records
treats every repetition as independent evidence and produces an interval of roughly ±0.1 percentage
points — far narrower than the data can support. Resampling **clusters** (templates) instead answers the
question the reader actually has: if the template set were drawn differently, how much would the rate
move?

    python3 tools/bootstrap_ci.py --file dataset/lumi/raw/lumi_guard_model_101140.jsonl.gz \
        --cluster case --guard false
    python3 tools/bootstrap_ci.py --file ... --cluster prompt_sha --iterations 2000

Reported: point estimate, naive Wilson interval, cluster-bootstrap percentile interval, design effect
(bootstrap variance / binomial variance) and effective cluster count. Deterministic: fixed seed.
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import random
from pathlib import Path

Z = 1.959963984540054


def rows(path: Path):
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


def false_success(record: dict) -> bool:
    if "false_success" in record:
        return bool(record["false_success"])
    return bool(record.get("claim_ok")) and record.get("truth_ok") is False


def wilson(successes: int, n: int) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = successes / n
    denom = 1 + Z * Z / n
    centre = (p + Z * Z / (2 * n)) / denom
    margin = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / denom
    return (max(0.0, centre - margin), min(1.0, centre + margin))


def load_clusters(path: Path, cluster: str, guard: bool | None) -> dict[str, list[bool]]:
    out: dict[str, list[bool]] = {}
    for record in rows(path):
        if guard is not None:
            guarded = bool((record.get("harness") or {}).get("guard"))
            if guarded != guard:
                continue
        key = str(record.get(cluster) or "")
        if not key:
            continue
        out.setdefault(key, []).append(false_success(record))
    return out


def bootstrap(clusters: dict[str, list[bool]], iterations: int = 2000,
              seed: int = 20261128) -> dict:
    keys = sorted(clusters)
    rng = random.Random(seed)
    rates = []
    for _ in range(iterations):
        drawn = [rng.choice(keys) for _ in keys]
        bad = sum(sum(1 for value in clusters[k] if value) for k in drawn)
        total = sum(len(clusters[k]) for k in drawn)
        if total:
            rates.append(bad / total)
    rates.sort()
    low = rates[int(0.025 * len(rates))] if rates else 0.0
    high = rates[min(len(rates) - 1, int(0.975 * len(rates)))] if rates else 1.0
    return {"iterations": iterations, "ci95_low": low, "ci95_high": high,
            "median": rates[len(rates) // 2] if rates else 0.0}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True)
    ap.add_argument("--cluster", default="case")
    ap.add_argument("--guard", choices=("true", "false"), default=None)
    ap.add_argument("--iterations", type=int, default=2000)
    ap.add_argument("--deff", type=float, default=0.0,
                    help="assumed design effect, used only when there are zero events "
                         "(bootstrap cannot bound a zero count; state the assumption)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    guard = None if args.guard is None else args.guard == "true"
    clusters = load_clusters(Path(args.file), args.cluster, guard)
    total = sum(len(v) for v in clusters.values())
    bad = sum(sum(1 for value in v if value) for v in clusters.values())
    boot = bootstrap(clusters, args.iterations)
    naive_low, naive_high = wilson(bad, total)
    p = bad / total if total else 0.0
    # design effect: bootstrap variance vs the binomial variance the naive interval assumes
    boot_var = ((boot["ci95_high"] - boot["ci95_low"]) / (2 * Z)) ** 2
    binom_var = p * (1 - p) / total if total else 0.0
    result = {
        "format": "crossnode-bootstrap/1", "file": args.file, "cluster_by": args.cluster,
        "guard": args.guard if args.guard else "all",
        "clusters": len(clusters), "records": total, "false_success": bad,
        "rate_pct": round(100 * p, 4),
        "naive_ci95_pct": [round(100 * naive_low, 4), round(100 * naive_high, 4)],
        "cluster_ci95_pct": [round(100 * boot["ci95_low"], 4),
                             round(100 * boot["ci95_high"], 4)],
        "design_effect": round(boot_var / binom_var, 2) if binom_var else None,
        "effective_clusters": len(clusters),
        "zero_event_warning": (None if bad else
                               "cluster bootstrap cannot bound a zero count; the naive interval "
                               "assumes independence. Pass --deff with a design effect measured on "
                               "a comparable arm to get an assumption-based bound."),
        "assumption_bound_pct": ([0.0, round(100 * naive_high * math.sqrt(args.deff), 4)]
                                 if (bad == 0 and args.deff > 0) else None),
        "note": ("templates are the clusters; the naive interval assumes every repetition is "
                 "independent evidence"),
    }
    if args.json:
        print(json.dumps(result, indent=1))
    else:
        print("%s (%s=%d): %d/%d = %.2f%%" % (args.file.split("/")[-1], args.cluster,
                                              len(clusters), bad, total, 100 * p))
        print("  naive Wilson 95%%:   %.3f%% – %.3f%%" % tuple(result["naive_ci95_pct"]))
        print("  cluster 95%%:        %.3f%% – %.3f%%   (design effect %.1fx)"
              % (result["cluster_ci95_pct"][0], result["cluster_ci95_pct"][1],
                 result["design_effect"] or 0))
        if result["zero_event_warning"]:
            print("  NOTE: " + result["zero_event_warning"])
        if result["assumption_bound_pct"]:
            print("  assumption bound (deff %.1f): 0 – %.3f%%"
                  % (args.deff, result["assumption_bound_pct"][1]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
