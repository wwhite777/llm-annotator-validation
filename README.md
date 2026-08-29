# Agreement between two sessions of one model is not validation

![Cross-family agreement collapse](figures/fig1_crossfamily.png)

**Two sessions of the same language model agreed at κ = 0.865 — comfortably
"substantial" by every convention. A model from a different family, given the
byte-identical instruction and the identical text, agreed at κ ≈ 0.38 and found
three times as many positives.**

This repository contains the code, data and verification harness for a
methodological study of what happens when a language model is used to screen
scientific literature — and of what the usual evidence for its reliability
actually establishes.

---

## The short version

Suppose you want to count how often papers in a field report something. The
modern approach is to have a language model read them and classify. To show the
classification is trustworthy, the standard move is to run the model twice and
report how often the two runs agree.

We did that, on a task chosen because it looked almost mechanical: **does this
paper state a total (say, memory used) and break it into named parts that add up
to that total?** It is stated or it is not; the parts are named or they are not;
the arithmetic closes or it does not.

Two blind sessions of one model agreed 93% of the time, κ = 0.865. On the
strength of that we were ready to report a measurement.

Then we gave the same 59 papers, the same rule character-for-character, and the
same text files to a model from a **different** family.

| | two sessions, one model | across model families |
|---|---|---|
| Cohen's κ | **0.865** | **0.377 – 0.478** |
| raw agreement | 93.2% | 64% – 70% |
| agreement on the class being counted | 0.857 | **0.278** |
| papers judged to qualify | 6 | **17** |

The second model confirmed only 4 of the 5 papers our measurement rested on, and
added 12 we had rejected.

**Neither model was making things up.** We checked mechanically: every quoted
total the second model gave is verifiably present in the source text, and its
stated arithmetic closes. The disagreement is real, and it is *systematic* —
half of the papers it found and we missed express their components
algebraically (a total of `3bsh` split into three `bsh` terms) rather than as a
number next to a unit.

So we report **no prevalence figure at all**. The honest result is the
disagreement.

## Why this matters outside the study

If you are commissioning, reviewing, or relying on a literature screen done by a
language model, the practical consequence is short:

> **Two runs of the same model agreeing tells you the model is consistent with
> itself. It does not tell you the task was well-defined, and it does not tell
> you the answer is right.** Where a second model family is available,
> disagreement between families is cheap to measure and far more informative.
> Where it is not, call the number *within-model consistency*, not reliability.

The κ = 0.865 we obtained would pass any conventional threshold and appear in a
methods section as evidence of a reliable instrument. It was substantially
measuring how similar the two raters were.

## The rest of the study

Before the coding step, eight successive instruments were built to detect the
same property automatically, and all eight failed — each in a direction its own
validation could not see:

| # | instrument | how it failed | what caught it |
|---|---|---|---|
| 1–4 | pattern-matching coders | read one quantity repeated across several models as a decomposition of one | reading the papers |
| 5 | keyword sampling frame | missed instances already known to qualify | a known-item test |
| 6 | scoped extractor | recovered every case it was tuned on, none held out | holding cases back |
| 7 | the reference set | wrong in both directions | two blind re-coders |
| 8 | the verification harness | never opened the document being submitted | an external audit |

None was caught by the check built for it. Each was caught by a check of a
different kind — which is the paper's transferable claim.

## What is in this repository

| path | contents |
|---|---|
| `evidence/protocols/` | the coding protocols **as executed**, recovered verbatim from the run log |
| `evidence/workflow_runs/` | raw run records: every coding agent, its identifier, model and returned code |
| `results/` | all frozen result data — coder vectors, per-paper evidence, cross-family codes, agreement statistics |
| `figures/` | the four figures, vector PDF + 600 dpi PNG, generated from `results/` |
| `experiments/` | every script that produced an artifact |
| `src/auditguard/` | the accounting/verdict library and the shared network policy |
| `scripts/`, `Makefile` | the six verification gates |
| `tests/` | 720 tests |
| `math/` | the frozen pre-registrations and the model specification |
| `MANIFEST.json` | every artifact with its SHA-256 and the command that regenerates it |

## Reproducing it

```bash
python -m venv .venv && . .venv/bin/activate
pip install python-docx matplotlib pytest
PYTHONPATH=src python -m pytest tests/ -q     # 720 tests
make verify                                   # six gates
```

`make verify` runs six independent checks: that every reference resolves, that
every number in the prose traces to a frozen artifact, that the equations map to
the functions that implement them, that there is a single evaluation path, that
the figures are regenerated from frozen inputs, and that **every number in the
manuscript itself** traces to an artifact.

**Five of the six gates run standalone from a fresh clone.** The `figures` gate
additionally needs a regeneration receipt, and a receipt is specific to the tree
that produced it — it records a digest over the source files. This repository is
an extract of the working tree, so a receipt copied here could never match and
would fail for every reader. Generate one locally instead:

```bash
git worktree add -q /tmp/regen-parent/llm-annotator-validation HEAD
python3 verify_regeneration.py --root /tmp/regen-parent \
        --only llm-annotator-validation
```

That deletes each artifact and rebuilds it from its recorded producer before
comparing hashes. Several producers call the OpenAlex API, so it needs network
access and will stop rather than guess if the API rate-limits it — an API
failure is never recorded as a negative observation.

Removal-first regeneration (`verify_regeneration.py`) deletes each artifact and
rebuilds it from its recorded producer before comparing hashes — because finding
a file present proves only that it was already there.

## Honest limitations

- **One pair of model families.** This shows the same-family coefficient did not
  survive an outsider on this task. It does not establish how far families
  diverge in general. κ ≈ 0.38 is not a population figure for anything.
- **No human adjudicated the disputed papers.** We cannot say which family is
  right. A blind, stratified worksheet for that verification is published
  unexecuted (`HUMAN_AUDIT_v24_INSTRUCTIONS.md`) — anyone with three hours and
  access to the papers can settle what we could not.
- **The sample is a citation neighbourhood**, deliberately favourable, not a
  probability sample of any field.
- **Decoding parameters were not recorded** by the harness, and the model
  identifiers are aliases rather than pinned snapshots.
- The corpus PDFs are third-party copyrighted works and are **not
  redistributed**; each paper's identifier and the SHA-256 of the file we read
  are published instead.

## Archived version

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.22151566.svg)](https://doi.org/10.5281/zenodo.22151566)

This repository is the actively maintained version. The exact state submitted
with the manuscript is archived on Zenodo as
[10.5281/zenodo.22151566](https://doi.org/10.5281/zenodo.22151566), built from
the tag `v1.0.0-rsm`.

That is the **version** DOI: it always resolves to that one archived release,
which is what the manuscript cites. [10.5281/zenodo.22151565](https://doi.org/10.5281/zenodo.22151565)
is the concept DOI and resolves to whichever version is newest. Cite the version
DOI to reproduce the paper; use this repository for current code.

## Citation

> Jeong W, Oh H. Agreement between sessions of one model is not validation:
> eight instrument failures in automated literature screening. *Manuscript
> under review*, 2026.

Archive: Jeong W, Oh H. *Agreement between sessions of one model is not
validation: code, data and verification harness*. Zenodo; 2026.
doi:10.5281/zenodo.22151566

Corresponding author: Hayoung Oh
([ORCID 0000-0002-7362-5138](https://orcid.org/0000-0002-7362-5138)).

## License

MIT — see [LICENSE](LICENSE). The third-party papers analysed here are not
covered by it and are not redistributed.
