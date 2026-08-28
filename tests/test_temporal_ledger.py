"""Certificates for the temporal ledger: peak cost is a MAX, not a SUM.

These pin the 2026-08-03/04 finding that the additive frame `auditguard` inherited
from the papers it audits is the wrong frame for peak memory, and that the size of
the error exceeds the discrepancies the case study was built on.

They run on a synthetic block structure so the suite has no dependency on any
external artifact. The flagship numbers themselves are frozen in
results/a4_temporal_ledger_v1.csv by experiments/a4_temporal_ledger.py.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from auditguard.units import Provenance
from auditguard.audit import Verdict, audit
from auditguard.ledger import Coverage, Ledger
from auditguard.temporal import (LifetimeTrace, additive_total,
                                 schedule_backward_then_step,
                                 schedule_forward_only,
                                 schedule_fused_per_layer_step)

# A ResNet-ish shape: most parameters late, most activation elements early. That
# opposition is what makes the two frames disagree, and it is generic -- any
# convolutional trunk has it.
PARAMS = [464, 4672, 14528, 57728, 650]
OUTS = [16384, 16384, 8192, 4096, 10]
BS = {"s_act": 2, "s_grad": 2, "s_opt": 4, "n_opt": 1}
K = 1


def test_the_additive_total_is_not_the_temporal_peak():
    """THE FINDING. A sum of category totals is not a maximum over lifetimes."""
    add = additive_total(PARAMS, OUTS, BS, K)
    peak = schedule_backward_then_step(PARAMS, OUTS, BS, K).peak
    assert peak < add, "the additive model should strictly over-state this schedule"
    assert add - peak > 0.01 * peak, (
        "the frames must differ by more than rounding, or the finding is trivial")


def test_the_additive_model_over_states_never_under_states():
    """DIRECTION MATTERS, and it is not symmetric.

    Over-stating means the guarantee still HOLDS -- but with slack the paper never
    declares, and slack is what this project calls uninformative. A bound that
    could not have been violated is not a guarantee; it is a large number.
    """
    add = additive_total(PARAMS, OUTS, BS, K)
    for sched in (schedule_backward_then_step, schedule_fused_per_layer_step,
                  schedule_forward_only):
        assert sched(PARAMS, OUTS, BS, K).peak <= add


def test_the_peak_is_schedule_dependent():
    """Two legitimate implementations of the SAME mathematics, two peaks.

    So a bound that does not state its schedule is under-specified, and no paper
    in the corpus states one. This is the reporting-protocol consequence.
    """
    std = schedule_backward_then_step(PARAMS, OUTS, BS, K).peak
    fused = schedule_fused_per_layer_step(PARAMS, OUTS, BS, K).peak
    assert fused < std, "fusing the optimizer step must lower the peak"
    assert std - fused > 0.01 * fused


def test_activations_and_gradients_are_never_both_at_their_totals():
    """The mechanism, stated as a certificate rather than an argument.

    Walk the trace and check that at no instant does the live total reach the sum
    of the category totals. If it ever did, the additive frame would be right.
    """
    add = additive_total(PARAMS, OUTS, BS, K)
    t = schedule_backward_then_step(PARAMS, OUTS, BS, K)
    assert max(e["live_bytes"] for e in t.events) < add


def test_the_verdict_can_flip_on_the_frame_alone():
    """Same bound, same system, no measurement changed -- only the frame.

    This is the result the paper should open on: the verdict is a property of the
    accounting model, which is the project's own thesis one level up.
    """
    bound = 507.0
    add_kib = additive_total(PARAMS, OUTS, BS, K) / 1024.0
    peak_kib = schedule_backward_then_step(PARAMS, OUTS, BS, K).peak / 1024.0
    assert peak_kib < bound < add_kib, (
        "fixture no longer straddles the bound; the flip is not being tested")

    lg = Ledger("as_printed", unit="KB", basis=None)
    lg.add("printed total", bound, Coverage.ON_LEDGER)
    assert audit(lg, add_kib, tolerance=0.002, _synthetic_provenance=Provenance.MEASURED).verdict is Verdict.UNDECLARED_OVERRUN
    assert audit(lg, peak_kib, tolerance=0.002, _synthetic_provenance=Provenance.MEASURED).verdict is Verdict.HOLDS


def test_the_modelling_gap_exceeds_the_discrepancy_it_would_explain():
    """The reason the flagship cannot open on a 0.7 % discrepancy.

    The gap between the two FRAMES is several times the gap between the printed
    number and its own re-derivation. A discrepancy smaller than the modelling
    error of the frame that produced it is not interpretable.
    """
    printed, rederived = 507.0, 510.58
    add_kib = additive_total(PARAMS, OUTS, BS, K) / 1024.0
    peak_kib = schedule_backward_then_step(PARAMS, OUTS, BS, K).peak / 1024.0
    reported_gap = rederived - printed
    frame_gap = add_kib - peak_kib
    assert frame_gap > 2 * reported_gap


def test_a_trace_cannot_free_what_it_never_allocated():
    """Sanity: the accounting inside the accounting tool has to balance too."""
    t = LifetimeTrace.with_resident("t", 100.0, "resident")
    t.alloc("x", 50.0)
    t.free("x", 50.0)
    assert t.live == pytest.approx(100.0)
    with pytest.raises(ValueError):
        t.free("y", 1000.0)


def test_every_schedule_returns_to_its_resident_floor_or_above():
    """No schedule may end below the persistent optimizer state."""
    opt = sum(PARAMS[K:]) * BS["s_opt"] * BS["n_opt"]
    for sched in (schedule_backward_then_step, schedule_fused_per_layer_step):
        assert sched(PARAMS, OUTS, BS, K).live == pytest.approx(opt)


# A5 (measured) certificates DELETED 2026-08-05.
#
# `test_the_ledger_error_has_two_components_of_opposite_sign` asserted a
# WITHDRAWN empirical claim and could only ever skip. A skipped test in a
# protocol-only suite presents missing evidence as suite success; rewriting it
# into a substitute passing test would preserve the same illusion. The
# withdrawal registry (results/WITHDRAWN.json) already records why the claim is
# unavailable, and the deferred measurement-extension gate carries the
# obligation to supply it.
