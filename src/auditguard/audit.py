"""Auditing a guarantee against a measurement.

A guarantee is VIOLATED when the measured cost exceeds the clean bound. That much
is obvious. The useful question is the next one:

    Is the violation EXPLAINED by terms the model declared it was excluding,
    or by cost the model never named at all?

The first is a narrow scope, honestly stated. The second is a broken guarantee.
Collapsing the two is how a paper reports a memory bound its own validation table
contradicts and nobody notices.

The audit returns a verdict from a fixed vocabulary so results are comparable
across papers, and so a sweep over many published cost models can be tabulated.
"""

from __future__ import annotations

import math

from dataclasses import dataclass
from enum import Enum

from .ledger import Ledger
from .units import Provenance, Quantity

__all__ = ["Verdict", "AuditResult", "audit", "compare_ledgers"]


class Verdict(str, Enum):
    HOLDS = "holds"
    # measured <= clean bound. The guarantee is met as published.

    HOLDS_ONLY_AUGMENTED = "holds_only_augmented"
    # clean bound violated, augmented bound holds. The model's declared
    # exclusions fully explain the overrun -- narrow scope, honestly stated.

    UNDECLARED_OVERRUN = "undeclared_overrun"
    # augmented bound violated too. Cost exists that the model neither counts
    # nor admits to excluding. This is the defect worth publishing.

    OVERDECLARED = "overdeclared"
    # R2. Symmetric to VACUOUS, on the AUGMENTED bound. Honesty is unbounded and
    # rewards vagueness: one declared "other: 10000" gives honesty 100.60 and
    # still returned holds_only_augmented, because the vacuity test only ever
    # touched the clean bound. A guarantee rescued by an arbitrarily large
    # declared exclusion has not been rescued.

    VACUOUS = "vacuous"
    # bound so far ABOVE the measurement it could not have failed. Coverage here
    # exceeds 1 by a wide margin: the model over-counts. A guarantee that cannot
    # be violated is not a guarantee, it is a large number.
    #
    # Note the two directions are opposite failure modes and must not be merged:
    #   coverage < 1  -> UNDER-accounting; the model misses real cost (dangerous)
    #   coverage >> 1 -> SLACK; the bound is true but carries no information


@dataclass
class AuditResult:
    ledger_name: str
    measured: float
    clean_bound: float
    augmented_bound: float
    verdict: Verdict
    coverage: float
    honesty: float
    undeclared_gap: float
    relative_error: float
    basis_declared: bool
    notes: list[str]

    def as_row(self) -> dict:
        return {
            "ledger": self.ledger_name,
            "measured": self.measured,
            "clean_bound": self.clean_bound,
            "augmented_bound": self.augmented_bound,
            "verdict": self.verdict.value,
            "coverage": self.coverage,
            "honesty": self.honesty,
            "undeclared_gap": self.undeclared_gap,
            "relative_error": self.relative_error,
            "basis_declared": self.basis_declared,
            "notes": self.notes,
        }


