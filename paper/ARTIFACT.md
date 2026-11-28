# Artifact description

**CrossNode-Bench: claim-vs-truth evidence for AI agents** — artifact for the manuscript
*Evidence-Gated Agent Execution: Measuring and Preventing False Success in Tool-Using LLM Agents*.

Zenodo DOI: concept `10.5281/zenodo.23920505`, version DOI in `.zenodo.json` (v1.6.4).
Preprint: `paper/preprint.pdf` (v0.2.0, **not peer reviewed** — said here, not in a footnote).

## What is in the archive

| file | rows / size | what it is |
|---|---|---|
| `results/vultr-fleet-2026-11-09-200/honest/evidence.jsonl.gz` | 25,600 | 9-node Vultr fleet, 200 runs; every record carries the agent's claim and an independent probe return |
| same, `liar/` | 28,800 | controlled liar (`MockLiar`): 400 planted false successes, used as a detection test, **not** a field rate |
| `dataset/lumi/raw/trust_evidence_25600.jsonl.gz` | 25,600 | controlled cross-node run with 1,600 planted false successes |
| `dataset/lumi/raw/lumi_guard_model_101140.jsonl.gz` | 101,140 | LUMI-G campaign, 24 run ids, 4× MI250X: 30,798 records under the gate (0 false successes) and 70,342 without it (5,696 = 8.10%) |
| `dataset/evidence_chained.jsonl.gz` + `manifest.json` | 12,344 | SHA-256 chained set, Merkle root `eda02d9cd4ff14d594d144c2d319bb3a3d1ea16569638238be14779da3d11d2d`; used for integrity only, no percentage quoted over it |
| `lumi_prompts_v1.json`, `LUMI_RUN_MANIFEST.json` | 12 | the exact prompt set (sha256 matches `prompt_sha` 12/12) and per-run configuration (model, temperature 0, seed 42) |
| `gate.rego` | — | the OPA gate used to decide, per case type, whether a record runs under evidence gating |

## How to check every number

```bash
# human-facing recount (prints the manuscript tables)
python3 paper/v1.2/recount.py --honest results/vultr-fleet-2026-11-09-200/honest/evidence.jsonl.gz \
  --liar results/vultr-fleet-2026-11-09-200/liar/evidence.jsonl.gz \
  --trust dataset/lumi/raw/trust_evidence_25600.jsonl.gz \
  --lumi dataset/lumi/raw/lumi_guard_model_101140.jsonl.gz

# CI gate: recomputes the twelve quoted numbers and fails on drift
python3 tools/claims_check.py
```

`tools/claims_check.py` reads `paper/claims.json` (the number → file → expected value map) and is run in
CI, so a sentence that stops matching the data fails the build instead of surviving in a PDF.

## The interval nobody should quote

The LUMI campaign repeats **12 prompt templates**. A Wilson interval over 70,342 records says
`8.10% ± 0.2 pt`, which assumes every repetition is independent evidence — it is not.

```bash
python3 tools/bootstrap_ci.py --file dataset/lumi/raw/lumi_guard_model_101140.jsonl.gz \
  --cluster case --guard false
# 8.10% naive Wilson 7.898–8.302%
#       cluster 95%    1.457–21.491%   (design effect 2469x)
```

Resampling templates instead of records gives **1.5–21.5%**, and a design effect of ~2,469. That is the
honest interval for "how much would this move if the template set were drawn differently", and it is why
the manuscript should say *the ungated arm produced false successes at 8.1% across 12 templates*, not
"8.10%".

For the gated arm (**0 events in 30,798 records over 5 clusters**) the bootstrap cannot bound a zero
count — it returns `[0, 0]` and says so; a `--deff` from a comparable arm yields an assumption-based
bound (`0 – 0.62%` for deff 2469), labelled as an assumption.

## What this artifact does not claim

- **No field false-success rate.** The Vultr liar and the trust runs are controlled: the false successes
  were planted, and they measure detection, not what agents do in the wild.
- **No effect size.** The case-level comparison (5,495 false successes in 11,353 ungated records of the
  gated case types) is quasi-experimental; the gate is assigned by case type, so it is not a randomized
  result.
- **Duplicate prompts.** The 10,000-record runs use 12 prompt templates repeated ~833 times, so the
  effective sample size is 12 templates — stated in the dataset README and not corrected by arithmetic.
- **Hardware and signatures.** Per-record model weight digests are missing for the 2026-11 campaign
  (listed in `LUMI_RUN_MANIFEST.json`), there is no hardware root of trust, and the release is signed
  with cosign keyless + in-toto attestations but not anchored in a public transparency log.
- **Peer review.** None yet.

## Reproducing the environment

`SPEC.md` (v1.2.2), `schemas/`, `crossnode.py` (harness), `gate.rego` (OPA gate), `runs/` and
`RELEASE_v1.6.4.md` are sufficient to rebuild the pipeline. What cannot be reproduced here is the LUMI
campaign itself: the allocation window closed and the container digests are recorded but not re-runnable
without a new allocation (planned: January 2027 window, see the grant plan).
