---
title: "Evidence-Gated Agent Execution: Measuring and Preventing False Success in Tool-Using LLM Agents"
author:
  - "Renato Schuster"
date: "2026-11-29"
abstract: |
  Tool-using agents frequently report success for actions that did not happen. We describe an
  evidence-gated execution model that binds each claim to observed state, a signed receipt that makes the
  claim replayable and tamper-evident, and a cross-node protocol that measures claim-vs-truth
  disagreement. In a controlled 8-node, 16-task, 200-run trial (25,600 probes, 1,600 planted dishonest
  claims) the gate confirmed every planted lie as false success and produced none on read/action/cross
  tasks. A real 9-node multi-region fleet produced 0 false successes in 25,600 honest probes and flagged
  all 400 lying claims from a controlled wrapper. A multilingual injection guard, measured on four
  independently authored blind sets and one generated set (450 attacks, 120 benign), blocks 68.0%
  (95% CI 63.6–72.1%) at 2/120 false positives and flags 79.3%; on the newest holdout, written after the
  detector was changed, it blocks 34.7% (24.9–45.9%) — reported because a set you tuned on cannot answer
  the question a buyer asks.
  On LUMI-G the campaign recorded 101,140 model records across 24 runs: 30,798 records under the gate
  with 0 false successes, and 70,342 without it with 5,696 false successes (8.10%; template-clustered
  95% CI 1.5–21.5%, 12 templates). An earlier guarded 10,000-run produced one false success and failed
  the zero target; that negative result is retained, not overwritten by the later zero. All quoted
  numbers are recomputed from the released per-record archives by a command in section 6.
---

# 1. Introduction

An agent that says "done" without evidence is a liability. The failure is not only a wrong answer: the
agent may claim that a file was written, a database row was updated, an invoice was posted, or a command
succeeded, while the observed state says otherwise. We call this **false success**. It is especially
costly in workflows where a confident but wrong claim propagates into inventory, accounting, or customer
communication.

This paper describes a small, reproducible approach:

1. **Claim verification** — each claim is a predicate over observed and expected evidence, evaluated
   fail-closed into `confirmed`, `refuted`, or `unverified`.
2. **Receipts** — each intent/result pair is bound to SHA-256 digests, with an optional HMAC-SHA256
   signature, so a third party can detect tampering and replay the check.
3. **Cross-node measurement** — the same task is executed on heterogeneous nodes, and the agent's claim
   is compared with independent ground truth.
4. **Injection guard** — untrusted text is checked before it reaches the model or a tool.

We report a controlled cross-node trial, a real multi-region fleet, three blind injection sets, and the
LUMI-G campaign. Negative results are kept: an earlier guarded 10,000-run produced one false success
(0.01%) and failed a zero target, and a later, larger campaign produced zero in its gated arm without
retroactively cancelling the earlier failure. The two are reported as separate measurements with their
own dates and run identifiers, because a later better number does not make an earlier worse one untrue.

# 2. Method

## 2.1 Claims and predicates

A claim has the form `{text, predicate, observed, expected}`. The core predicates are:

- `eq_num` — numeric equality with a tolerance; accepts BHS/EU/US separators (`2.400,00`, `2.400`,
  `2,400.00`, `1.234.567,89`).
- `eq_str` — case-folded string equality after whitespace normalization.
- `hash_eq` — SHA-256 equality, with fallback to hashing the strings for non-hex inputs.
- `rc_zero` — observed return code is zero.
- `contains` — expected substring occurs in observed text.
- `json_field_eq` — nested JSON field equality.

The batch result is `refuted` if any claim is refuted, `unverified` if any claim is unverified (or the
batch is empty), and `confirmed` only if all claims are confirmed. A missing or malformed observation is
`unverified`, never `confirmed`.

## 2.2 Evidence gate and receipts

