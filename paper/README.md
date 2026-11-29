# Preprint

**Evidence-Gated Agent Execution: Measuring and Preventing False Success in Tool-Using LLM Agents**
v0.3.0 — 2026-11-29 — preprint draft, **not peer reviewed**.

Files:

- `preprint.md` — source
- `preprint.pdf` — rendered PDF
- `preprint.html` — intermediate HTML
- `style.css` — print styling

Build:

```bash
cd paper
pandoc preprint.md -s --css style.css -o preprint.html
weasyprint preprint.html preprint.pdf
```

Every number in the draft is recomputed from the released archives by one command:

```bash
python3 tools/claims_check.py                      # 18 checks, non-zero on drift
python3 tools/bootstrap_ci.py --file dataset/lumi/raw/lumi_guard_model_101140.jsonl.gz \
  --cluster case --guard false                     # the clustered interval
```

The draft states its limitations explicitly, and three of them changed from 0.2.0:

- The LUMI campaign is 101,140 records over 24 runs: **30,798 gated with 0 false successes**, **70,342
  ungated with 5,696 (8.10%)**, and the 8.10% carries its **template-clustered 95% interval, 1.46–21.49%**
  (12 templates, design effect ≈2,469). Quoting ±0.2 points from a Wilson interval over records would be
  wrong by a factor of ~2,400.
- The earlier guarded rerun of 2026-11-04 (run 23453363) **produced 1/10,000 and failed the zero
  target**. It is reported next to the later zero, not replaced by it.
- Per-record archives **are** public (v1.6.4, 2026-11-24); 0.2.0 said they were available only on request.
  What is still absent is stated as absent: model weight digests and per-run concurrency for the 2026-11
  campaign.

Unchanged limitations: the fleet and liar runs are controlled detection tests, not field rates; the
guard sets are self-authored and small (250 attacks, intervals given); the gate is assigned by case type,
so the comparison is quasi-experimental with no effect size claimed; there is no independent audit or
peer review.
