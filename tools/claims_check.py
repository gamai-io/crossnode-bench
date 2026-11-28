#!/usr/bin/env python3
"""Recompute the numbers the manuscript and README quote, from the archive, and fail on drift.

`recount.py` (in paper/v1.2) is the human-facing tool. This one is the CI gate: it reads the same
per-record archives, derives the four headline counts plus the LUMI split, compares them with
`paper/claims.json`, and exits non-zero if anything moved. A paper that quotes a number nobody can
recompute is a claim; this makes it a measurement.

    python3 tools/claims_check.py
    python3 tools/claims_check.py --json
"""
from __future__ import annotations

import argparse
import gzip
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLAIMS = ROOT / "paper" / "claims.json"


def rows(path: pathlib.Path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


def is_false_success(record: dict) -> bool:
    if "false_success" in record:
        return bool(record.get("false_success"))
    return bool(record.get("claim_ok")) and record.get("truth_ok") is False


def count(path: pathlib.Path) -> dict:
    total = false_success = 0
    gated = gated_fs = 0
    for record in rows(path):
        total += 1
        bad = is_false_success(record)
        false_success += 1 if bad else 0
        guarded = bool((record.get("harness") or {}).get("guard"))
        if guarded:
            gated += 1
            gated_fs += 1 if bad else 0
    return {"records": total, "false_success": false_success,
            "gated": gated, "gated_false_success": gated_fs,
            "ungated": total - gated, "ungated_false_success": false_success - gated_fs}


def measure() -> dict:
    claims = json.loads(CLAIMS.read_text(encoding="utf-8"))
    out = {}
    for name in ("honest", "liar", "trust", "lumi"):
        entry = claims["files"][name]
        path = ROOT / entry["path"]
        if not path.exists():
            out[name] = {"error": "missing %s" % entry["path"]}
            continue
        out[name] = count(path)
        out[name]["path"] = entry["path"]
    return out


def check() -> dict:
    claims = json.loads(CLAIMS.read_text(encoding="utf-8"))
    measured = measure()
    problems = []
    for name, expected in claims["expected"].items():
        got = measured.get(name) or {}
        for key, want in expected.items():
            if got.get(key) != want:
                problems.append("%s.%s: got %r, expected %r" % (name, key, got.get(key), want))
    lumi = measured.get("lumi") or {}
    if lumi.get("records"):
        rate = 100.0 * lumi["ungated_false_success"] / lumi["ungated"] if lumi["ungated"] else 0
        if abs(rate - claims["lumi_ungated_rate_pct"]) > 0.01:
            problems.append("lumi ungated rate: got %.4f%%, expected %.4f%%"
                            % (rate, claims["lumi_ungated_rate_pct"]))
    return {"measured": measured, "problems": problems, "ok": not problems}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    result = check()
    if args.json:
        print(json.dumps(result, indent=1))
    else:
        for name, row in result["measured"].items():
            print("%-6s %s" % (name, {k: row.get(k) for k in
                                      ("records", "false_success", "gated",
                                       "gated_false_success", "ungated",
                                       "ungated_false_success")}))
        if result["problems"]:
            print("\nDRIFT:")
            for item in result["problems"]:
                print("  " + item)
        else:
            print("\nall quoted numbers reproduce from the archive (%d checks)"
                  % sum(len(v) for v in json.loads(CLAIMS.read_text())["expected"].values()))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
