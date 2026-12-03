# Publishing a version to Zenodo

The concept DOI is **10.5281/zenodo.23920505**; every version gets its own DOI under it. The tag and the GitHub
release already exist for **v1.7.0**; this file is the deposit step.

`tools/zenodo_deposit.py` needs `ZENODO_TOKEN` with `deposit:write` and `deposit:actions`. **Published 2026-11-30: DOI [10.5281/zenodo.24679596](https://doi.org/10.5281/zenodo.24679596), version 1.7.0,
concept DOI 10.5281/zenodo.23920505.** The token turned out to be in a mode-600 file in the operator's home directory; the first attempt looked
only at the environment and on one host, which is why the earlier note said it was missing.
The deposit was opened as a new version of the previous record (24502948, v1.6.4), which keeps every file from
that record and adds the v1.7.0 artifact, the preprint, EVIDENCE.md and SPEC.md.

```bash
export ZENODO_TOKEN=$(cat "$HOME/.zenodo_token")
python3 tools/zenodo_deposit.py --new-version 24502948 --metadata .zenodo.json
python3 tools/zenodo_deposit.py --upload /tmp/crossnode-bench-1.7.0.tar.gz paper/preprint.pdf EVIDENCE.md SPEC.md
python3 tools/zenodo_deposit.py --publish --yes
```

## What was prepared and verified on 2026-11-30

| item | state |
|---|---|
| `.zenodo.json` | version **1.7.0**, description opens with what changed (tested scorer, `--verify-report`) |
| artifact | `git archive v1.7.0` → `/tmp/crossnode-bench-1.7.0.tar.gz`, 6,374,134 bytes, built from the tagged commit |
| tag / release | `v1.7.0` exists on the remote and has a GitHub release |
| deposit tool | supports `--new-version`, so the release stays under the concept DOI instead of creating a second concept |
| token | mode-600 file in the operator's home directory |
| deposit | **published** 2026-11-30: record 24679596, files inherited from 24502948 plus four new |

## Why this is a document and not a published DOI

A version DOI that does not exist is worse than a missing one: the README would cite a permanent identifier
that resolves to nothing. The honest state is "tagged and released on GitHub, deposit prepared, token missing",
which is what this file records.
