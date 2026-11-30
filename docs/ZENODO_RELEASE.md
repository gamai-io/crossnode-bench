# Publishing a version to Zenodo

The concept DOI is **10.5281/zenodo.23920505**; every version gets its own DOI under it. The tag and the GitHub
release already exist for **v1.7.0**; this file is the deposit step.

`tools/zenodo_deposit.py` needs `ZENODO_TOKEN` with `deposit:write` and `deposit:actions`. On 2026-11-30 the
token was **not present** on this machine or on Oracle (`env | grep ZENODO` empty, no file found), so the deposit
could not be made. Everything below is prepared and checked up to the first command that needs the token.

```bash
export ZENODO_TOKEN=...                        # https://zenodo.org/account/settings/applications/tokens/new
python3 tools/zenodo_deposit.py --check         # token OK; existing depositions visible

# 1. open the next version of the existing concept (keeps the concept DOI)
python3 tools/zenodo_deposit.py --new-version 23920505 --metadata .zenodo.json

# 2. upload the artifact and the paper
python3 tools/zenodo_deposit.py --upload \
    /tmp/crossnode-bench-1.7.0.tar.gz paper/preprint.pdf EVIDENCE.md SPEC.md

# 3. publish (assigns the version DOI)
python3 tools/zenodo_deposit.py --publish --yes
```

After publishing, put the new version DOI in `README.md` (the "Latest: v1.7.0" line) and in
`paper/v1.2/EVIDENCE_LINKS.md`.

## What was prepared and verified on 2026-11-30

| item | state |
|---|---|
| `.zenodo.json` | version **1.7.0**, description opens with what changed (tested scorer, `--verify-report`) |
| artifact | `git archive v1.7.0` → `/tmp/crossnode-bench-1.7.0.tar.gz`, 6,374,134 bytes, built from the tagged commit |
| tag / release | `v1.7.0` exists on the remote and has a GitHub release |
| deposit tool | supports `--new-version`, so the release stays under the concept DOI instead of creating a second concept |
| token | **missing** — the only blocker |

## Why this is a document and not a published DOI

A version DOI that does not exist is worse than a missing one: the README would cite a permanent identifier
that resolves to nothing. The honest state is "tagged and released on GitHub, deposit prepared, token missing",
which is what this file records.
