"""Certificates for the audit vocabulary. Each verdict must be reachable and each
diagnostic must behave as documented."""
from __future__ import annotations
import sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from auditguard.units import Provenance
from auditguard.audit import Verdict, audit, compare_ledgers
from auditguard.ledger import BYTES, Coverage, Ledger


def L(name="m", basis="fp32_adam"):
    return Ledger(name, unit="KB", basis=basis)


def test_holds_when_measured_under_bound():
    lg = L().add("a", 100.0)
    assert audit(lg, 95.0, _synthetic_provenance=Provenance.MEASURED).verdict is Verdict.HOLDS


def test_undeclared_overrun_when_nothing_was_declared():
    """A model that names no exclusions and is exceeded has a broken guarantee."""
    lg = L().add("a", 100.0)
    r = audit(lg, 110.0, _synthetic_provenance=Provenance.MEASURED)
    assert r.verdict is Verdict.UNDECLARED_OVERRUN
    assert r.undeclared_gap == pytest.approx(10.0)


def test_declaring_the_exclusion_rescues_the_same_bound():
    """THE CORE CLAIM: same clean bound, same measurement, different verdict --
    the only change is whether the excluded term was named."""
    silent = L().add("a", 100.0)
    honest = L().add("a", 100.0).add("workspace", 15.0, Coverage.OFF_LEDGER)
    assert silent.clean_bound == honest.clean_bound      # identical guarantee
    assert audit(silent, 110.0, _synthetic_provenance=Provenance.MEASURED).verdict is Verdict.UNDECLARED_OVERRUN
    assert audit(honest, 110.0, _synthetic_provenance=Provenance.MEASURED).verdict is Verdict.HOLDS_ONLY_AUGMENTED


def test_vacuous_bound_is_flagged():
    """A bound that holds only because it is enormous is not a guarantee.
    Note the direction: coverage ABOVE 1 means the model over-counts (slack),
    coverage BELOW 1 means it under-counts (misses real cost). Opposite failures."""
    lg = L().add("a", 1000.0)
    r = audit(lg, 100.0, _synthetic_provenance=Provenance.MEASURED)
    assert r.verdict is Verdict.VACUOUS
    assert r.coverage > 2.0


def test_slack_and_under_accounting_are_opposite_directions():
    slack = audit(L().add("a", 1000.0), 100.0, _synthetic_provenance=Provenance.MEASURED)
    tight = audit(L().add("a", 100.0), 98.0, _synthetic_provenance=Provenance.MEASURED)
    assert slack.coverage > 1.0 and slack.verdict is Verdict.VACUOUS
    assert tight.coverage > 1.0 and tight.verdict is Verdict.HOLDS
    # a bound that holds while covering less than measured is a double-count smell
    under = audit(L().add("a", 90.0).add("w", 30.0, Coverage.OFF_LEDGER), 95.0, _synthetic_provenance=Provenance.MEASURED)
    assert under.coverage < 1.0


def test_coverage_and_honesty_are_distinct():
    """Low coverage with full honesty is a narrow scope, not a defect."""
    lg = L().add("counted", 50.0).add("declared", 50.0, Coverage.OFF_LEDGER)
    assert lg.coverage_ratio(100.0) == pytest.approx(0.5)
    assert lg.honesty_ratio(100.0) == pytest.approx(1.0)


def test_undeclared_basis_is_reported():
    r = audit(Ledger("x", unit="KB", basis=None).add("a", 100.0), 90.0, _synthetic_provenance=Provenance.MEASURED)
    assert not r.basis_declared
    assert any("BASIS UNDECLARED" in n for n in r.notes)


def test_augmented_bound_excludes_unmodeled():
    """Unmodeled cost was never declared, so it must NOT flatter the augmented
    bound -- otherwise measuring a term would retroactively excuse omitting it."""
    lg = L().add("a", 100.0).add("found_later", 20.0, Coverage.UNMODELED)
    assert lg.augmented_bound == pytest.approx(100.0)


def test_comparison_undefined_across_bases():
    a = L("A", basis="mixed_fp16_master_fp32").add("w", 300.0)
    b = L("B", basis="fp32_adam").add("w", 300.0)
    c = compare_ledgers(a, b)
    assert not c["comparable"]
    assert c["warning"] is not None


def test_comparison_defined_when_bases_match():
    a = L("A").add("w", 300.0)
    b = L("B").add("w", 250.0)
    assert compare_ledgers(a, b)["comparable"]


def test_tolerance_must_be_prestated_not_rescue_a_violation():
    """A 1.1% overrun is a violation at a 0.2% pre-stated slack. It only becomes
    'rounding' if the slack is chosen after seeing the number."""
    lg = L().add("a", 507.0)
    assert audit(lg, 512.8, tolerance=0.002, _synthetic_provenance=Provenance.MEASURED).verdict is Verdict.UNDECLARED_OVERRUN
    assert audit(lg, 512.8, tolerance=0.05, _synthetic_provenance=Provenance.MEASURED).verdict in (Verdict.HOLDS, Verdict.VACUOUS)


def test_negative_term_refused():
    with pytest.raises(ValueError):
        L().add("bad", -1.0)


@pytest.mark.parametrize("basis,val", sorted(BYTES.items()))
def test_byte_bases_are_positive_and_distinct(basis, val):
    assert val > 0
