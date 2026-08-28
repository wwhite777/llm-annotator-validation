"""audit-v01 T3-F009 / F010 / F013 — domains, identity, and non-vacuous oracles.

Each test here corresponds to a defect that EXISTED and was verified by
execution before the fix, not to a hypothetical. Where the auditor supplied a
counterexample, it is the test.
"""
from __future__ import annotations

import math

import pytest

from auditguard.audit import audit
from auditguard.ledger import Coverage, Ledger
from auditguard.units import Provenance


def _ledger(**kw):
    lg = Ledger("t", unit="KB", basis="s=4B")
    lg.add("on", 50.0, Coverage.ON_LEDGER)
    return lg


# ---------------------------------------------------------------- F010
@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_terms_are_refused(bad):
    """`nan < 0` is False, so NaN passed the negativity check and produced a
    ledger whose clean_bound was nan. Every downstream comparison against nan
    is False, so nothing failed and nothing was true."""
    lg = Ledger("t", unit="KB", basis="b")
    with pytest.raises(ValueError):
        lg.add("bad", bad, Coverage.ON_LEDGER)


@pytest.mark.parametrize("m", [0.0, -1.0, float("nan"), float("inf")])
def test_measured_must_be_finite_and_positive(m):
    """A bound audited against zero or a non-number is not audited."""
    with pytest.raises(ValueError):
        audit(_ledger(), m, _synthetic_provenance=Provenance.MEASURED)


@pytest.mark.parametrize("kw", [{"tolerance": float("nan")},
                                {"tolerance": -0.1},
                                {"vacuous_above": float("inf")},
                                {"overdeclared_above": -2.0}])
def test_threshold_domains_are_enforced(kw):
    """A NaN threshold makes every comparison against it False, so the verdict
    is decided by fall-through rather than by the data."""
    with pytest.raises(ValueError):
        audit(_ledger(), 100.0, _synthetic_provenance=Provenance.MEASURED, **kw)


# ---------------------------------------------------------------- F013
def test_duplicate_term_names_are_refused():
    """Two terms named 'act' used to be appended and silently summed to 35.0
    across two rows a reader would take for one concept. Term-level attribution
    is meaningless without term identity."""
    lg = Ledger("dup", unit="KB", basis="b")
    lg.add("act", 10.0, Coverage.ON_LEDGER)
    with pytest.raises(ValueError, match="duplicate term name"):
        lg.add("act", 25.0, Coverage.ON_LEDGER)


def test_distinct_names_still_accumulate_normally():
    """The guard must not break the ordinary case."""
    lg = Ledger("ok", unit="KB", basis="b")
    lg.add("act", 10.0, Coverage.ON_LEDGER)
    lg.add("grad", 25.0, Coverage.ON_LEDGER)
    assert lg.clean_bound == pytest.approx(35.0)
    assert len(lg.terms) == 2


# ---------------------------------------------------------------- F004
@pytest.mark.parametrize("clean,residual,expect", [
    # B_clean = M: the ONLY case where R/M and A/M agree. The previous version
    # of this test used only this row, which is why it passed while the
    # proposition and the code still disagreed everywhere else.
    (1.0, 2.0 - 1e-9, "holds"),
    (1.0, 2.0,        "overdeclared"),
    (1.0, 2.0 + 1e-9, "overdeclared"),
    # B_clean != M: these rows separate the two predicates. Under the OLD
    # proposition A >= (1+theta)M, (2.0, 1.0) would be overdeclared; under the
    # implemented R >= theta*M it is not, and the implementation is correct
    # because a ledger declaring R=1 against theta=2 has not over-declared.
    (2.0, 1.0,        "holds"),
    (2.0, 2.0,        "overdeclared"),
    # clause (ii): the clean bound FAILS (0.5 < M) and a large residual
    # rescues it, so the guarantee is held up by vagueness. This row was
    # expected benign when written and is not -- it is what revealed that the
    # implementation has two over-declaration branches, not one.
    (0.5, 1.9,        "overdeclared"),
    (0.5, 2.0,        "overdeclared"),
    # clause (ii) requires the augmented ratio to EXCEED theta; at 1.4x it does
    # not, so a violated clean bound rescued by a modest residual is reported
    # as holding only on the augmented bound, which is the honest verdict.
    (0.5, 0.9,        "holds_only_augmented"),
    # R = 0 against a loose clean bound is VACUOUS, never overdeclared: a
    # ledger that declares nothing cannot have over-declared.
    (3.0, 0.0,        "vacuous"),
])
def test_overdeclared_matches_proposition_2_away_from_the_coinciding_case(
        clean, residual, expect):
    """The proposition is non-strict; the code was strict, so equality fell
    through to HOLDS. audit-v01 F002 was this same pair, and that fix corrected
    the interior and left the boundary untested -- which is where a repaired
    proposition breaks next."""
    lg = Ledger("b", unit="KB", basis="b")
    lg.add("on", clean, Coverage.ON_LEDGER)
    if residual:
        lg.add("off", residual, Coverage.OFF_LEDGER)
    r = audit(lg, 1.0, overdeclared_above=2.0,
              _synthetic_provenance=Provenance.MEASURED)
    assert r.verdict == expect, (
        f"B_clean={clean} R={residual} M=1 theta=2 -> {r.verdict}, want {expect}")


# ---------------------------------------------------------------- F011 / F012
@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -1.0])
def test_term_coverage_rejects_unusable_measurements(bad):
    """audit-v02 F011. NaN propagated to the returned coverage, a negative
    returned None as though nothing had been measured, and an INFINITE
    measurement returned 0.0 -- a plausible finite coverage manufactured from an
    unusable input, indistinguishable downstream from a real zero."""
    lg = Ledger("t", unit="KB", basis="b")
    lg.add("on", 50.0, Coverage.ON_LEDGER)
    with pytest.raises((ValueError, TypeError)):
        lg.term_coverage({"on": bad})


def test_temporal_equality_ignores_zero_valued_terms():
    """audit-v02 F012. Equality was claimed iff EVERY term's lifetime shares an
    instant. A zero-valued term contributes nothing to either side, so equality
    holds even when its lifetime is disjoint -- the 'only if' was false. The
    proposition now quantifies over strictly positive terms only."""
    # a: 1 byte live early, b: 0 bytes live late and disjoint
    live = {"a": (0, 1), "b": (5, 6)}
    val = {"a": 1.0, "b": 0.0}
    additive = sum(val.values())
    peak = max(sum(val[t] for t, (s, e) in live.items() if s <= i <= e)
               for i in range(0, 7))
    assert peak == additive                      # equality holds
    shared_all = any(all(s <= i <= e for s, e in live.values())
                     for i in range(0, 7))
    assert not shared_all                        # yet no instant is shared by all
    positive = {t: live[t] for t in live if val[t] > 0}
    shared_pos = any(all(s <= i <= e for s, e in positive.values())
                     for i in range(0, 7))
    assert shared_pos                            # the corrected quantifier holds
