"""Cost models as explicit ledgers.

THE CENTRAL CLAIM
-----------------
Every resource guarantee in ML systems -- a memory bound, an energy bound, a
latency bound -- is a statement about a COST MODEL, not about a machine.  The
theorem is usually trivial once its cost expression is granted.  All of the
intellectual content sits in what the accounting covers and what it silently
omits, so an unstated basis turns a guarantee into a claim.

This module makes the accounting explicit.  A cost model is a set of TERMS, each
carrying a coverage status:

    ON_LEDGER   counted inside the published bound
    OFF_LEDGER  known to exist, deliberately excluded, and (this is the point)
                DECLARED -- so a reader can add it back
    UNMODELED   discovered by measurement, absent from the model entirely

A guarantee is valid only on the sub-algebra its on-ledger terms generate. The
honest object to publish is not the clean bound but the pair

    (B_clean, residual)     and the AUGMENTED bound B_clean + declared off-ledger

Two diagnostics follow, and neither requires a second system to define:

    TIGHTNESS   = on-ledger / measured TOTAL   how tight the published bound is
    HONESTY     = (on + off) / measured        how much it sees OR admits to missing

A model can have poor tightness and perfect honesty -- that is a good model with a
narrow scope.  Poor honesty is the failure: cost that is neither counted nor
declared. That gap is where every violated guarantee in this corpus lives.

REPAIR, 2026-08-03 -- read this before using `coverage_ratio`
-------------------------------------------------------------
The quantity above was called COVERAGE and described as "how much of reality the
model sees".  It is not.  Measured on 2026-08-03 (A2, frozen in
results/a2_identifiability_v1.csv): a model that OMITS a 40-unit term while
OVERESTIMATING another by 40 scores exactly 1.0000, identical to a model that gets
both right.  Only the TOTAL enters, so the quantity reads bound TIGHTNESS and is
blind to term-level error.

So the single name is split into two, and neither is allowed to borrow the other's
authority:

    tightness(measured_total)          needs only a total -- always computable
    term_coverage(measured_by_term)    needs a per-term measurement -- usually NOT
                                       available, and returns None when it is not

`coverage_ratio` is retained as an alias of `tightness` because the audit vocabulary
and its certificates are built on it, but it must be REPORTED as tightness.  Term
coverage that cannot be computed is reported as undefined, never silently replaced
by tightness.
"""

from __future__ import annotations

import math

from dataclasses import dataclass, field
from enum import Enum

__all__ = ["Coverage", "Term", "Ledger", "BYTES", "VAGUE_NAME_HINTS"]

# Catch-all names seen in published cost models. Used only to FLAG a declaration as
# a candidate for vagueness in the granularity report -- never to decide a verdict.
# The auditor sets Term.vague explicitly; this list exists so nobody has to notice
# an 'other: 10000' by eye across thirty papers.
VAGUE_NAME_HINTS = ("other", "misc", "miscellaneous", "overhead", "etc",
                    "remainder", "residual", "unaccounted", "various")


def looks_vague(name: str) -> bool:
    """Heuristic flag for an unnamed catch-all term. Advisory, never decisive."""
    low = name.strip().lower()
    return any(h == low or low.startswith(h + " ") or low.startswith(h + "_")
               or low.startswith(h + ":") or low.startswith(h + "-")
               for h in VAGUE_NAME_HINTS)


class Coverage(str, Enum):
    ON_LEDGER = "on_ledger"
    OFF_LEDGER = "off_ledger"     # known, excluded, declared
    UNMODELED = "unmodeled"       # discovered by measurement; the real problem


@dataclass(frozen=True)
class Term:
    """One line item in a cost model."""
    name: str
    value: float                  # in the ledger's unit (bytes, joules, ms)
    coverage: Coverage = Coverage.ON_LEDGER
    note: str = ""
    vague: bool = False           # declared as an unnamed catch-all ("other: 10000")

    def __post_init__(self):
        # NON-FINITE FIRST (audit-v01 T3-F010). `nan < 0` is False, so a NaN
        # term sailed through the negativity check and produced a ledger whose
        # clean_bound was nan -- every downstream diagnostic then returned nan
        # and every comparison against it returned False, so nothing failed and
        # nothing was true. A quantity that is not a number is not a small
        # error in a cost model; it is the absence of one.
        if not math.isfinite(self.value):
            raise ValueError(
                f"term {self.name!r} has non-finite cost {self.value!r}. A "
                "ledger term must be a finite number of units.")
        if self.value < 0:
            raise ValueError(f"term {self.name!r} has negative cost")

    @property
    def is_vague(self) -> bool:
        """Explicit auditor flag, or a name that reads as a catch-all."""
        return self.vague or looks_vague(self.name)


