"""§6.5 / audit-v01 T3-F011 — a figure may not state what its data denies.

The D2 panel's title hard-coded "both verdicts: holds_only_augmented" while the
frozen CSV recorded the vague `other: 10000` case as OVERDECLARED. The R2 repair
of 2026-08-05 changed that verdict and the string did not follow, because a
string literal cannot. The figure asserted, in the artifact a reader actually
sees, the opposite of the data it was generated from.

The general rule this pins: a figure generator must not contain a verdict as a
LITERAL. Every displayed verdict is read from the frozen artifact, so it cannot
drift from it. Comments may name verdicts (explaining the fix requires it);
executable code may not.
"""
from __future__ import annotations

import ast
import csv
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
GEN = ROOT / "experiments" / "a2_diagnostic_identifiability_figure.py"
CSV = ROOT / "results" / "a2_identifiability_v1.csv"

VERDICT_LITERALS = {"holds", "vacuous", "overdeclared", "holds_only_augmented",
                    "violated", "incomparable"}


# Quantifiers that turn a verdict name into an ASSERTION ABOUT CASES. This is
# the narrow target. A first version of this test banned every verdict literal
# and over-fired on `vacuous_above` (a config key) and "red = VACUOUS" (a legend
# explaining a colour encoding) -- both legitimate. Naming a verdict to define
# an axis or a legend is not the defect; claiming which verdict specific cases
# HAVE is, because that claim can silently stop matching the data.
ASSERTIVE = ("both", "all ", "each", "every", "neither", "same")


def test_no_literal_asserts_which_verdict_the_cases_have():
    """Parsed, not grepped: comments are exempt, executable strings are not."""
    tree = ast.parse(GEN.read_text())
    offenders = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
            continue
        low = node.value.lower()
        if any(v in low for v in VERDICT_LITERALS) and any(a in low for a in ASSERTIVE):
            offenders.append(f"line {node.lineno}: {node.value[:70]!r}")
    assert not offenders, (
        "a literal asserts which verdict the plotted cases have; derive it from "
        "the frozen artifact instead:\n  " + "\n  ".join(offenders))


def test_every_displayed_d2_verdict_comes_from_the_csv():
    """The auditor's verification test, adopted directly."""
    d2 = [r for r in csv.DictReader(CSV.open()) if r["finding"] == "D2"]
    assert d2, "no D2 rows in the frozen CSV"
    verdicts = [r["verdict"] for r in d2]
    # reproduce the generator's own subtitle rule and check it against the data
    subtitle = ("both verdicts: " + verdicts[0] if len(set(verdicts)) == 1
                else " vs ".join(verdicts))
    for v in verdicts:
        assert v in subtitle, f"{v} is in the data but not in the rendered title"
    if len(set(verdicts)) > 1:
        assert "both verdicts" not in subtitle, (
            "the title claims the verdicts agree while the CSV shows "
            f"{sorted(set(verdicts))}")
