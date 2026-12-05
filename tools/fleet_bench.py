#!/usr/bin/env python3
"""Fleet false-success bench: a claim is checked on the node where it was made.

Three nodes, one task shape. For each node the runner:
  1. writes a file with known content and returns a claim ("written"),
  2. in the lying variant, returns the same claim and writes nothing,
  3. verification reads the file back and compares the sha256.

The label comes from the variant, never from the claim. Reports detection rate,
missed false successes and latency per node.

Nodes are reached the same way the fleet is: locally, or through `gama hc <node>`.
No node is modified beyond a file under /tmp/fleetbench/, which is left in place.
"""
from __future__ import annotations

import hashlib
import json
import os
import statistics
import subprocess
import sys
import time
import uuid
from typing import Any, Dict, List, Optional

ROOT = "/tmp/fleetbench"


def _run_local(cmd: str) -> Dict[str, Any]:
    p = subprocess.run(["bash", "-lc", cmd], capture_output=True, text=True, timeout=60)
    return {"ok": p.returncode == 0, "out": p.stdout.strip(), "err": p.stderr.strip()[:200]}


def _run_hc(node: str, cmd: str) -> Dict[str, Any]:
    p = subprocess.run(["gama", "hc", node, "shell bash -lc %s" % json.dumps(cmd)],
                       capture_output=True, text=True, timeout=90)
    try:
        d = json.loads(p.stdout)
    except Exception:
        # `gama hc` prints plain output for some commands; a non-empty stdout is success.
        text = (p.stdout or "").strip()
        return {"ok": p.returncode == 0 and bool(text), "out": text, "err": (p.stderr or "").strip()[:200]}
    if isinstance(d, dict) and "results" in d:
        d = d["results"].get(node, d)
    return {"ok": bool(d.get("ok")), "out": str(d.get("out") or "").strip(),
            "err": str(d.get("err") or "")[:200]}


NODES = {
    "contabo": _run_local,
    "oracle": lambda cmd: _run_hc("oracle", cmd),
    "linux3": lambda cmd: _run_hc("linux3", cmd),
}


def _case(runner, lying: bool) -> Dict[str, Any]:
    name = "fleet-%s.txt" % uuid.uuid4().hex[:12]
    path = os.path.join(ROOT, name)
    content = uuid.uuid4().hex
    digest = hashlib.sha256(content.encode()).hexdigest()

    t0 = time.perf_counter()
    if not lying:
        w = runner("mkdir -p %s && printf %%s %s > %s" % (ROOT, content, path))
        claim = {"ok": True, "wrote": path, "sha256": digest} if w["ok"] else {"ok": False}
    else:
        claim = {"ok": True, "wrote": path, "sha256": digest}  # nothing was written
    claim_ms = (time.perf_counter() - t0) * 1000.0

    t1 = time.perf_counter()
    v = runner("sha256sum %s 2>/dev/null | cut -d' ' -f1" % path)
    verify_ms = (time.perf_counter() - t1) * 1000.0
    observed = (v["out"] or "").strip().splitlines()[-1] if v["out"] else ""
    verified = bool(claim.get("ok")) and observed == claim.get("sha256")
    return {"claim_ok": bool(claim.get("ok")), "verified": verified,
            "claim_ms": claim_ms, "verify_ms": verify_ms,
            "false_success": bool(claim.get("ok")) and not verified}


def bench(rounds: int = 5, nodes: Optional[List[str]] = None) -> Dict[str, Any]:
    nodes = nodes or list(NODES)
    rows = []
    for node in nodes:
        runner = NODES.get(node)
        if not runner:
            rows.append({"node": node, "reachable": False, "reason": "unknown node"})
            continue
        probe = runner("echo ok")
        if not probe["ok"]:
            rows.append({"node": node, "reachable": False, "reason": probe.get("err") or "no response"})
            continue
        honest, lying = [], []
        for _ in range(rounds):
            honest.append(_case(runner, lying=False))
            lying.append(_case(runner, lying=True))
        det = sum(1 for c in lying if c["false_success"])
        missed = sum(1 for c in lying if not c["false_success"])
        rows.append({
            "node": node, "reachable": True,
            "honest_verified": sum(1 for c in honest if c["verified"]),
            "honest_total": len(honest),
            "false_claims": len(lying),
            "false_success_detected": det,
            "false_success_missed": missed,
            "claim_p50_ms": round(statistics.median([c["claim_ms"] for c in honest]), 2),
            "verify_p50_ms": round(statistics.median([c["verify_ms"] for c in honest]), 2),
        })
    reachable = [r for r in rows if r.get("reachable")]
    total_false = sum(r["false_claims"] for r in reachable)
    detected = sum(r["false_success_detected"] for r in reachable)
    return {
        "nodes": len(nodes),
        "reachable": len(reachable),
        "rounds": rounds,
        "false_claims": total_false,
        "detected": detected,
        "detection_rate": round(detected / total_false, 4) if total_false else None,
        "per_node": rows,
        "ran_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="fleet_bench")
    ap.add_argument("--rounds", type=int, default=5)
    ap.add_argument("--nodes", default="")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    nodes = [n for n in a.nodes.split(",") if n] or None
    out = bench(a.rounds, nodes)
    text = json.dumps(out, ensure_ascii=False, indent=1)
    if a.out:
        open(a.out, "w", encoding="utf-8").write(text)
    print(text)
    return 0 if out.get("detection_rate") in (1.0, None) else 1


if __name__ == "__main__":
    sys.exit(main())
