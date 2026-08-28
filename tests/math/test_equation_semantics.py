"""§6.3 — the equations in math/notation_v01.md must MEAN what the code does.

The v05 audit found a mapping that resolved perfectly and was semantically
backwards: `Q_kiB = n_bytes / 1024` was mapped to `kib()`, which MULTIPLIES by
1024. The name existed, the import worked, and `check_notation_map.py` -- which
only asked whether the attribute resolved -- reported PASS.

Resolving a name proves the name exists. It says nothing about direction,
units, or arithmetic. These tests evaluate each mapped equation numerically and
compare it against the function it claims to describe, which is the only form
of the check that could have caught it.
"""
from __future__ import annotations

import pytest

from auditguard.ledger import Coverage, Ledger
from auditguard.temporal import (additive_total, schedule_backward_then_step,
                                 schedule_fused_per_layer_step, trace_peak)
from auditguard.units import Provenance, Quantity, Unit, byte, kb, kib

D = Provenance.DECLARED
# byte sizes are a declared BASIS, not a scalar (assumptions_v01.md A5)
BS = {"s_act": 1, "s_grad": 4, "s_opt": 4, "n_opt": 2}


# --- constructors go bytes <- unit; presentation goes unit <- bytes ----------

@pytest.mark.parametrize("value", [1, 7, 512, 913.0])
def test_kib_constructor_multiplies_it_does_not_divide(value):
    """`n_bytes = Q_kiB * 1024`. The mismatch that motivated this file."""
    q = kib(value, D)
    assert q.n_bytes == int(value * 1024)
    assert q.n_bytes != pytest.approx(value / 1024)


@pytest.mark.parametrize("value", [1, 7, 500, 507.0])
def test_kb_constructor_uses_1000_not_1024(value):
    assert kb(value, D).n_bytes == int(value * 1000)


def test_presentation_divides_and_round_trips():
    """`Q_kiB = n_bytes / 1024` is `Quantity.to`, not the constructor."""
    q = kib(512, D)
    assert q.to(Unit.KIB) == pytest.approx(512.0)
    assert q.to(Unit.BYTE) == pytest.approx(512 * 1024)
    assert kib(q.to(Unit.KIB), D).n_bytes == q.n_bytes


def test_kib_and_kb_are_not_interchangeable():
    """2.4 % apart -- the size of the flagship discrepancy."""
    assert kib(500, D).n_bytes - kb(500, D).n_bytes == 12000


# --- dimensions --------------------------------------------------------------

def test_byte_count_is_integral_and_non_negative():
    with pytest.raises(Exception):
        byte(1.5, D)
    with pytest.raises(Exception):
        Quantity(-1, D, "negative")


def test_diagnostics_are_dimensionless_ratios():
    lg = Ledger("d", unit="KB", basis="s=4B")
    lg.add("a", 100.0, Coverage.ON_LEDGER)
    lg.add("b", 50.0, Coverage.OFF_LEDGER)
    # scaling every byte count by c must leave every ratio fixed
    lg2 = Ledger("d2", unit="KB", basis="s=4B")
    lg2.add("a", 700.0, Coverage.ON_LEDGER)
    lg2.add("b", 350.0, Coverage.OFF_LEDGER)
    assert lg.tightness(200.0) == pytest.approx(lg2.tightness(1400.0))
    assert lg.honesty_ratio(200.0) == pytest.approx(lg2.honesty_ratio(1400.0))


def test_arithmetic_degrades_to_the_weakest_provenance():
    m = Quantity(10, Provenance.MEASURED, "m")
    d = Quantity(10, Provenance.DECLARED, "d")
    assert (m + d).provenance is Provenance.DECLARED
    with pytest.raises(Exception):
        (m + d).as_measurement()


# --- the ledger identities ---------------------------------------------------

def test_augmented_equals_clean_plus_residual():
    lg = Ledger("id", unit="KB", basis="s=4B")
    lg.add("on1", 56.02, Coverage.ON_LEDGER)
    lg.add("on2", 151.52, Coverage.ON_LEDGER)
    lg.add("off", 12.5, Coverage.OFF_LEDGER)
    assert lg.augmented_bound == pytest.approx(lg.clean_bound + 12.5)


def test_honesty_minus_tightness_is_the_normalised_residual():
    """The identity derived in derivation_v01.tex."""
    lg = Ledger("gap", unit="KB", basis="s=4B")
    lg.add("on", 400.0, Coverage.ON_LEDGER)
    lg.add("off", 60.0, Coverage.OFF_LEDGER)
    M = 500.0
    assert lg.honesty_ratio(M) - lg.tightness(M) == pytest.approx(60.0 / M)


# --- temporal frame ----------------------------------------------------------

def test_peak_never_exceeds_additive_over_every_schedule():
    """proofs_v01.tex, Proposition 3."""
    params, outs, bs = [1000, 2000, 3000], [400, 500, 600], BS
    add = additive_total(params, outs, bs, k=1)
    for sched in (schedule_backward_then_step, schedule_fused_per_layer_step):
        assert trace_peak(sched, params, outs, bs, k=1) <= add + 1e-9


def test_fused_schedule_is_not_larger_than_unfused():
    params, outs, bs = [1000, 2000, 3000], [400, 500, 600], BS
    unfused = trace_peak(schedule_backward_then_step, params, outs, bs, k=1)
    fused = trace_peak(schedule_fused_per_layer_step, params, outs, bs, k=1)
    assert fused <= unfused + 1e-9


# --- Proposition 2, as a regression test (audit-v01 T3-F002) -----------------

def test_overdeclaration_is_detected_regardless_of_the_clean_bound():
    """proofs_v01.tex Proposition 2, which was FALSE in code until 2026-08-07.

    The overdeclaration test used to be reachable only when the clean bound
    FAILED, so a ledger whose clean bound held could declare an arbitrarily
    large residual and still return HOLDS. The auditor's counterexample,
    B = M = 1 with D = 100, returned HOLDS while declaring it omitted a hundred
    times the measured cost.
    """
    from auditguard.audit import Verdict, audit
    lg = Ledger("prop2", unit="KB", basis="s=4B")
    lg.add("on", 1.0, Coverage.ON_LEDGER)        # clean bound HOLDS exactly
    lg.add("off", 100.0, Coverage.OFF_LEDGER)    # residual is absurd
    r = audit(lg, 1.0, _synthetic_provenance=Provenance.MEASURED)
    assert r.verdict is Verdict.OVERDECLARED


def test_a_loose_clean_bound_and_a_loose_residual_are_different_verdicts():
    """The distinction my first fix destroyed, kept as its own test.

    Two ledgers with the SAME augmented bound must not receive the same
    verdict: slack in the clean bound is VACUOUS, slack in the residual is
    OVERDECLARED. Testing augmented/measured collapses them, which is why the
    implemented test is on the RESIDUAL.
    """
    from auditguard.audit import Verdict, audit
    M = 100.0
    loose_clean = Ledger("lc", unit="KB", basis="b")
    loose_clean.add("w", 500.0, Coverage.ON_LEDGER)
    loose_resid = Ledger("lr", unit="KB", basis="b")
    loose_resid.add("w", 60.0, Coverage.ON_LEDGER)
    loose_resid.add("slack", 440.0, Coverage.OFF_LEDGER)
    assert loose_clean.augmented_bound == pytest.approx(loose_resid.augmented_bound)
    a = audit(loose_clean, M, _synthetic_provenance=Provenance.MEASURED).verdict
    b = audit(loose_resid, M, _synthetic_provenance=Provenance.MEASURED).verdict
    assert a is Verdict.VACUOUS and b is Verdict.OVERDECLARED
