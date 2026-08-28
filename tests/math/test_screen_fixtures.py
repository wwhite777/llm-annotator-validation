"""Known-positive and known-negative schemas for the reconstructibility screen.

audit-v01 T3-F004 withdrew the k=1/n=4 headline because the screen matched
SUBSTRINGS OF KEY NAMES and failed in both directions. These fixtures are the
validation that did not exist when that claim was made: every case states the
classification it must receive, so a screen can no longer be believed on the
strength of having produced a number.

Written BEFORE the replacement screen, so it cannot be tuned to them.
"""
from __future__ import annotations

import json
import pytest

from auditguard.reconstruct import Candidate, Reconstructibility, screen

# --- known positives: a per-term ledger really is present -------------------
POSITIVE = {
    "list-of-objects": {"terms": [{"name": "activations", "value": 56.0},
                                  {"name": "gradients", "value": 151.5},
                                  {"name": "optimizer", "value": 303.0}]},
    "flat-per-term-keys": {"Mact_kb": 56.02, "Mgrad_kb": 151.52,
                           "Mopt_kb": 303.04, "Mcore_kb": 510.58},
    "per-layer-breakdown": {"layers": [{"id": 0, "bytes": 1024},
                                       {"id": 1, "bytes": 2048}]},
}

# --- known negatives: no per-term RESOURCE ledger exists --------------------
NEGATIVE = {
    "totals-only":        {"peak_memory_kb": 507.0, "total_params": 913040},
    "accuracy-metrics":   {"activation_accuracy": 0.91, "gradient_norm": 1.4},
    "training-curve":     {"epoch": [1, 2, 3], "loss": [0.9, 0.5, 0.3]},
    "empty":              {},
}


def _write(tmp_path, name, doc):
    p = tmp_path / f"{name}.json"
    p.write_text(json.dumps(doc))
    return Candidate(name, "memory", "table", p, None)


@pytest.mark.parametrize("name", sorted(POSITIVE))
def test_known_positive_is_term_level(tmp_path, name):
    """A real per-term ledger must be recognised whatever schema it uses."""
    r = screen(_write(tmp_path, name, POSITIVE[name]))
    assert r.outcome is Reconstructibility.TERM_LEVEL, (
        f"{name}: a genuine per-term ledger was classified {r.outcome.value} "
        "-- false negative, the T3-F004 defect")


@pytest.mark.parametrize("name", sorted(NEGATIVE))
def test_known_negative_is_not_term_level(tmp_path, name):
    """Nothing without a per-term RESOURCE breakdown may be term_level.

    'accuracy-metrics' is the exact false positive that invalidated k=1/n=4:
    activation_accuracy and gradient_norm are not memory quantities, and no
    amount of name-matching makes them one.
    """
    r = screen(_write(tmp_path, name, NEGATIVE[name]))
    assert r.outcome is not Reconstructibility.TERM_LEVEL, (
        f"{name}: classified term_level -- false positive, the T3-F004 defect")
