"""Proposition 2 against audit(), over a grid that varies the tolerance.

Routine audit 2026-08-27, F1. This proposition has now been wrong four times,
and three of those times it broke where the tests held something fixed:

  audit-v01 F002   the overdeclaration test was reachable only when the clean
                   bound failed. Tests used B = M.
  audit-v02 F004   the code tested a strict inequality where the proof asserted
                   a non-strict one. Tests never hit the boundary.
  routine 2026-08-27 F1  the proposition omitted the tolerance entirely. Every
                   test fixed tau = 0, where the two statements coincide.

Each repair was exactly as wide as the grid that tested it. So this file does
not test three cases; it enumerates a product of independent B, R, M and tau,
including tau > 0 and both boundaries, and asserts the displayed predicate
equals the executable verdict at every point.
"""
from __future__ import annotations

import sys
from itertools import product
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from auditguard.audit import Verdict, audit          # noqa: E402
from auditguard.ledger import Coverage, Ledger, Term  # noqa: E402
from auditguard.units import Provenance, Quantity     # noqa: E402

THETA = 2.0


def run(b: int, r: int, m: int, tau: float) -> Verdict:
    terms = [Term(name="clean", value=float(b), coverage=Coverage.ON_LEDGER)]
    if r:
        terms.append(Term(name="residual", value=float(r),
                          coverage=Coverage.OFF_LEDGER))
    led = Ledger(name="grid", basis="fp32_adam", terms=terms)
    return audit(led, measured=Quantity(m, Provenance.MEASURED, "peak"),
                 tolerance=tau, overdeclared_above=THETA,
                 vacuous_above=1e9).verdict          # vacuity off: not under test


def proposition(b: int, r: int, m: int, tau: float) -> bool:
    """OVERDECLARED exactly when (i) or (ii), as displayed in proofs_v01.tex."""
    a = b + r
    clause_i = r >= THETA * m
    clause_ii = (m > b * (1 + tau)) and (m <= a * (1 + tau)) and (a / m > THETA)
    return clause_i or clause_ii


# Independent values: B is never forced equal to M, and R varies separately.
BS = [50, 100, 137]
RS = [0, 1, 40, 150, 400]
MS = [40, 99, 100, 105, 110, 111, 250, 251, 600]
TAUS = [0.0, 0.05, 0.1, 0.25]


@pytest.mark.parametrize("b,r,m,tau", list(product(BS, RS, MS, TAUS)))
def test_displayed_predicate_matches_the_executable_verdict(b, r, m, tau):
    got = run(b, r, m, tau) is Verdict.OVERDECLARED
    want = proposition(b, r, m, tau)
    assert got == want, (
        f"B={b} R={r} A={b + r} M={m} tau={tau}: proposition says "
        f"{'OVERDECLARED' if want else 'not OVERDECLARED'}, audit() says "
        f"{'OVERDECLARED' if got else 'not OVERDECLARED'}")


def test_the_f1_counterexample_is_pinned():
    """The exact case from the finding: at tau=0.1 the old clause (ii) fired
    and the implementation did not."""
    b, r, m, tau = 100, 150, 105, 0.1
    a = b + r
    assert b < m <= a and a / m > THETA, "the OLD clause (ii) held here"
    assert not proposition(b, r, m, tau), "the corrected clause must not fire"
    assert run(b, r, m, tau) is Verdict.HOLDS
    # and at tau = 0 the same numbers DO overdeclare -- the tolerance is the
    # whole difference, which is what the old statement could not express
    assert proposition(b, r, m, 0.0)
    assert run(b, r, m, 0.0) is Verdict.OVERDECLARED


def test_grid_actually_exercises_both_clauses_and_both_outcomes():
    """A property test that never fires the predicate proves nothing."""
    seen = {proposition(b, r, m, t) for b, r, m, t in product(BS, RS, MS, TAUS)}
    assert seen == {True, False}, "the grid does not reach both outcomes"
    only_ii = [(b, r, m, t) for b, r, m, t in product(BS, RS, MS, TAUS)
               if proposition(b, r, m, t) and not (r >= THETA * m)]
    assert only_ii, "no grid point reaches clause (ii) independently of clause (i)"
