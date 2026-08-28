# DATA_PROVENANCE.md (§7)

**Rewritten 2026-08-14 (audit-v02 F009).** The previous version stated that T3
used no external dataset and promised that, if a corpus of published papers were
ever collected, every entry would be recorded here with source URL, checksum,
licence and date **before** it was used. A corpus was collected and that promise
was not kept: the file went on saying "no external dataset" while the study
fetched and read 59 third-party papers. This version records what was actually
used.

## 1. The corpus

| property | value |
|---|---|
| records drawn | 145 (four citation strata, OpenAlex) |
| full texts fetched | 59 |
| per-paper checksum | SHA-256 of the PDF as fetched, stored per row in `results/screen_v11_codes.csv` |
| identifiers | OpenAlex work IDs, stored per row |
| collection dates | 2026-08-11 to 2026-08-13 |
| retained locally | `.pdfcache/`, **gitignored and not redistributed** |

Principal hosts fetched from: arxiv.org (28), dl.acm.org (26), www.mdpi.com (19), ieeexplore.ieee.org (7), link.springer.com (6), www.nature.com (5).

## 2. Licence and redistribution

The fetched PDFs are third-party copyrighted works obtained from their publishers'
open-access locations. **They are not redistributed.** The repository stores each
paper's identifier and the SHA-256 of the file read, which lets a reader verify
they have the same document without this project republishing it. No paper's
text is reproduced beyond short quotations used as coded evidence.

Access was read-only and automated at a polite rate. Where a publisher's bot
protection refused automated retrieval, **the refusal was recorded as an
exclusion and not circumvented** — 58% of drawn papers were lost this way, and
that loss is reported as a limitation rather than worked around.

## 3. Poisoning check (§7)

The §7 concern is training on data that fails provenance checks. Nothing here is
trained on. The corpus is read and coded, and the coded judgements are recorded
with the source they were taken from, so a reader can re-derive a code from the
paper rather than trusting the pipeline.

**Corrected 2026-08-27.** This section previously said that *every* coded
judgement carries the quotation that produced it. Freezing the run records
showed that is true of the positives and the disagreements; papers both coders
agreed were negative carry a code and no quotation. The `evidence_captured`
column in `results/evidence_v18_main_study.csv` states which of the three levels
applies to each paper. The original sentence was written from an impression of
what the coders had been asked for rather than from the records themselves.

## 4. The coding records (added 2026-08-27, backlog R-M01)

The raw records of every coding run are in `evidence/workflow_runs/`, copied
verbatim from the harness task directory that produced them and hashed here.
They are the primary evidence: the codes, the condition flags, and the
quotations the coders gave are in these files, and everything in `results/`
that concerns coding is extracted from them by
`experiments/freeze_coder_evidence.py`.

| file | run | agents | rows |
|---|---|---|---|
| `v18_main_study_20260813.json` | main study, 2 blind coders, full text | 118 | 59 papers |
| `v18_reference_set_20260813.json` | reference set re-derived (§5.1) | 32 | 16 candidates |
| `v21_test_retest_20260815.json` | coder-A role re-run, fresh sessions | 56 | 56 papers |
| `f016_negatives_rerun_20260815.json` | 8 known negatives through both coders | 16 | 8 papers |
| `v16_negatives_initial_20260813.json` | first negatives pass | 8 | 8 papers |

The agent counts corroborate the design independently of our description of it:
118 = 59 papers × 2 coders, 32 = 16 × 2, 16 = 8 × 2.

**Reconciliation.** `results/evidence_reconciliation.csv` compares the main-study
record against the coder vectors the paper reports. All 59 pairs agree. This is
the first check of the coding data against anything other than itself, and it
found that three pairs previously marked UNVERIFIED and dropped as unrecoverable
were present in the record all along; they are recovered and the vectors are now
extracted from the record rather than hand-copied from it. See §5.3 of the
manuscript.

**The conditions, added 2026-08-27.** `evidence/protocols/` holds the workflow
scripts **as executed**, recovered verbatim from the session record, and
`results/coding_conditions_v22.csv` computes the structural facts from the run:

| check | value |
|---|---|
| coding agents in the main study | 118 |
| distinct agent identifiers | 118 |
| papers coded twice by **different** agents | 59 |
| papers where one agent produced both codes | **0** |
| agents that did not complete | 0 |
| agents that returned a code without reading a file | 0 |
| distinct rule texts per role | 1 (byte-identical between roles) |
| rule mentions the other coder or any prior code | **0** |
| rule requires full text only / forbids external lookup | yes / yes |

Blinding here is the **absence of a channel**, not an instruction to ignore
something: an agent receives its prompt and nothing else; the prompt is a fixed
1962-character rule plus a file path; the two roles were dispatched
concurrently, so neither existed to be consulted when the other ran.

Which script ran is settled by a property of the output, not by memory. Two
drafts named `t3-v18-main-study` exist. The abandoned one reads its inputs with
`require('fs')`, which that runtime does not provide, and returns `usable_A`/
`usable_B` and no `all_codes`. The run record has `all_codes` and neither of the
others. Both drafts are kept; `freeze_coder_evidence.py` re-derives the
identification on every run and fails if it stops holding.

**What is still NOT established.** All 118 agents are one model
(`claude-opus-5`), so correlated error is available to them and §5.2 of the
manuscript is a case of it. Independence in the sense evidenced here is
structural — separate agents, no channel, one rule — and is **not** independence
of judgement; no artifact could establish that. Quotations were captured for the
positives and the disagreements only; papers both coders agreed were negative
carry a code and no quotation, and `evidence_captured` says which per row.

## 5. The one non-corpus external input

| source | path | role | checksum |
|---|---|---|---|
| MD-ASB / SRAM budgeting (local, same author) | `/home/wjeong/ab/md-asb/results/audit/audit_artifact.json` | worked example for the accounting formalism | pinned in `EXTERNAL_INPUTS.json`, verified before every read |

## 6. What this file is not

It is not a redistribution manifest and does not license anyone to obtain these
papers. It records what was read, from where, and with what checksum, so that
the measurement can be checked by someone who obtains the same documents
themselves.
