"""Certificates for typed units and provenance (T3 preconditions 1 and 2).

These pin the two defects that convention could not prevent: the KB/KiB
ambiguity that exceeded the effect A3 reported, and a formula-derived value
entering a measurement slot.
"""

from __future__ import annotations

import pytest

from auditguard.units import Provenance, Quantity, Unit, byte, kb, kib


# --- precondition 1: units are canonical and typed --------------------------
def test_the_kb_kib_ambiguity_that_broke_a3_is_now_representable_only_explicitly():
    """507.0 kB and 507.0 KiB are DIFFERENT quantities and cannot be confused."""
    a = kb(507.0, Provenance.DECLARED, "printed as kB")
    b = kib(507.0, Provenance.DECLARED, "printed as KiB")
    assert a.n_bytes == 507_000 and b.n_bytes == 519_168
    assert a.n_bytes != b.n_bytes
    # the ambiguity is larger than the discrepancy A3 reported (0.706 %)
    assert b.relative_to(a) > 0.02


def test_rendering_without_a_unit_is_refused():
    q = byte(522_834, Provenance.DERIVED, "Mcore")
    with pytest.raises(TypeError, match="explicit unit"):
        str(q)
    assert q.render(Unit.KIB).endswith("KiB")
    assert q.render(Unit.KB).endswith("kB")


def test_storage_is_integer_bytes_and_rounding_is_refused():
    with pytest.raises(TypeError):
        Quantity(507.5, Provenance.DERIVED)          # type: ignore[arg-type]
    with pytest.raises(ValueError, match="integral number of bytes"):
        kib(0.0001, Provenance.DERIVED, "sub-byte")


# --- precondition 2: estimates cannot masquerade as measurements ------------
def test_a_derived_value_cannot_be_used_as_a_measurement():
    """THE A3 DEFECT, as a type error.

    510.58 KiB is the output of Mact + Mgrad + Mopt -- an accounting model. A3
    compared it against a printed bound as though it were an observation.
    """
    derived = byte(522_834, Provenance.DERIVED, "Mcore = Mact+Mgrad+Mopt")
    with pytest.raises(TypeError, match="not MEASURED"):
        derived.as_measurement()


def test_a_declared_value_cannot_be_used_as_a_measurement():
    with pytest.raises(TypeError, match="not MEASURED"):
        kib(507.0, Provenance.DECLARED, "paper Table 8").as_measurement()


def test_a_measured_value_passes_the_gate():
    m = byte(933_888, Provenance.MEASURED, "instrumented peak")
    assert m.as_measurement() is m


def test_arithmetic_degrades_to_the_weakest_provenance():
    """A model term plus a measured term is a MODEL, not a measurement.

    Without this, one measured component would launder an entire derived sum
    into the measurement slot.
    """
    measured = byte(1000, Provenance.MEASURED, "m")
    derived = byte(2000, Provenance.DERIVED, "d")
    declared = byte(3000, Provenance.DECLARED, "c")

    assert (measured + derived).provenance is Provenance.DERIVED
    assert (derived + declared).provenance is Provenance.DECLARED
    assert (measured + measured).provenance is Provenance.MEASURED
    with pytest.raises(TypeError, match="not MEASURED"):
        (measured + derived).as_measurement()


def test_relative_difference_is_exact_in_bytes_before_dividing():
    printed = kb(507.0, Provenance.DECLARED, "printed")
    rederived = byte(510_580, Provenance.DERIVED, "rederived")
    assert rederived.relative_to(printed) == pytest.approx((510_580 - 507_000) / 507_000)


def test_the_flagship_figure_cannot_be_recovered_to_exact_bytes():
    """FOUND BY THIS SUITE ON ITS FIRST RUN.

    `510.58 KiB` is 522,833.92 bytes -- not integral. The published flagship
    number is a 2-decimal PRESENTATION, so the underlying byte count is not
    recoverable from it: any value in a ~10-byte window renders identically.

    That is a second, independent reason A3's 0.706 % discrepancy was not
    interpretable. The KB/KiB ambiguity (2.4 %) swamped it, and even fixing the
    unit leaves the operand unrecoverable from the artifact as published. It is
    also the argument for canonical integer bytes: a ledger that stores rounded
    unit figures cannot be re-derived, only re-rounded.
    """
    with pytest.raises(ValueError, match="integral number of bytes"):
        kib(510.58, Provenance.DERIVED, "the published Mcore figure")

    # the window that renders as 510.58 KiB spans several bytes
    lo, hi = 522_829, 522_839
    assert {round(n / 1024, 2) for n in range(lo, hi + 1)} & {510.58}
    assert byte(lo, Provenance.DERIVED).render(Unit.KIB) == \
           byte(lo + 5, Provenance.DERIVED).render(Unit.KIB)


# --- precondition 4: withdrawn artifacts are rejected automatically ---------
def test_a_withdrawn_artifact_cannot_be_loaded_by_code():
    """A withdrawal is only real when a consumer cannot silently succeed.

    A5's numbers were withdrawn in prose and kept being published: the script
    warned then wrote the CSV, a second experiment re-read it as `trusted: 1`,
    and the manifest indexed both. Moving files to `results/withdrawn/` with a
    README was still convention. This is the gate.
    """
    from auditguard.withdrawn import (WithdrawnArtifact, is_withdrawn,
                                      load_registry, load_result)
    reg = load_registry()
    assert reg, "the withdrawn registry must not be empty while A5 stands retracted"
    target = "results/withdrawn/a5b_cpu_peak_v1.csv"
    assert is_withdrawn(target)
    with pytest.raises(WithdrawnArtifact, match="WITHDRAWN"):
        load_result(target)


def test_live_artifacts_still_load():
    from auditguard.withdrawn import load_result
    assert load_result("results/a2_identifiability_v1.csv")
