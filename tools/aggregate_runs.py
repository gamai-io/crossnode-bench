#!/usr/bin/env python3
"""Aggregate several runs into one honest number, with an interval.

A single 10,000-record run with 0 false successes is not evidence that the rate is zero; it is
evidence that the rate is below roughly 1 in 3,000 at 95% confidence. Publishing "0" without that
sentence is the mistake this tool exists to prevent. It reads run reports, checks that they agree on
the gate and the models, computes the pooled false-success rate with a Wilson interval, and writes a
manifest whose hash can be cited.

    python3 tools/aggregate_runs.py results/**/report.json --out results/aggregate.json
    python3 tools/aggregate_runs.py --check results/aggregate.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import sys
import time

FORMAT = "crossnode-aggregate/1"


def wilson(successes: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - margin), min(1.0, centre + margin))


def load(paths: list[str]) -> list[dict]:
    runs = []
    for path in paths:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        if "records" not in data or "false_success" not in data:
            raise SystemExit("%s is not a run report (needs records and false_success)" % path)
        runs.append({"path": path, **{k: data.get(k) for k in
                                      ("records", "passed", "false_success", "runs", "tasks",
                                       "gate", "model", "label") if k in data}})
    return runs


def aggregate(runs: list[dict], label: str = "", gate: str = "") -> dict:
    records = sum(int(r["records"]) for r in runs)
    false_success = sum(int(r["false_success"]) for r in runs)
    low, high = wilson(false_success, records)
    gates = {str(r.get("gate") or "") for r in runs if r.get("gate")}
    models = {str(r.get("model") or "") for r in runs if r.get("model")}
    if len(gates) > 1:
        raise SystemExit("runs disagree on the gate: %s" % sorted(gates))
    if len(models) > 1:
        raise SystemExit("runs disagree on the model: %s" % sorted(models))
    return {
        "format": FORMAT,
        "taken": int(time.time()),
        "label": label,
        "gate": (sorted(gates)[0] if gates else gate),
        "model": (sorted(models)[0] if models else ""),
        "runs": len(runs),
        "records": records,
        "false_success": false_success,
        "rate_pct": round(100.0 * false_success / records, 4) if records else None,
        "rate_ci95_pct": [round(100 * low, 4), round(100 * high, 4)],
        "statement": ("%d false successes in %d records; 95%% Wilson interval %.3f%%–%.3f%%"
                      % (false_success, records, 100 * low, 100 * high)),
        "caveat": ("a zero count bounds the rate, it does not prove zero; effective sample size "
                   "may be smaller than the record count when records come from few prompt "
                   "templates"),
        "inputs": [{k: r.get(k) for k in ("path", "records", "false_success", "runs", "tasks")}
                   for r in runs],
    }


def manifest_hash(doc: dict) -> str:
    body = {k: v for k, v in doc.items() if k not in ("inputs", "manifest_hash")}
    body.pop("taken", None)
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
                          ).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("reports", nargs="*")
    ap.add_argument("--out", default="")
    ap.add_argument("--label", default="")
    ap.add_argument("--check", default="", help="recompute the hash of an aggregate file")
    args = ap.parse_args()
    if args.check:
        doc = json.loads(pathlib.Path(args.check).read_text(encoding="utf-8"))
        stored = doc.pop("manifest_hash", "")
        actual = manifest_hash(doc)
        print(json.dumps({"ok": stored == actual, "stored": stored[:16], "actual": actual[:16]},
                         indent=1))
        return 0 if stored == actual else 4
    if not args.reports:
        raise SystemExit("give at least one run report")
    doc = aggregate(load(args.reports), args.label)
    doc["manifest_hash"] = manifest_hash(doc)
    text = json.dumps(doc, indent=1, sort_keys=True) + "\n"
    if args.out:
        pathlib.Path(args.out).write_text(text, encoding="utf-8")
        print("wrote %s (%s)" % (args.out, doc["statement"]))
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