def audit(ledger: Ledger, measured, vacuous_above: float = 2.0,
          tolerance: float = 0.0, overdeclared_above: float = 2.0,
          measured_by_term: dict[str, float] | None = None,
          _synthetic_provenance: Provenance | None = None) -> AuditResult:
    """Compare a declared cost model against an independent measurement.

    `tolerance` is a PRE-STATED relative slack. Set it before seeing the number;
    choosing it afterwards is how a violated bound becomes a rounding issue.
    """
    # BOUNDARY ENFORCEMENT (2026-08-05). Preconditions 1-2 existed as a module
    # and were not enforced here, so A3 went on passing a formula-derived value
    # as `measured`. A Quantity must be supplied and must be MEASURED; a raw
    # float is refused because it carries no provenance at all.
    # The requirement is that provenance is STATED, not that one type is used.
    # A Quantity carries it; a bare number must declare it explicitly. What is
    # refused is an UNPROVENANCED number, because that is how a formula-derived
    # value (Mact+Mgrad+Mopt) was compared against a printed bound as though it
    # were an observation.
    if isinstance(measured, Quantity):
        # FALSE-VERDICT BUG (2026-08-05). This converted the Quantity to BYTES
        # while `Ledger` keeps arbitrary floats with a unit STRING, so a 1 KiB
        # observation against a 1 KiB bound compared 1024 against 1 and returned
        # UNDECLARED_OVERRUN. Enforcement that changes the answer is worse than
        # no enforcement. Refuse the comparison unless the ledger is canonical.
        if (ledger.unit or "").lower() not in ("byte", "bytes", "b"):
            raise TypeError(
                f"audit(): measured is a Quantity (canonical bytes) but the "
                f"ledger '{ledger.name}' declares unit={ledger.unit!r}. Comparing "
                "them would compare 1024 against 1. Build the ledger in bytes, or "
                "pass a bare number with an explicit provenance in the ledger's "
                "own unit.")
        measured = float(measured.as_measurement().n_bytes)
    elif _synthetic_provenance is None:
        raise TypeError(
            "audit(): `measured` carries no provenance. A LIVE audit observation "
            "must be a units.Quantity whose MEASURED provenance came from a "
            "validated instrument certificate. `measured_provenance=MEASURED` was "
            "an unchecked escape hatch -- A3 retired the defect through it while "
            "A4 still performed it -- and is removed. Synthetic verdict-logic "
            "tests use `_synthetic_provenance=`, which is named so it can never "
            "be mistaken for evidence.")
    elif _synthetic_provenance is not Provenance.MEASURED:
        raise TypeError(
            f"audit(): _synthetic_provenance is {_synthetic_provenance.name}, "
            "not MEASURED.")

    clean = ledger.clean_bound
    aug = ledger.augmented_bound
    cov = ledger.coverage_ratio(measured)
    hon = ledger.honesty_ratio(measured)
    gap = ledger.undeclared_gap(measured)
    # THRESHOLD AND MEASUREMENT DOMAINS (audit-v01 T3-F010). Thresholds used to
    # accept negative, infinite and NaN values, and `measured` accepted zero and
    # negatives. A NaN threshold makes every comparison against it False, so no
    # branch fires and the verdict is decided by fall-through rather than by the
    # data -- a silent, total loss of meaning that no test could see, because
    # nothing raises and nothing is obviously wrong.
    for _n, _v, _lo in (("vacuous_above", vacuous_above, 0.0),
                        ("tolerance", tolerance, 0.0),
                        ("overdeclared_above", overdeclared_above, 0.0)):
        if not math.isfinite(_v):
            raise ValueError(f"audit(): {_n} must be finite, got {_v!r}")
        if _v < _lo:
            raise ValueError(f"audit(): {_n} must be >= {_lo}, got {_v!r}")
    if not math.isfinite(measured) or measured <= 0:
        raise ValueError(
            f"audit(): measured must be a finite positive quantity, got "
            f"{measured!r}. A bound audited against zero or a non-number is not "
            "audited against anything.")

    rel = (measured - clean) / clean if clean > 0 else float("nan")

    notes: list[str] = []
    if not ledger.basis:
        notes.append(
            "BASIS UNDECLARED — the per-parameter byte convention is not stated, so "
            "this bound cannot be compared with any other paper's."
        )

    slack = clean * (1.0 + tolerance)

    # OVERDECLARATION IS TESTED FIRST, and independently of whether the clean
    # bound holds. audit-v01 finding T3-F002: this test used to live only in
    # the `elif` below, so it was reachable ONLY when the clean bound failed.
    # Executable counterexample, now a regression test: B = M = 1, D = 100
    # gives augmented/measured = 101 and returned HOLDS, because the clean
    # branch won first. Proposition 2 in proofs_v01.tex claims overdeclaration
    # is detected "regardless of B_clean"; that clause was false in code.
    #
    # The quantity tested is the RESIDUAL, not the augmented total. Testing
    # augmented/measured collapses a distinction the suite certifies: a ledger
    # with a loose CLEAN bound and one with a loose RESIDUAL can have identical
    # augmented bounds and must still receive different verdicts (VACUOUS vs
    # OVERDECLARED). My first attempt at this fix used the augmented ratio and
    # broke test_vacuity_is_never_tested_against_the_augmented_bound -- the
    # existing property was right and the quick reorder was wrong.
    #
    # Semantically: a ledger declaring it omits 100x the measured cost is not
    # describing anything, whether or not the clean bound happens to hold.
    # That is the gaming move T3-F001 describes.
    residual_ratio = (ledger.declared_off_ledger / measured
                      if measured > 0 else float("inf"))
    # NON-STRICT, to match Proposition 2 (audit-v02 F004). The proof asserts
    # B_aug >= (1+theta)M implies OVERDECLARED; the code tested residual/M >
    # theta strictly, so the boundary case fell through to HOLDS. Counterexample
    # that reproduced it: B_clean=1, residual=2, M=1, theta=2 -- antecedent true
    # with equality (3 >= 3), verdict returned "holds".
    #
    # This is the SECOND time this proposition and this code have disagreed.
    # audit-v01 F002 was the same pair, and the fix I applied then corrected the
    # interior and left the equality untested. A repaired proposition breaks next
    # at its boundary, and the repair is not finished until the boundary is a
    # test rather than an assumption.
    if residual_ratio >= overdeclared_above:
        verdict = Verdict.OVERDECLARED
        notes.append(
            f"Declared residual is {residual_ratio:.1f}x the measured cost. A "
            "ledger claiming to omit more than it measures is not describing "
            "anything; a residual this size withdraws the guarantee rather "
            "than making it honest."
        )
    elif measured <= slack:
        verdict = Verdict.VACUOUS if cov > vacuous_above else Verdict.HOLDS
        if verdict is Verdict.VACUOUS:
            notes.append(
                f"Bound holds, but it is {cov:.1f}x the measured cost — loose enough that "
                "it could not have been violated. Report the slack; a bound that cannot "
                "fail carries no information."
            )
        elif cov < 1.0:
            notes.append(
                f"Bound holds at only {cov:.1%} coverage — measured cost sits below the "
                "bound, but the model still accounts for less than it should. Check "
                "whether a term is being double-counted."
            )
    elif measured <= aug * (1.0 + tolerance):
        if hon > overdeclared_above:
            verdict = Verdict.OVERDECLARED
            notes.append(
                f"Clean bound violated and the augmented bound is {hon:.1f}x the "
                "measurement -- the declared exclusions are large enough that the "
                "guarantee could not have failed. Rescued by vagueness, not by "
                "accounting (R2).")
        else:
            verdict = Verdict.HOLDS_ONLY_AUGMENTED
        notes.append(
            "Clean bound violated; the model's DECLARED exclusions explain the overrun. "
            "Publish the augmented bound alongside the clean one and the guarantee stands."
        )
    else:
        verdict = Verdict.UNDECLARED_OVERRUN
        notes.append(
            f"Undeclared cost of {gap:,.1f} {ledger.unit} — neither counted nor named. "
            "This is a broken guarantee, not a narrow one."
        )

    # R5: the thresholds that decided this verdict travel WITH it.
    notes.append(f"thresholds: tolerance={tolerance}, vacuous_above={vacuous_above}, "
                 f"overdeclared_above={overdeclared_above}")
    return AuditResult(
        ledger_name=ledger.name, measured=measured, clean_bound=clean,
        augmented_bound=aug, verdict=verdict, coverage=cov, honesty=hon,
        undeclared_gap=gap, relative_error=rel,
        basis_declared=ledger.basis is not None, notes=notes,
    )


