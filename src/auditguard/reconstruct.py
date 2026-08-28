"""Gate T3-A — can a published resource guarantee be reconstructed at all?

The screen this module implements answers ONE question per candidate paper,
and deliberately refuses to answer any other:

    does a TERM-LEVEL ledger exist -- a per-term, per-layer or per-block
    breakdown of the resource claim -- or is only a single total available?

Why this is the gate rather than a detail. `test_the_verdict_is_invariant_to_
the_decomposition` proves that coverage, honesty and the verdict depend only on
totals. So term-level attribution needs a term-level MEASUREMENT, and if papers
publish only totals, the corpus study cannot ask the question it was designed
to ask. Per preregistration_v01.md §5, if fewer than half of five screened
papers yield a term-level ledger, k becomes the headline and the paper changes
shape. That rule was fixed before any candidate was read.

The screen is deliberately blunt. It does not judge whether a paper is correct,
whether its number is right, or whether its method is good. It reports only
what a reader could reconstruct, which is the property the paper is about.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class Reconstructibility(str, Enum):
    """Screen outcome. Ordered from most to least reconstructible."""

    TERM_LEVEL = "term_level"      # a per-term/layer/block breakdown exists
    TOTAL_ONLY = "total_only"      # a number exists, but only as one total
    NO_ARTIFACT = "no_artifact"    # the claim is printed and nothing supports it
    UNREADABLE = "unreadable"      # an artifact exists but cannot be parsed


# --- classification (rebuilt 2026-08-07 after audit-v01 T3-F004) ------------
# The previous version matched SUBSTRINGS OF KEY NAMES: "activation_accuracy"
# contains "act", "gradient_norm" contains "grad", so accuracy metrics were
# classified as memory terms, while a conventional {"terms":[{name,value}]}
# ledger produced paths like terms[0].name and matched nothing. It failed in
# both directions and its output (k=1, n=4) measured naming conventions.
#
# The discriminator is now UNIT EVIDENCE, not name similarity: a resource
# quantity names its unit or sits in a declared term structure. An accuracy
# does not, and cannot be made one by resembling a word.

RESOURCE_UNIT = ("_kb", "_kib", "_mb", "_mib", "_gb", "_bytes", "_b",
                 "bytes", "memory", "sram", "dram", "footprint", "size")
# Explicitly NOT resources, however they are named. Checked first.
NON_RESOURCE = ("accuracy", "acc", "norm", "loss", "epoch", "lr", "rate",
                "score", "ppl", "perplexity", "time", "sec", "ms", "auc",
                "f1", "precision", "recall", "seed", "step", "iter")
TOTAL_HINTS = ("total", "core", "train", "peak", "sum", "overall", "footprint")
# Keys whose VALUE is a list of per-unit records (a declared decomposition)
STRUCTURAL_TERM_KEYS = ("terms", "layers", "blocks", "components", "modules",
                        "items", "breakdown")


def _leaf(path: str) -> str:
    return path.lower().split(".")[-1].split("[")[0]


def _is_resource_term(path: str) -> bool:
    """A leaf is a resource TERM iff it names a unit and is not an aggregate."""
    k = _leaf(path)
    if any(n == k or k.endswith("_" + n) or k.startswith(n + "_")
           for n in NON_RESOURCE):
        return False
    if any(t in k for t in TOTAL_HINTS):
        return False
    return any(u in k for u in RESOURCE_UNIT)


def _structural_terms(doc, seen=None) -> int:
    """Count entries in an explicitly declared decomposition.

    A paper that publishes {"terms":[{"name":...,"value":...}]} HAS a per-term
    ledger regardless of what its keys are called. Name-matching could never
    see this, which is half of why the first screen was wrong.
    """
    top = seen is None
    seen = set() if top else seen
    if isinstance(doc, dict):
        for key, val in doc.items():
            if key.lower() in STRUCTURAL_TERM_KEYS and isinstance(val, list):
                for e in val:
                    if not isinstance(e, dict):
                        continue
                    has_name = any(k.lower() in ("name", "term", "id", "label")
                                   for k in e)
                    has_num = any(isinstance(v, (int, float))
                                  and not isinstance(v, bool) for v in e.values())
                    has_unit = any(_is_resource_term(k) or
                                   str(e.get("name", "")).lower() in
                                   ("activations", "gradients", "optimizer",
                                    "weights", "params", "parameters")
                                   for k in e)
                    if has_name and has_num and (has_unit or "value" in
                                                 {k.lower() for k in e}):
                        label = str(e.get("name") or e.get("term")
                                    or e.get("label") or e.get("id"))
                        seen.add(label)
            _structural_terms(val, seen)
    elif isinstance(doc, list):
        for v in doc:
            _structural_terms(v, seen)
    return len(seen) if top else 0


@dataclass
class Candidate:
    """One paper under screen. Every field is declared, none inferred."""

    name: str
    claim_type: str                 # e.g. "peak SRAM", "training memory"
    where_claimed: str              # file:line or table name in the manuscript
    artifact: Path | None           # the file holding the underlying numbers
    published_value: float | None   # what the paper PRINTS, if known
    note: str = ""


@dataclass
class ScreenResult:
    candidate: str
    outcome: Reconstructibility
    n_terms: int
    term_names: list[str] = field(default_factory=list)
    published_value: float | None = None
    reconstructed_total: float | None = None
    detail: str = ""

    @property
    def is_term_level(self) -> bool:
        return self.outcome is Reconstructibility.TERM_LEVEL


def _isnum(v: str) -> bool:
    try:
        float(v)
        return True
    except (TypeError, ValueError):
        return False


def _numeric_leaves(obj, prefix: str = "") -> dict[str, float]:
    """Every numeric leaf in a JSON document, keyed by its dotted path."""
    out: dict[str, float] = {}
    if isinstance(obj, bool):
        return out
    if isinstance(obj, (int, float)):
        out[prefix] = float(obj)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            out.update(_numeric_leaves(v, f"{prefix}.{k}" if prefix else str(k)))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.update(_numeric_leaves(v, f"{prefix}[{i}]"))
    return out


def screen(c: Candidate) -> ScreenResult:
    """Screen one candidate. No verdict about correctness is produced."""
    if c.artifact is None or not Path(c.artifact).exists():
        return ScreenResult(c.name, Reconstructibility.NO_ARTIFACT, 0,
                            published_value=c.published_value,
                            detail="the paper prints a figure and no artifact "
                                   "on this machine supports it")
    path = Path(c.artifact)
    try:
        if path.suffix in (".csv", ".tsv"):
            # Tabular: the COLUMN HEADERS are the candidate term names. A table
            # with one resource column per row publishes a total per
            # configuration, not a decomposition -- that distinction is the
            # whole gate, so it is made structurally rather than by eye.
            import csv as _csv
            delim = "\t" if path.suffix == ".tsv" else ","
            with path.open(newline="") as fh:
                rows = list(_csv.DictReader(fh, delimiter=delim))
            doc = {h: [r.get(h) for r in rows] for h in (rows[0] if rows else {})}
            doc = {h: [float(v) for v in vs
                       if v not in (None, "") and _isnum(v)]
                   for h, vs in doc.items()}
            doc = {h: vs for h, vs in doc.items() if vs}
        else:
            doc = json.loads(path.read_text())
    except (json.JSONDecodeError, UnicodeDecodeError, IndexError, KeyError) as exc:
        return ScreenResult(c.name, Reconstructibility.UNREADABLE, 0,
                            published_value=c.published_value,
                            detail=f"artifact present but unparseable: {exc}")

    leaves = _numeric_leaves(doc)
    if not leaves and not _structural_terms(doc):
        return ScreenResult(c.name, Reconstructibility.NO_ARTIFACT, 0,
                            published_value=c.published_value,
                            detail="artifact parsed but holds no numbers")

    # COUNT DISTINCT LEAF CONCEPTS, not path instances. A table with one
    # memory column and 28 rows has 28 numeric paths and ONE concept: it
    # publishes a total per configuration, not a decomposition. The auditor
    # named this about md-asb's "143 terms"; I rebuilt the classifier without
    # fixing it and it immediately produced k=2 by counting p2's 28 rows of a
    # single column as 28 terms. Distinctness is the whole point of the word
    # "term".
    named = sorted({_leaf(p) for p in leaves if _is_resource_term(p)})
    structural = _structural_terms(doc)
    n_terms = max(len(named), structural)

    if n_terms >= 2:
        how = ("a declared decomposition" if structural >= 2
               else "unit-bearing per-term keys")
        return ScreenResult(
            c.name, Reconstructibility.TERM_LEVEL, n_terms,
            term_names=named[:12], published_value=c.published_value,
            detail=f"{n_terms} resource terms via {how}")
    return ScreenResult(
        c.name, Reconstructibility.TOTAL_ONLY, n_terms,
        term_names=named, published_value=c.published_value,
        detail="numbers exist but no per-term resource breakdown; only a "
               "total is reconstructible")


def gate_verdict(results: list[ScreenResult]) -> tuple[bool, str]:
    """The PRE-STATED rule from preregistration_v01.md §5.

    Returns (sweep_proceeds_as_designed, explanation). The threshold is fixed
    at half and is not a parameter, because a threshold that can be passed in
    is a threshold that can be chosen after seeing k.
    """
    n = len(results)
    k = sum(r.is_term_level for r in results)
    if n == 0:
        return False, "no candidates screened -- the gate cannot be evaluated"
    if k * 2 >= n:
        return True, (f"{k} of {n} papers yield a term-level ledger; the "
                      "reconstruction sweep proceeds as designed")
    return False, (f"only {k} of {n} papers yield a term-level ledger. Per the "
                   "pre-stated rule the study becomes 'n papers, of which k', "
                   f"and k={k} is the headline -- not reconstruction accuracy")
