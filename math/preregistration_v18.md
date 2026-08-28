# preregistration_v18.md — full-text coding, negatives first

**FROZEN BEFORE ANY NEGATIVE IS CODED.** Written 2026-08-13.

---

## 1. Why the study reopens, and on what terms

v17 failed its criterion (2 of 3, required 3) and its bar on a seventh
*extractor* stands. v18 proposes no extractor. It removes the extraction layer
entirely: each coder reads a paper's full text.

The v17 failure was traced to the reference set, not the coder. **Sohoni is
removed from the known-item set**: it names model, optimizer and activation
memory 49 times and quantifies them once in 49, so under T1–T4 it is
`AMBIGUOUS`. It was admitted at v09 on a quote that names a taxonomy and
quantifies nothing — the error this project had already recorded as *"a phrase
naming components is not a decomposition of a total"*. Every recall figure
computed against the old four-item denominator is recomputed against three.

## 2. Negatives are tested BEFORE the sample

v17 §4 states that recovering positives licenses nothing until the false-positive
rate is known, because a coder that answers `TERM_LEVEL` everywhere passes a
positives-only test trivially. That test comes first here.

**The negative set, fixed now**, each verified by reading during earlier phases:

    MCUNet         27 tables, none with 3+ memory rows
    TinyTL         its memory table is Method x dataset -- one quantity per method
    MicroNets      12 tables, none with 3+ memory rows
    Sublinear      one unit-bound number in the paper, no decomposition
    W4378942398    sizes of different models before and after compression
    W4287558198    a platform spec plus a model size, unrelated
    Megatron-LM    no total-with-parts found by any method, incl. full-text read
    GPipe          same

Each is coded from full text by a fresh coder, blind, using the unchanged
T1–T4 rule.

**PRE-STATED: more than 1 of 8 coded `TERM_LEVEL` fails the gate.** At 2 or more
the coder over-calls, `k` is not computed, and the study closes with `k >= 2` as
a floor. Fixed here, before any negative is coded.

## 3. If the gate passes

44 papers × 2 independent blind coders, full text, each required to quote the
stated total and show its arithmetic. Thresholds unchanged from v14 §4: κ ≥ 0.60
**and** positive-class Jaccard ≥ 0.50. Both must hold.

## 4. What is different from every previous version, stated plainly

Six instruments failed because they searched for digit-then-unit adjacency, and
the canonical decomposition in this literature is symbolic and per-parameter:
ZeRO writes `2Ψ + 2Ψ + KΨ = 16Ψ bytes`, which no such pattern can match. A
full-text coder found it immediately. **This is not a seventh pattern; it is the
removal of pattern-matching from the pipeline.** That is the claim under test,
and §2 is what could falsify it.

## 5. Audit

The result is frozen at a tag and audited blind by an independent
repository-level reviewer (AGENTS.md §8.3), file-mediated only, no live bridge
(§8.7). The reference-set error in §1 is exactly the class a whole-tree auditor
finds and a builder does not.

## 6. Amendment — the reference set is re-derived first, with two coders

Added 2026-08-13, after the §2 gate passed and in the same act showed that my
labels are wrong in both directions (Sohoni positive→ambiguous, TinyTL and
MicroNets negative→positive; three checked, three wrong).

Before the 44-paper study, **all 17 v09 candidates are re-coded from full text
by TWO independent blind coders**, under the unchanged T1–T4 rule. The v09
labels are discarded as inputs and retained only for comparison.

**Why two coders here specifically.** The reference set has never had an
inter-rater statistic. Every instrument in this project was validated against
labels produced by one person, once, without a second reading — which is a lower
standard than the instruments themselves were held to. Re-deriving it with one
coder would repeat that.

Thresholds are v14 §4 unchanged: κ ≥ 0.60 and positive-class Jaccard ≥ 0.50.
**If they fail on the reference set, no reference set exists** and every recall
figure in this project is withdrawn rather than recomputed.

Disagreements between the two coders are reported, not adjudicated by the
author. The author's own prior label is not a tiebreaker — it is the thing under
test.
