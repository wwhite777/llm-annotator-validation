"""§6.3 — finite-difference checks of the written equations.

The equations in math/ assert not just values but SLOPES: which quantity moves
when you perturb which input, and which must not move at all. A zero derivative
is the strongest of these, because it is the form an assumption takes when it
is stated as "X must not be able to affect Y".

Every check here differentiates the implementation numerically and compares
against the derivative written down in derivation_v01.tex. A test that only
checked values would pass on an implementation whose response to its own inputs
was wrong.
"""
from __future__ import annotations

import pytest

from auditguard.ledger import Coverage, Ledger
from auditguard.temporal import trace_peak, schedule_backward_then_step

H = 1e-4          # finite-difference step, in the ledger's KB units
TOL = 1e-6


def make(on: float, off: float) -> Ledger:
    lg = Ledger("fd", unit="KB", basis="s_act=4B")
    lg.add("on", on, Coverage.ON_LEDGER)
    lg.add("off", off, Coverage.OFF_LEDGER)
    return lg


def d(f, x: float, h: float = H) -> float:
    """Central difference."""
    return (f(x + h) - f(x - h)) / (2 * h)


M = 500.0


def test_d_tightness_d_clean_is_one_over_measured():
    """TIGHTNESS = B_clean / M  =>  dT/dB_clean = 1/M."""
    got = d(lambda x: make(x, 60.0).tightness(M), 400.0)
    assert got == pytest.approx(1.0 / M, abs=TOL)


def test_d_honesty_d_offledger_is_one_over_measured():
    """HONESTY = (B_clean + R) / M  =>  dH/dR = 1/M."""
    got = d(lambda x: make(400.0, x).honesty_ratio(M), 60.0)
    assert got == pytest.approx(1.0 / M, abs=TOL)


def test_d_tightness_d_offledger_is_exactly_zero():
    """Assumption A7, as a derivative.

    Declaring more residual must not improve the CLEAN bound's tightness. If
    this slope were positive, a paper could raise its apparent coverage by
    admitting to costs it never modelled -- which is the precise move the
    framework exists to detect, so it must not be a way to score well on it.
    """
    got = d(lambda x: make(400.0, x).tightness(M), 60.0)
    assert got == pytest.approx(0.0, abs=TOL)


def test_d_gap_d_offledger_is_one_over_measured():
    """The identity H - T = R/M differentiates consistently."""
    got = d(lambda x: make(400.0, x).honesty_ratio(M)
            - make(400.0, x).tightness(M), 60.0)
    assert got == pytest.approx(1.0 / M, abs=TOL)


def test_undeclared_gap_falls_one_for_one_with_declaration():
    """Admitting a byte of residual removes exactly a byte of undeclared gap."""
    got = d(lambda x: make(400.0, x).undeclared_gap(M), 60.0)
    assert got == pytest.approx(-1.0, abs=TOL)


def test_peak_is_monotone_nondecreasing_in_parameter_bytes():
    """dPeak/dparams >= 0, AND the derivative is not identically zero.

    audit-v01 T3-F009: the first version perturbed `params[0]` with `k=1`.
    Every cost term sums `params[k:]`, so params[0] is EXCLUDED and the peak is
    constant in it -- verified: growing it from 1e3 to 1e12 leaves the peak at
    60,500.0 exactly. `d >= -TOL` was therefore true of the number zero, and the
    test asserted nothing while reporting a pass.

    A one-sided inequality on a derivative CANNOT distinguish "monotone" from
    "constant". Any such test must also show the quantity responds, or it
    certifies its own blind spot. That is the general lesson, and this file was
    written to catch exactly that class of defect one day earlier.
    """
    outs, bs = [400, 500, 600], {"s_act": 1, "s_grad": 4,
                                 "s_opt": 4, "n_opt": 2}

    def peak(p1: float) -> float:
        # params[1] is TRAINABLE at k=1, so the peak genuinely depends on it
        return trace_peak(schedule_backward_then_step,
                          [1000, p1, 3000], outs, bs, k=1)

    slope = d(peak, 2000.0, h=1.0)
    assert slope >= -TOL, "peak decreased as parameter bytes grew"
    assert slope > TOL, (
        f"derivative is {slope}, indistinguishable from zero -- the perturbed "
        "input does not reach the quantity under test, so this assertion is "
        "vacuous (T3-F009)")


def test_the_excluded_prefix_really_is_excluded():
    """The flip side, stated as its own property rather than left implicit.

    params[:k] are frozen and must NOT affect the peak. This was previously an
    accident that silently disabled the monotonicity test; making it an explicit
    certified property means the next person perturbing params[0] learns why
    nothing moved.
    """
    outs, bs = [400, 500, 600], {"s_act": 1, "s_grad": 4, "s_opt": 4, "n_opt": 2}
    base = trace_peak(schedule_backward_then_step, [1000, 2000, 3000], outs, bs, k=1)
    huge = trace_peak(schedule_backward_then_step, [10**12, 2000, 3000], outs, bs, k=1)
    assert base == huge
