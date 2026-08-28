# preregistration_v21.md — test–retest stability

**FROZEN BEFORE THE RE-RUN.** Written 2026-08-15.

---

## 1. Why

Closing F016 surfaced that **MicroNets** was coded `TOTAL_ONLY` in one run and
agreed `TERM_LEVEL` in another: same rule, same paper, same model family,
different sessions. Every reliability figure this project reports is
**inter-rater** — whether two coders agree with each other in one run. None is
**test–retest** — whether one coder agrees with itself across runs.

Those are different properties and the second bounds the first. If two coders
agree with each other more than either agrees with itself, their agreement is
evidence of shared bias rather than of a reliable measurement.

## 2. Procedure

The coder-A role is re-run, in fresh sessions, over the same papers it coded in
the main study, with the unchanged rule and the unchanged full-text inputs. Its
new codes are compared to its original codes.

Scope: the **56 papers whose original codes are verified**. The three marked
`UNVERIFIED` are excluded — they were never in our possession and cannot be
compared to anything.

## 3. Thresholds, fixed here

    test–retest κ >= 0.60          the same floor used for inter-rater
    test–retest κ >= inter-rater κ minus 0.10

The second is the informative one. Inter-rater κ on these papers is 0.857. If
test–retest falls materially below that, **the coders agree with each other more
than with themselves**, and the manuscript must report the inter-rater figure as
an upper bound on reliability rather than as a measure of it.

## 4. What each outcome means, stated before the result

- **Both thresholds pass** — the coding is stable and the inter-rater figure
  means what it appears to mean. Reported as such.
- **κ ≥ 0.60 but below inter-rater − 0.10** — the coding is usable and the
  agreement statistic is inflated by shared bias. The manuscript reports both
  numbers and describes inter-rater agreement as an upper bound.
- **κ < 0.60** — the coding is not stable, and `k` is reported as a range across
  runs rather than as a value.

No outcome is treated as a failure of the study. Instability is a property of
the task and reporting it is the point.

## 5. What this cannot establish

Stability of the *rule* separately from stability of the *model*. Both runs use
one model family, so a shared drift would be invisible. This measures whether an
instrument repeats, not whether it is right.
