"""Certificates for the LIMITS of the two diagnostics.

Kept separate from `test_audit.py` on purpose. Those 18 certificates back claims the
framework makes and meets. These pin four places where a diagnostic is weaker than
its name promises. Mixing them would let a known limitation inherit the credibility
of a working feature.

Every test here PASSES by asserting the defect is present. That is deliberate: a
fact worth keeping is worth certifying. If one of these starts failing, someone has
improved the diagnostic — good — and the spec, the names and the corpus design must
be revisited in the same commit.

Evidence: experiments/a2_diagnostic_identifiability_audit.py, frozen to
results/a2_identifiability_v1.csv.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from auditguard.units import Provenance
from auditguard.audit import Verdict, audit
from auditguard.ledger import Coverage, Ledger

MEASURED = 100.0        # ground truth: weights 60 + activations 40


# ------------------------------------------------------------------ D1
def test_coverage_cannot_separate_omission_from_overestimation():
    """Offsetting errors are invisible to coverage.

    `correct` models both real terms. `two_errors` omits a 40-unit term and
    inflates another by 40. Same clean bound, same coverage, same verdict — so
    coverage reports BOUND TIGHTNESS, not "how much of reality the model sees".

    The consequence is a design constraint, not a bug: measuring term coverage
    needs a term-level MEASURED breakdown. Most published papers report only a
    total, so H3 and H4 are answerable only on the subset that ships code or a
    profile. Size that subset before committing to N >= 30.
    """
    correct = Ledger("correct", basis="b").add("weights", 60).add("activations", 40)
    two_errors = Ledger("two_errors", basis="b").add("weights", 100)

    assert correct.clean_bound == two_errors.clean_bound
    a, b = audit(correct, MEASURED, _synthetic_provenance=Provenance.MEASURED), audit(two_errors, MEASURED, _synthetic_provenance=Provenance.MEASURED)
    assert a.coverage == pytest.approx(b.coverage)
    assert a.honesty == pytest.approx(b.honesty)
    assert a.verdict is b.verdict


def test_the_verdict_is_invariant_to_the_decomposition():
    """Any decomposition summing to the same clean bound gives the same verdict.

    This is why replacing the PLACEHOLDER terms in a1 does NOT change a1's result.
    Reconstructing the real ledger matters for term-level attribution (H3), not for
    the violation verdict — worth knowing before spending an afternoon on it and
    expecting the headline to move.
    """
    one = Ledger("one", basis="b").add("everything", 507.0)
    many = (Ledger("many", basis="b")
            .add("weights", 300.0).add("activations", 150.0)
            .add("gradients", 42.0).add("misc", 15.0))
    assert one.clean_bound == pytest.approx(many.clean_bound)
    assert audit(one, 512.8, _synthetic_provenance=Provenance.MEASURED).verdict is audit(many, 512.8, _synthetic_provenance=Provenance.MEASURED).verdict
    assert audit(one, 512.8, _synthetic_provenance=Provenance.MEASURED).coverage == pytest.approx(audit(many, 512.8, _synthetic_provenance=Provenance.MEASURED).coverage)


# ------------------------------------------------------------------ D2
def test_honesty_is_unbounded_and_rewards_vagueness():
    """One large vague exclusion buys arbitrary honesty at no cost.

    `audit(, _synthetic_provenance=Provenance.MEASURED)` applies its vacuity test to the clean bound only, so an augmented
    bound 100x the measurement still returns HOLDS_ONLY_AUGMENTED. A field-level
    "distribution of honesty" would rank the vaguest papers highest.

    Fix to propose, not to apply here: a symmetric OVERDECLARED verdict when
    augmented/measured exceeds a pre-registered threshold, plus a declaration
    granularity statistic so one catch-all term cannot masquerade as an itemised
    exclusion list.
    """
    slop = (Ledger("slop", basis="b").add("w", 60)
            .add("other", 10_000, Coverage.OFF_LEDGER, note="everything else"))
    r = audit(slop, MEASURED, _synthetic_provenance=Provenance.MEASURED)
    assert r.honesty > 50.0, "expected honesty to be inflatable without limit"
    assert r.verdict is Verdict.OVERDECLARED, (
            "R2 REPAIR (2026-08-05): the augmented bound is now tested for slack, "
            "so a guarantee rescued by an arbitrarily large declared exclusion is "
            "reported as OVERDECLARED. If this reverts to HOLDS_ONLY_AUGMENTED the "
            "repair has been lost.")


def test_vacuity_is_never_tested_against_the_augmented_bound():
    """The asymmetry behind D2, stated directly."""
    loose_clean = Ledger("loose_clean", basis="b").add("w", 500.0)
    loose_aug = (Ledger("loose_aug", basis="b").add("w", 60.0)
                 .add("slack", 440.0, Coverage.OFF_LEDGER))
    assert audit(loose_clean, MEASURED, _synthetic_provenance=Provenance.MEASURED).verdict is Verdict.VACUOUS
    # REPAIRED by R2 (2026-08-05): the augmented bound is now tested for slack
    # too, so a guarantee rescued by an arbitrarily large declared exclusion is
    # reported as OVERDECLARED rather than quietly holding.
    assert audit(loose_aug, MEASURED, _synthetic_provenance=Provenance.MEASURED).verdict is Verdict.OVERDECLARED
    assert loose_clean.augmented_bound == pytest.approx(loose_aug.augmented_bound)


# ------------------------------------------------------------------ D3
def test_two_denominators_for_share_are_now_each_NAMED():
    """R4 REPAIR (2026-08-05). The defect was one word `share` meaning two things:
    `breakdown()['share_of_clean']` divided by the clean bound while
    `component_shares()` divided by clean+off+unmodeled, so the same term read
    1.000 and 0.600. Both are now named at the API surface and the ambiguous
    accessor is gone. The VALUES still differ -- that is arithmetic, not a defect.
    """
    lg = Ledger("d3", basis="b")
    lg.add("w", 60.0, Coverage.ON_LEDGER)
    lg.add("act", 40.0, Coverage.OFF_LEDGER)

    by_clean = lg.shares_of_clean_bound()
    by_total = lg.shares_of_declared_total()
    assert by_clean["w"] == pytest.approx(1.0)
    assert by_total["w"] == pytest.approx(0.6)
    assert not hasattr(lg, "component_shares"), (
        "the un-named accessor must not come back -- it is the defect itself")
    assert "share_of_clean_bound" in lg.breakdown()["terms"][0]
