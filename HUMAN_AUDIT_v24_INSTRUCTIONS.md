# Human verification of the decisive labels — instructions (v24)

**Prepared 2026-08-28. Verifier: Woncheol Jeong. Estimated 3–4 hours.**

Every label in this study was produced by sessions of one language model. Two
external reviews independently identified human verification of the decisive
labels as the highest-value remaining work, and it is the one thing the builder
cannot supply: an agent checking agent labels is the correlated error §5.2
already documents, not a check on it.

## What you are doing

Applying the same four-condition rule the model sessions applied, from the
source text, to 32 papers, **without seeing what the sessions decided**.

## The rule (unchanged from `evidence/protocols/v18_main_study.executed.js`)

| | condition |
|---|---|
| **T1** | The paper **states** a total/overall/peak memory or model-state figure for the system it studies. It must be stated, not inferred by you. A hardware capacity ("a V100 with 32GB") is a platform specification, **not** a system total. |
| **T2** | It names **at least two parts** of that total, each with its own quantity. Quantities may be absolute (bytes/KB/MB/GB), per-parameter, or symbolic ("2 bytes per parameter", "4Ψ bytes"). |
| **T3** | The components account for the total **within about 5%**. Do the arithmetic. If parts are named but never given quantities anywhere, T3 FAILS. |
| **T4** | The components are parts of **ONE thing**, not the same quantity measured for several models, configurations, or before/after states. Several models' sizes listed together is NOT a decomposition; one model's memory split into weights/gradients/optimizer/activations IS. |

Routing:

- no memory or parameter figures anywhere → `NO_RESOURCE_CLAIM`
- T1 fails → `TOTAL_ONLY`
- T1 holds, T2 fails → `TOTAL_ONLY`
- T1 and T2 hold, T3 or T4 fails → `AMBIGUOUS`
- all four hold → `TERM_LEVEL`

## Procedure

1. Open `results/human_audit_v24_worksheet.csv`. **Do not open
   `results/human_audit_v24_KEY.csv`** until you have finished and saved your
   codes. The key holds the model labels; reading it first destroys the point.
2. For each row: retrieve the paper from `url` (or `doi`). Where
   `pdf_sha256_as_coded` is a 64-character hash, that is the SHA-256 of the
   exact file the sessions read — check it if you want to be certain you have
   the same document. Seven reference-set rows say `NOT RECORDED`; for those,
   note in `notes` if the version you read looks different.
3. Read the **full text**, including appendices and figure captions. A
   decomposition may be a numbered list, a table, a figure with named segments,
   or a sentence.
4. Fill in `T1..T4` as `Y`/`N`, then `your_code` from the routing above.
5. Put the exact sentence or table cell supporting the total in
   `supporting_quote`, and your arithmetic in `your_arithmetic`. If you cannot
   quote it, T1 has failed.
6. If you are unsure, write your reasoning in `notes` and pick the code you
   would defend. Do not leave `your_code` blank — an abstention is a finding
   and should be recorded as `AMBIGUOUS` plus a note, not as silence.

## Why these 32

Selection is stratified and every stratum is named in `selected_because`. You
are **not** told which is which beyond that label:

| stratum | n | why |
|---|---|---|
| `positive_union` | 7 | every paper either session called positive — the headline rests on these |
| `known_item` | 7 | the reference set's verified positives |
| `retest_flip` | 6 | a code changed between two runs of the same procedure |
| `disagreement` | 4 | the two sessions differed |
| `cross_run_conflict` | 3 | agreed positive in one frozen run, agreed negative in another |
| `stable_negative` | 12 | drawn at random (seed 20260828) from papers both sessions agreed were negative — the control on whether the easy calls are actually easy |

Papers can appear in more than one stratum; there are 32 distinct papers.

## What happens to your codes

`experiments/derive_human_audit_v24.py` (written once your file exists) will
compute, without any further judgement from the builder:

- agreement between you and the model sessions, per stratum;
- how many of the 5 agreed positives survive your reading — **this is the
  number that decides whether the headline stands**;
- whether the two cross-run conflicts resolve;
- a confusion matrix over the strata where one is meaningful.

**Every outcome is publishable.** If your codes disagree with the sessions the
paper reports that and the measurement is revised or withdrawn; if they agree
the measurement gains the one form of support it currently lacks. Please do not
adjust a borderline call toward what you think we want — the value of this
exercise is entirely in its independence, and a result that merely confirms us
is worth less than an honest disagreement.

## Do not

- Do not consult the frozen quotations, coder flags, or any `evidence_*.csv`.
- Do not ask a language model to code these papers for you. That would
  reintroduce exactly the dependency this audit exists to break.
- Do not skip the stable negatives because they look obvious. They are the
  control; if the easy calls are not easy, that is the most important thing
  this audit could find.