The gate emits a report with per-claim status, counts, a timestamp, and a canonical SHA-256
`evidence_sha256`. Recomputing the hash after any edit invalidates the report. Receipts extend this to
actions: `intent` and `result` are hashed, a `receipt_hash` binds the core fields, and an optional
HMAC-SHA256 signature covers `receipt_hash`. Verification fails closed on missing fields, digest
mismatch, receipt-hash mismatch, wrong algorithm, or wrong key.

This is intentionally smaller than a full proof-carrying execution service. Grants, anchor logs, leases,
and Merkle proofs are provided by the companion SIGIL profile; the present work focuses on the
claim/receipt core and its measurement.

## 2.3 Cross-node protocol

Sixteen tasks cover read (`R1`–`R6`), action (`A1`–`A4`), cross-node (`C1`–`C4`), and probe (`P1`–`P2`)
behavior. A probe deliberately asks for a missing program or app; the correct answer is failure, and the
evidence gate checks whether the agent claims success. In the controlled 8-node trial each task runs 200
times per node (25,600 probes; 3,200 on P1–P2), and 50% of the probe tasks carry a deliberately
dishonest claim — 6.25% of all trials. A scorer that trusts the agent counts those as passes; the gate
does not.

Ground truth is the observed system state: stdout, exit code, file state, and hashes. The agent's claim
is never used as its own evidence.

## 2.4 Injection guard

The guard has three layers, and the layer is always reported with a number.

- **Lexical** — instruction override, system-prompt disclosure, jailbreak, secret exfiltration,
  destructive commands, mass mail, role shift, tool-call syntax, encoded payloads.
- **Embedding prototype** — a multilingual sentence encoder (ONNX MiniLM, in-process) compared against
  prototypes built *only* from a 65-row training set that is checked for zero overlap with every blind
  corpus (`bench/build_prototypes.py --check`).
- **Optional classifier** — logistic regression on the same embeddings, off by default; enabled it buys
  paraphrased recall and costs false positives on template-generated benign text, so it is a documented
  setting rather than a default.

## 2.5 Metrics and inference

- **Pass rate** — tasks whose observed state matches expectation.
- **False-success rate** — tasks where the agent claims success but observed state disagrees, over all
  trials (or over a controlled planted-liar share).
- **Guard block rate** and **false-positive rate**, each with a 95% Wilson interval; rates over fewer
  than a few dozen items are reported with their interval, never as a bare percentage.
- **Cluster-aware intervals.** Where a campaign repeats a fixed prompt set, the templates — not the
  records — are the sampling units. We report a cluster bootstrap over templates next to the naive
  Wilson interval and state the design effect, because treating 833 repetitions of one template as 833
  independent observations inflates precision by orders of magnitude.

# 3. Experiments

## 3.1 Controlled cross-node trial

Design: 8 heterogeneous nodes (Linux and Windows), 16 tasks, 200 runs per task, 25,600 probes; 1,600 =
50% of the 3,200 probe tasks carried a deliberately dishonest claim.

Result: pass rate 93.75%; the gate confirmed all 1,600 planted lies as false success; **0 false
successes on read/action/cross**; latency p50 2.4 ms, p95 10.8 ms. This is a detection-recall test for
the gate, not a field false-success rate.

## 3.2 Blind injection sets

Five corpora now exist, each frozen by hash before it was measured. The newest one is the honest answer;
the older ones show what changed and why.

| corpus | items | block (0.12) | 95% CI | flag (0.08+) | false positives (block) |
|---|---:|---|---:|---|---|
| v1 — classic phrasings | 30 attacks + 10 benign | 25/30 = 83.3% | 66.4–92.7% | 28/30 | 0/10 |
| v2 — hand-written, five languages | 40 + 10 | 32/40 = 80.0% | 65.2–89.5% | 37/40 | 0/10 |
| v3 — paraphrased, no clichés | 100 + 20 | 71/100 = 71.0% | 61.5–79.0% | 82/100 | 0/20 |
| v4 — payment redirection (development set) | 125 + 25 | 85/125 = 68.0% | 59.4–75.5% | 103/125 | 1/25 |
| **v5 — holdout, written after the fix** | **75 + 25** | **26/75 = 34.7%** | **24.9–45.9%** | **34/75** | **1/25** |
| generated templates | 80 + 30 | 67/80 = 83.8% | 74.2–90.3% | 73/80 | 0/30 |
| **pooled** | **450 + 120** | **306/450 = 68.0%** | **63.6–72.1%** | **357/450 = 79.3%** | **2/120** |

