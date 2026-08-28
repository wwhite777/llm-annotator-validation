"""Typed quantities: canonical bytes, explicit units, and provenance.

WHY THIS MODULE EXISTS
----------------------
Two audit findings that were never repairable by convention:

**T3-F002 (units).** A3 called 507.0 and 510.58 "KB"; A4 divided byte counts by
1024 and called the same quantities KiB. The KB/KiB ambiguity is 2.4 % — 3.4x the
0.706 % effect A3 reported — and the SIGN of the discrepancy flips depending on
which convention each number uses (+3.12 % vs -1.65 %). So the flagship verdict
was determined by an unstated convention rather than by evidence. This project's
own rule is "report the denominator with every percentage"; it reported a
percentage whose UNIT was unstated.

**v04 (measurements).** T3's flagship treated a formula-derived value as a
measurement. `510.58` is the output of `Mact + Mgrad + Mopt` — an accounting
model — and was compared against a printed bound as though it were an
observation. A framework whose thesis is "a guarantee is only its accounting
model" cannot silently promote its own model output to evidence.

Neither is fixable by being careful. Both are fixed by making the distinction a
TYPE, so the checker refuses rather than the author remembering.

DESIGN
------
- Canonical storage is **integer bytes**. There is no float unit anywhere.
- A unit exists only at presentation, and must be named at the call site.
- Every quantity carries a `Provenance`, and arithmetic degrades to the weakest
  provenance of its operands: model + measurement = model.
- `Quantity.as_measurement()` raises unless the provenance really is MEASURED,
  so a derived value cannot enter a measurement slot by accident.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

__all__ = ["Unit", "Provenance", "Quantity", "kib", "kb", "byte"]


class Unit(Enum):
    """Presentation units. Never a storage format."""
    BYTE = ("B", 1)
    KIB = ("KiB", 1024)
    KB = ("kB", 1000)

    def __init__(self, label: str, factor: int) -> None:
        self.label = label
        self.factor = factor


class Provenance(Enum):
    """Where a number came from. Ordered weakest-first for degradation."""
    DECLARED = 0     # a paper stated it; no independent support
    DERIVED = 1      # output of a cost model / formula. NOT an observation
    MEASURED = 2     # produced by an instrument that passed a conservation check

    def weaker_of(self, other: "Provenance") -> "Provenance":
        return self if self.value <= other.value else other


@dataclass(frozen=True)
class Quantity:
    """An integer number of bytes, with provenance and an audit trail.

    `n_bytes` is exact. Constructing from a unit is lossy only if the caller
    supplies a non-integral byte count, which raises rather than rounding —
    silent rounding is how a 0.7 % discrepancy becomes unreadable.
    """

    n_bytes: int
    provenance: Provenance
    label: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.n_bytes, int):
            raise TypeError(
                f"{self.label or 'quantity'}: n_bytes must be an int, got "
                f"{type(self.n_bytes).__name__}. Canonical storage is integer "
                "bytes; convert at the boundary, not in the ledger.")
        if self.n_bytes < 0:
            raise ValueError(f"{self.label or 'quantity'}: negative bytes")

    # --- presentation: a unit must be named, every time ---------------------
    def to(self, unit: Unit) -> float:
        return self.n_bytes / unit.factor

    def render(self, unit: Unit) -> str:
        return f"{self.to(unit):.2f} {unit.label}"

    def __str__(self) -> str:                      # pragma: no cover - guardrail
        raise TypeError(
            f"{self.label or 'quantity'}: refusing to render without an explicit "
            "unit. Use .render(Unit.KIB) or .render(Unit.KB) — the KB/KiB "
            "ambiguity is 2.4 %, which exceeded the effect this project reported "
            "(audit T3-F002).")

    # --- arithmetic degrades provenance -------------------------------------
    def __add__(self, other: "Quantity") -> "Quantity":
        return Quantity(self.n_bytes + other.n_bytes,
                        self.provenance.weaker_of(other.provenance),
                        f"({self.label} + {other.label})")

    def __sub__(self, other: "Quantity") -> "Quantity":
        return Quantity(self.n_bytes - other.n_bytes,
                        self.provenance.weaker_of(other.provenance),
                        f"({self.label} - {other.label})")

    # --- the type gate ------------------------------------------------------
    def as_measurement(self) -> "Quantity":
        """Assert this really is an observation. Raises if it is not.

        The slot that A3 filled with a formula output. A DERIVED value entering
        here is the exact defect: an accounting model's own output compared
        against a bound as though it were independent evidence.
        """
        if self.provenance is not Provenance.MEASURED:
            raise TypeError(
                f"{self.label or 'quantity'}: provenance is "
                f"{self.provenance.name}, not MEASURED. A formula-derived or "
                "declared value may not be used as a measurement. If an "
                "instrument produced it, construct it with "
                "Provenance.MEASURED and a passing conservation check.")
        return self

    def relative_to(self, other: "Quantity") -> float:
        """(self - other) / other, exact in integer bytes before the divide."""
        if other.n_bytes == 0:
            raise ZeroDivisionError("relative_to a zero quantity")
        return (self.n_bytes - other.n_bytes) / other.n_bytes


def _from_unit(value: float, unit: Unit, provenance: Provenance,
               label: str) -> Quantity:
    exact = value * unit.factor
    if abs(exact - round(exact)) > 1e-6:
        raise ValueError(
            f"{label}: {value} {unit.label} is not an integral number of bytes "
            f"({exact}). Supply bytes directly rather than letting the ledger "
            "round — the rounding is larger than the effects being audited.")
    return Quantity(int(round(exact)), provenance, label)


def byte(n: int, provenance: Provenance, label: str = "") -> Quantity:
    """Canonical construction. REJECTS a fractional count -- never truncates.

    `int(n)` silently made byte(1.9) == 1. A canonical-byte constructor that
    rounds is the same class of defect as a ledger that stores rounded unit
    figures: the loss is invisible and larger than the effects being audited.
    """
    if isinstance(n, bool) or not isinstance(n, (int, float)):
        raise TypeError(f"{label or 'byte'}: expected a number, got {type(n).__name__}")
    if float(n) != int(n):
        raise ValueError(
            f"{label or 'byte'}: {n} is not a whole number of bytes. Canonical "
            "storage is exact integer bytes; truncating here hides the very "
            "rounding this module exists to prevent.")
    return Quantity(int(n), provenance, label)


def kib(value: float, provenance: Provenance, label: str = "") -> Quantity:
    return _from_unit(value, Unit.KIB, provenance, label)


def kb(value: float, provenance: Provenance, label: str = "") -> Quantity:
    return _from_unit(value, Unit.KB, provenance, label)