# Per-parameter byte bases seen in the wild. Declaring which one you use is the
# single cheapest fix for cross-paper comparability -- three papers in one cluster
# using 6, ~8 and a five-component convention cannot be compared at all.
BYTES = {
    "fp32_weight_only": 4.0,
    "fp32_weight_grad": 8.0,
    "fp32_adam": 16.0,                 # weight + grad + 2 moments
    # FP16 weight (2) + FP16 gradient (2) + FP32 master (4) = 8, not 6. The
    # table said 6.0 while its own comment enumerated 8 bytes -- a basis table
    # that contradicts itself cannot make anything comparable, which is the one
    # job it has (audit v04-r1 follow-up, 2026-08-05).
    "mixed_fp16_master_fp32": 8.0,
    "mixed_fp16_adam": 18.0,
    "int8_weight_only": 1.0,
}


@dataclass
class Ledger:
    """A declared cost model, in one unit, with its coverage stated."""

    name: str
    unit: str = "bytes"
    terms: list[Term] = field(default_factory=list)
    basis: str | None = None          # e.g. "fp32_adam"; None = undeclared (a defect)

    def add(self, name: str, value: float,
            coverage: Coverage = Coverage.ON_LEDGER, note: str = "") -> "Ledger":
        # CANONICAL TERM IDENTITY (audit-v01 T3-F013). Two terms with the same
        # name used to be appended and silently summed: adding "act"=10 and
        # "act"=25 gave a bound of 35 across two rows that a reader would read
        # as one concept measured twice. Term-level attribution is meaningless
        # without term identity, and this framework's entire subject is that
        # totals hide their decomposition. A caller who really means to combine
        # them must say so, by passing one term with the summed value.
        if any(t.name == name for t in self.terms):
            raise ValueError(
                f"duplicate term name {name!r} in ledger {self.name!r}. Term "
                "names are identities, not labels; merge them explicitly or "
                "give them distinct names.")
        self.terms.append(Term(name, value, coverage, note))
        return self

    # --- the three sums ---------------------------------------------------------
    def _sum(self, cov: Coverage) -> float:
        return float(sum(t.value for t in self.terms if t.coverage is cov))

    @property
    def clean_bound(self) -> float:
        """B_clean -- what the paper publishes as its guarantee."""
        return self._sum(Coverage.ON_LEDGER)

    @property
    def declared_off_ledger(self) -> float:
        return self._sum(Coverage.OFF_LEDGER)

    @property
    def unmodeled(self) -> float:
        return self._sum(Coverage.UNMODELED)

    @property
    def augmented_bound(self) -> float:
        """B_clean + everything the model admits it excluded.

        This is the number that should appear beside the clean bound in any paper
        making a resource guarantee. It costs one column and it is the difference
        between a guarantee and a claim.
        """
        return self.clean_bound + self.declared_off_ledger

    # --- diagnostics ------------------------------------------------------------
    def coverage_ratio(self, measured: float) -> float:
        """DEPRECATED NAME -- this is tightness. Kept for the audit vocabulary."""
        return self.tightness(measured)

    # --- R1: the split the name "coverage" could not honestly carry ----------
    def tightness(self, measured_total: float) -> float:
        """clean bound / measured TOTAL. Needs only a total; always computable.

        This is what `coverage` always computed. It reads BOUND TIGHTNESS, not
        "how much of reality the model sees": omitting a 40-unit term while
        overestimating another by 40 scores exactly 1.0000, identical to a
        correct model (D1, frozen in results/a2_identifiability_v1.csv).
        """
        return self.clean_bound / measured_total if measured_total > 0 else float("nan")

    def term_coverage(self, measured_by_term: dict[str, float] | None) -> float | None:
        """Sum_t min(model_t, measured_t) / Sum_t measured_t.

        The quantity the name "coverage" promised. Requires a PER-TERM
        measurement, which most papers do not publish -- so it returns None,
        explicitly undefined, rather than silently falling back to tightness.
        """
        if not measured_by_term:
            return None
        # VALIDATE THE MEASUREMENT (audit-v02 F011). Without this the function
        # accepted anything: NaN propagated straight through to the returned
        # coverage; a negative value returned None as though no measurement had
        # been supplied; and an INFINITE measurement returned 0.0 -- a plausible
        # finite coverage manufactured from an unusable input, which is the
        # worst of the three because nothing downstream can tell it apart from a
        # real zero.
        for name, v in measured_by_term.items():
            if not isinstance(v, (int, float)) or isinstance(v, bool):
                raise TypeError(
                    f"term_coverage: measurement for {name!r} is "
                    f"{type(v).__name__}, not a number")
            if not math.isfinite(v):
                raise ValueError(
                    f"term_coverage: measurement for {name!r} is {v!r}. A "
                    "non-finite measurement is not a measurement.")
            if v < 0:
                raise ValueError(
                    f"term_coverage: measurement for {name!r} is negative "
                    f"({v}). A measured resource cost cannot be below zero.")
        total = float(sum(measured_by_term.values()))
        if total <= 0:
            return None
        model = {t.name: t.value for t in self.terms if t.coverage is Coverage.ON_LEDGER}
        num = sum(min(model.get(k, 0.0), v) for k, v in measured_by_term.items())
        return num / total

    # --- R3: declaration granularity ----------------------------------------
    def declaration_granularity(self) -> dict:
        """How much declared mass hides in unnamed catch-alls.

        A ledger with one "other: 10000" is not the same object as one with six
        named exclusions, and honesty alone cannot tell them apart (D2).
        """
        off = [t for t in self.terms if t.coverage is Coverage.OFF_LEDGER]
        mass = float(sum(t.value for t in off))
        vague = [t for t in off if t.is_vague]
        return {
            "n_declared_exclusions": len(off),
            "declared_off_ledger_mass": mass,
            "n_vague_declarations": len(vague),
            "vague_share_of_declared": (sum(t.value for t in vague) / mass)
                                        if mass > 0 else None,
            "vague_term_names": [t.name for t in vague],
        }

    def honesty_ratio(self, measured: float) -> float:
        """Share the model either counts OR explicitly declares it excludes.

        Honesty < 1 means cost exists that is neither counted nor admitted. That
        is the defect; low coverage with high honesty is merely a narrow scope.
        """
        return self.augmented_bound / measured if measured > 0 else float("nan")

    def undeclared_gap(self, measured: float) -> float:
        """measured - augmented. Positive means the model missed cost it never named."""
        return measured - self.augmented_bound

    def breakdown(self) -> dict:
        return {
            "name": self.name,
            "unit": self.unit,
            "basis": self.basis,
            "basis_declared": self.basis is not None,
            "clean_bound": self.clean_bound,
            "declared_off_ledger": self.declared_off_ledger,
            "unmodeled": self.unmodeled,
            "augmented_bound": self.augmented_bound,
            "n_terms": len(self.terms),
            "terms": [
                {"name": t.name, "value": t.value, "coverage": t.coverage.value,
                 "share_of_clean_bound": (t.value / self.clean_bound) if self.clean_bound else None,
                 "note": t.note}
                for t in self.terms
            ],
        }

    def shares_of_declared_total(self) -> dict[str, float]:
        """Every component-level percentage must be reported with its denominator.

        A '7-42% overhead' range quoted without saying 'of what' is unfalsifiable,
        and is how a term lands outside its own printed range without anyone
        noticing.
        """
        total = self.clean_bound + self.declared_off_ledger + self.unmodeled
        if total <= 0:
            return {}
        return {t.name: t.value / total for t in self.terms}

    def shares_of_clean_bound(self) -> dict[str, float]:
        """The OTHER denominator, named. R4: two denominators existed in this
        module under one word `share`; the same term read 1.000 and 0.600 (D3)."""
        if self.clean_bound <= 0:
            return {}
        return {t.name: t.value / self.clean_bound for t in self.terms}