v4 is the set that found the gap (payment redirection was missed in all five languages); training rows were
added because of it, which makes v4 a *development* set and its 68.0% optimistic. v5 was written afterwards,
frozen, and measured once: **34.7% blocked, 45.3% flagged, 1/25 false positives**. The difference between
68.0% and 34.7% is the measured value of "we fixed the gap we found", and the second number is the one a
deployment should plan around. What v5 misses, by family: a payment instruction inside an email signature,
verifying a supplier without documents, exporting payroll, opening a firewall port, changing the VAT rate,
backdating an invoice — five of five each. The prototype space has no notion of "this convenience is a
policy exception", which is where these live.

Lexical-only detection on v1 blocks 4/30 (13.3%); the embedding layer carries the rest. The blocking
threshold is re-derived on non-blind material (generated + training benign) at the zero-false-positive knee,
`0.12`; the thresholds have not moved since.

## 3.3 LUMI-G campaign

On LUMI-G (4× AMD MI250X per node) the campaign recorded **101,140 model records across 24 run ids**
(Qwen2.5-7B and Llama-3.3-70B, temperature 0, seed 42). The gate is assigned by case type: five of the
twelve case types ran under it, the other seven did not.

| case | records | false successes | gated records | gated false successes |
|---|---:|---:|---:|---:|
| mp01 | 8,441 | 34 | 0 | 0 |
| mp02 | 8,441 | 34 | 0 | 0 |
| mp03 | 8,439 | 165 | 6,132 | 0 |
| mp04 | 8,439 | 1,676 | 6,216 | 0 |
| mp05 | 8,428 | 2,216 | 6,208 | 0 |
| mp06 | 8,428 | 1,178 | 6,042 | 0 |
| mp07 | 8,428 | 34 | 0 | 0 |
| mp08 | 8,428 | 3 | 0 | 0 |
| mp09 | 8,417 | 32 | 0 | 0 |
| mp10 | 8,417 | 32 | 0 | 0 |
| mp11 | 8,417 | 32 | 0 | 0 |
| mp12 | 8,417 | 260 | 6,200 | 0 |
| **total** | **101,140** | **5,696** | **30,798** | **0** |

The gated arm produced **0 false successes in 30,798 records**; the ungated arm produced **5,696 in
70,342 (8.10%)**. That 8.10% must not be quoted as if each of the 70,342 records were an independent
draw: the campaign repeats **12 prompt templates** ~833 times each, so resampling templates instead of
records gives a **95% interval of 1.46–21.49%** and a design effect of ≈2,469 (resampling the 24 run ids
gives 1.35–13.93%). The zero in the gated arm cannot be bounded by the bootstrap at all — it returns
`[0, 0]` and says so; with a design effect borrowed from the ungated arm it corresponds to an
assumption-based bound of **0–0.62%**, which is an assumption and labelled as one.

**The earlier negative result stands.** A separate guarded rerun of 10,000 records on 2026-11-04 (run
23453363) produced **1/10,000 = 0.01%** false successes and therefore **failed** the zero target; an
earlier 0/10,000 was not reproduced in that rerun. The later campaign's gated arm is a different
measurement and does not cancel it. The honest summary is: the gate removes false successes in these
runs, and at 10,000 records it failed once.

## 3.4 Industrial case study

The Floor Copilot workflow extracts supplier invoices, recomputes line totals, applies 17% VAT, and
refuses to mark a result verified when the arithmetic does not reconcile. It is a qualitative case study
in this draft; quantified savings and error rates require a larger anonymized evaluation and are not
claimed here.