def compare_ledgers(a: Ledger, b: Ledger) -> dict:
    """Is a comparison between two cost models even defined?

    Two papers using different per-parameter byte bases are not measuring the same
    quantity, so a numeric comparison between their bounds is undefined regardless
    of how carefully each was computed. This is the check nobody runs, and it is
    why one research cluster can carry three incompatible conventions at once.
    """
    problems = []
    if a.unit != b.unit:
        problems.append(f"different units: {a.unit} vs {b.unit}")
    if a.basis is None or b.basis is None:
        problems.append("at least one basis undeclared")
    elif a.basis != b.basis:
        problems.append(f"different per-parameter bases: {a.basis} vs {b.basis}")

    a_terms = {t.name for t in a.terms}
    b_terms = {t.name for t in b.terms}
    only_a, only_b = sorted(a_terms - b_terms), sorted(b_terms - a_terms)
    if only_a or only_b:
        problems.append(
            f"asymmetric term sets: only in {a.name}: {only_a}; only in {b.name}: {only_b}"
        )

    return {
        "comparable": not problems,
        "problems": problems,
        "shared_terms": sorted(a_terms & b_terms),
        "a_clean": a.clean_bound,
        "b_clean": b.clean_bound,
        "naive_ratio": (a.clean_bound / b.clean_bound) if b.clean_bound else None,
        "warning": (
            "naive_ratio is meaningless while `comparable` is False — it compares "
            "two different quantities."
        ) if problems else None,
    }
