# model_spec_v01.md — the object the paper is about (v01)

## The claim
A resource guarantee is valid only on the **sub-algebra its accounting covers**.
Publishing a clean bound alone is therefore not a guarantee; the publishable
object is the pair `(B_clean, residual)`.

## Objects
A **ledger** `L` is a finite set of named terms `t`, each with an integer byte
value `v_t`, a coverage class `c_t ∈ {ON_LEDGER, OFF_LEDGER}`, and a provenance.
`L` additionally carries `basis` (per-parameter byte convention), `frame`, and
`schedule`; a ledger missing `basis` is incomparable, not merely unlabelled.

    B_clean = Σ_{t : c_t = ON}  v_t
    B_aug   = B_clean + Σ_{t : c_t = OFF} v_t
    residual = B_aug - B_clean

## Diagnostics
    TIGHTNESS = B_clean / M_total          how much of the truth the model sees
    HONESTY   = B_aug   / M_total          how much it sees OR admits to missing
    TERMCOV   = Σ_t min(m_t, M_t) / Σ_t M_t    (None when no per-term measurement)

Low tightness with high honesty is a narrow scope, which is fine. Low honesty
is a broken guarantee. `TERMCOV` returns `None` rather than a number when the
per-term measurement does not exist — a diagnostic that invents a value when
its input is missing is worse than one that abstains.

## Verdicts

**Corrected in v02 (audit-v02 F010).** v01 named five verdicts —
`VALID · VIOLATED · OVERDECLARED · VACUOUS · INCOMPARABLE` — and the
implementation exposes a different set. Two of the names never existed in code
and `INCOMPARABLE` was never implemented at all, so a reader following the
specification would look for a verdict the system cannot return. The
specification is corrected to the implementation rather than the reverse,
because the implementation is what produced every result in this repository.

`audit(B, M, τ, θ, θ_aug)` is the single evaluation path (§6.4) and returns
exactly one of:

| verdict | meaning |
|---|---|
| `HOLDS` | the clean bound covers the measurement within the pre-stated tolerance |
| `HOLDS_ONLY_AUGMENTED` | the clean bound fails but the declared residual covers the gap |
| `UNDECLARED_OVERRUN` | the measurement exceeds even the augmented bound |
| `OVERDECLARED` | the declared residual is so large the bound asserts nothing |
| `VACUOUS` | the bound exceeds the measurement by more than the vacuity threshold |

`OVERDECLARED` fires on either of two conditions, so a ledger cannot buy a pass
by declaring a large fictitious residual:

1. **the RESIDUAL is absurd on its own terms** — `R/M ≥ θ`, tested first and
   independently of whether the clean bound holds. **Non-strict**: a residual
   exactly θ times the measurement is over-declared (audit-v02 F004, where the
   code had been strict and the equality case fell through to `HOLDS`).
2. **a failed clean bound was rescued by a large exclusion** —
   `M > B(1+τ)` **and** `M ≤ A(1+τ)` **and** `A/M > θ`.

The tolerance τ appears in condition 2 and must: that branch is reachable only
when the clean bound failed *outside* the pre-stated slack. An earlier version
of this paragraph said `OVERDECLARED` "tests the AUGMENTED bound for slack",
which describes neither condition — condition 1 is on the residual, and
condition 2 reaches the augmented bound only after a clean-bound failure. The
distinction is not cosmetic: testing the augmented ratio in condition 1 would
collapse `VACUOUS` (a loose clean bound) into `OVERDECLARED` (a loose residual),
and a certificate in the suite forbids exactly that.

Both conditions are enumerated against `audit()` over a grid of independent
`B`, `R`, `M` and τ in `tests/math/test_proposition2_grid.py`. That grid exists
because this proposition has been wrong four times, three of them at a point
some test held fixed (routine audit 2026-08-27, F1).

**There is no `INCOMPARABLE` verdict.** Comparability is enforced earlier: two
ledgers with different bases or frames raise rather than returning a verdict,
because a verdict implies a comparison was performed.

## Frames
`additive = Mact + Mgrad + Mopt` sums terms as though all are simultaneously
live. `temporal = max_t (bytes live at t)` takes the peak over a schedule.
These are different numbers for the same system, and the paper's contribution
is partly that the literature reports them interchangeably.

## Scope of v02
Algebraic and protocol-level. No claim in v01 rests on a measurement; see
`assumptions_v01.md` A8.