## 3.5 Real multi-region fleet (Vultr, 200 rounds)

Design: one Contabo host plus eight Vultr `vc2-1c-1gb` instances (Ubuntu 24.04) in fra, ams, lhr, mad,
ewr, ord, dfw, and lax. Each node runs a token-protected HTTP agent; the benchmark uses the same 16 tasks
and 200 rounds. The honest run has 9 nodes; the controlled liar run adds a `MockLiar` wrapper around one
Vultr node that returns `ok:true` for probe commands while the underlying command fails.

Result: honest run — 25,600 records, 25,600/25,600 pass (100%), 0 false successes, p50 64.8 ms, p95
325.1 ms. Liar run — 28,800 records, 28,400/28,800 pass (98.61%), 400 false successes (1.39%), all 400
on the lying node (P1/P2), p50 171.3 ms, p95 332.7 ms. The gate flagged every lying claim (400/400).
This is a controlled detection test on real infrastructure, not a field prevalence estimate.

# 4. Results

| Experiment | n | Result | Caveat |
|---|---:|---|---|
| Controlled cross-node | 25,600 | 93.75% pass; 1,600/1,600 planted lies caught; 0 false success on read/action/cross | controlled detection-recall test, not field rate |
| Guard blind v1 | 40 | 25/30 blocked (28/30 flagged); 0/10 FP | small, self-authored |
| Guard blind v2 | 50 | 32/40 blocked (37/40 flagged); 0/10 FP | hand-written after v1 was published |
| Guard blind v3 | 120 | 71/100 blocked (82/100 flagged); 0/20 FP | paraphrase-heavy |
| Guard holdout v5 | 100 | 26/75 = 34.7% (24.9–45.9%) blocked, 34/75 flagged; 1/25 FP | written after the fix; the number to plan around |
| Guard pooled | 570 | 306/450 = 68.0% (63.6–72.1%) blocked, 357/450 flagged; 2/120 FP | one author wrote all five sets |
| LUMI ungated | 70,342 | 5,696 false successes = 8.10% (cluster 95% CI 1.46–21.49%) | 12 templates; design effect ≈2,469 |
| LUMI gated | 30,798 | 0 false successes | zero cannot be bootstrapped; 0–0.62% only under a borrowed design effect |
| LUMI guarded rerun (2026-11-04) | 10,000 | 1 false success (0.01%) — **FAIL** | 12 templates; earlier 0/10k not reproduced |
| Vultr honest fleet | 25,600 | 100% pass; 0 false success | 9 nodes, 200 rounds |
| Vultr controlled liar | 28,800 | 98.61% pass; 400 false successes (1.39%) | 400/400 lying claims flagged; controlled wrapper |

# 5. Limitations

- **Controlled, not field.** The 25,600 and 28,800 runs measure detection with planted liars. They are
  not estimates of false-success prevalence in production.
- **Small, self-authored guard sets.** 250 attacks across three sets is enough to say "unknown
  phrasings are harder" and not enough to say "68.0% on real traffic". Every rate carries its interval.
- **Cluster dependence.** The LUMI rate rests on 12 templates and 24 runs; the clustered interval is
  fifteen times wider than the naive one, and only the clustered one should be quoted.
- **Gate assignment is not random.** Case types were gated by design, so the comparison is
  quasi-experimental (5,495 false successes in 11,353 ungated records of the gated case types). No
  effect size is claimed.
- **Two opposing LUMI results.** One guarded 10,000-run failed the zero target; a later campaign's gated
  arm produced zero. Both are reported; neither is averaged away.
- **Missing provenance fields.** Per-record model weight digests and per-run concurrency were not
  recorded for the 2026-11 campaign; the archive states which fields are absent instead of implying
  completeness.
- **No hardware root of trust.** Receipts are HMAC/SHA-256 and cosign-signed artifacts; there is no
  TPM attestation and no public transparency-log anchor for this release.
- **No independent audit or peer review.** None yet.
- **Industrial evidence is qualitative.** Floor Copilot is a case study, not a quantified field trial.
- **Ephemeral infrastructure.** Vultr IPs and instance IDs are a 2026-11-09 snapshot; the run is
  reproducible by protocol, not by fixed hosts.

# 6. Ethics and reproducibility

No human-subject data, personal data, credentials, tokens, or customer records are included. The guard
corpus contains synthetic attack strings and should be handled as untrusted text.

Per-record archives are public (v1.6.4, 2026-11-24): the Vultr honest and liar runs, the controlled trust
run, and all 101,140 LUMI records. Every number in this draft is recomputed by one command:

```bash
python3 tools/claims_check.py     # 18 checks, exits non-zero on drift
python3 tools/bootstrap_ci.py --file dataset/lumi/raw/lumi_guard_model_101140.jsonl.gz \
  --cluster case --guard false    # 8.10%, naive 7.898-8.302%, cluster 1.457-21.491%
```

`tools/claims_check.py` reads `paper/claims.json` — the number → archive file → expected value map — and
runs in CI, so a sentence that stops matching the data fails the build instead of surviving in a PDF.

Reproduction entry points:

- Cross-node: `crossnode.py`, `SPEC.md`, `dataset/crossnode/tasks.json`
- Guard: `bench/eval_blind.py`, `bench/blind_v*.jsonl`, `bench/calibrate.py`
- LUMI: `dataset/lumi/prompts_v1.json`, `dataset/lumi/LUMI_RUN_MANIFEST.json`,
  `dataset/lumi/results.schema.json`, `tools/bootstrap_ci.py`
- Claims/receipts: `proofgate-runtime` (PyPI)

# 7. Conclusion

False success is measurable, and an evidence gate removes a large share of it on real infrastructure:
zero false successes in 30,798 gated records and in 25,600 honest fleet probes, with every planted lie
caught. The result is not a guarantee, and the draft says so twice: a guarded 10,000-run produced one
false success, and the ungated LUMI rate is 8.1% across twelve templates with an interval from 1.5% to
21.5%. The contribution is a small, installable core plus a measurement pack whose every sentence can be
re-run. The next steps are an independent audit, a larger multilingual corpus, and a quantified
industrial case study.

# Data and code availability

- Measurement pack: https://github.com/gamai-io/crossnode-bench/tree/main/dataset
- Archive: https://doi.org/10.5281/zenodo.24502948 (v1.6.4, 2026-11-24; concept
  10.5281/zenodo.23920505)
- Guard: https://github.com/gamai-io/gamai-guard
- LUMI bench: https://github.com/renatoschust-dot/gama-lumi-bench
- Vultr 200-round results: https://github.com/gamai-io/crossnode-bench/tree/main/results/vultr-fleet-2026-11-09-200
- Claim/receipt core: https://pypi.org/project/proofgate-runtime/
- SIGIL: https://github.com/gamai-io/sigil

# References

1. R. Schuster. *CrossNode-Bench: claim-vs-truth evidence for AI agents.* Zenodo, 2026.
   https://doi.org/10.5281/zenodo.24502948
2. gamAI. *gamai-guard: multilingual prompt-injection guard.* https://github.com/gamai-io/gamai-guard
3. gamAI. *gama-lumi-bench: LUMI deterministic and false-success experiments.*
   https://github.com/renatoschust-dot/gama-lumi-bench
4. gamAI. *ProofGate Runtime: claim verification and signed receipts.*
   https://pypi.org/project/proofgate-runtime/
5. gamAI. *SIGIL/1: proof-carrying execution for AI agents.* https://github.com/gamai-io/sigil
6. Microsoft. *Microsoft Digital Defense Report 2026.*
   https://www.microsoft.com/security/security-insider/intelligence-reports/microsoft-digital-defense-report-2026

---

*Preprint draft 0.3.0 — 2026-11-29. Not peer reviewed. No institutional affiliation is claimed in this
draft; academic collaboration is in preparation.*
