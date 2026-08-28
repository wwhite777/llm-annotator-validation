"""The headline must be recomputable from its own evidence (routine F-06).

`v18_main_study.csv` is what the manuscript reads. It was hand-authored while
the manifest called it deterministic, so the paper's central claim -- k of n
papers, its proportion and interval, and the coefficient certifying the two
coders agreed -- was a typed number that nothing could contradict.

audit-v02 F013 is the proof that this matters. The typed k was 6; the coders'
codes, adjudicated by the stated rules, give 5. The typed agreement was 0.932;
that counts the three coder pairs which were never in our possession as three
agreements, and excluding them gives 0.929. Neither error was visible while the
file was the only witness to itself.

These tests fail if the two ever disagree again.
"""
from __future__ import annotations

import csv
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
DERIVE = ROOT / "experiments" / "derive_v18_main_study.py"


def _read(name: str) -> dict[str, str]:
    return {r["quantity"]: r["value"]
            for r in csv.DictReader((RESULTS / name).open())}


@pytest.fixture(scope="module")
def derived() -> dict[str, str]:
    """Regenerate from the immutable inputs, in a temp copy of results/."""
    r = subprocess.run([sys.executable, str(DERIVE)], cwd=ROOT,
                       capture_output=True, text=True,
                       env={"PYTHONPATH": "src", "PATH": "/usr/bin:/bin"})
    assert r.returncode == 0, f"the deriver does not run:\n{r.stderr[-800:]}"
    return _read("v18_derived_stats.csv")


def test_every_derived_quantity_matches_the_manuscript_source(derived):
    main = _read("v18_main_study.csv")
    mismatched = {q: (main[q], v) for q, v in derived.items()
                  if q in main and main[q] != v}
    assert not mismatched, (
        "v18_main_study.csv disagrees with what its own evidence computes: "
        + "; ".join(f"{q}: file={a} derived={b}" for q, (a, b) in mismatched.items()))


def test_the_headline_quantities_are_actually_present(derived):
    """A vacuous pass is the failure mode this whole project is about: if the
    key names drifted, the test above would compare an empty intersection and
    report success."""
    for q in ("k_recomputed", "n_usable_recomputed", "pct_recomputed",
              "wilson_lo_recomputed", "wilson_hi_recomputed",
              "kappa_recomputed_from_vectors", "positive_jaccard"):
        assert q in derived, f"{q} is no longer derived"
        assert q in _read("v18_main_study.csv"), f"{q} left the manuscript source"


def test_unverified_pairs_are_excluded_not_counted_as_agreement(derived):
    """An UNVERIFIED row must never reach a statistic.

    This test used to end with `verified < len(vectors)`, which asserted that
    holes EXIST -- true when written, because three pairs were then believed
    unrecoverable. They were not: the run record held them the whole time. A
    test that pins a fact about today's data as though it were an invariant
    fails the moment the data is corrected, and the tempting repair is to
    weaken it until it passes. The invariant is conditional: holes, if any, are
    excluded and counted in the open.
    """
    vectors = list(csv.DictReader((RESULTS / "v18_coder_vectors.csv").open()))
    n_unver = sum(1 for r in vectors
                  if "UNVERIFIED" in (r["coderA"], r["coderB"]))
    assert int(derived["unverified_coder_pairs"]) == n_unver
    assert int(derived["verified_coder_pairs"]) == len(vectors) - n_unver
    if n_unver:
        assert int(derived["verified_coder_pairs"]) < len(vectors)


def test_the_vectors_match_the_frozen_run_record():
    """The vectors are an extraction, so they must equal what they extract from.

    Previously they were hand-copied off a truncated screen of workflow output,
    which is how three pairs came to be invented and a fourth 56 came to be
    trusted without ever being compared to the source.
    """
    import json
    run = json.loads((ROOT / "evidence" / "workflow_runs"
                      / "v18_main_study_20260813.json").read_text())
    record = {r["id"]: (r["A"], r["B"]) for r in run["result"]["all_codes"]}
    vectors = {r["openalex_id"]: (r["coderA"], r["coderB"])
               for r in csv.DictReader((RESULTS / "v18_coder_vectors.csv").open())}
    assert vectors == record, "the coder vectors no longer match the run record"


def test_every_coded_paper_has_its_evidence_row():
    ev = {r["openalex_id"] for r in
          csv.DictReader((RESULTS / "evidence_v18_main_study.csv").open())}
    vec = {r["openalex_id"] for r in
           csv.DictReader((RESULTS / "v18_coder_vectors.csv").open())}
    assert vec == ev


def test_adjudication_lowers_the_count_and_is_documented(derived):
    """k must be the post-adjudication figure, and every adjudication must
    name the rule it applies -- otherwise 'adjudication' is just a lower
    number with no argument attached."""
    assert int(derived["k_recomputed"]) < int(derived["k_before_f013"])
    adj = list(csv.DictReader((RESULTS / "v18_adjudications.csv").open()))
    assert len(adj) == int(derived["adjudications_applied"])
    for row in adj:
        assert row["rule_failed"].strip(), f"{row['openalex_id']} names no rule"
        assert len(row["reason"]) > 80, f"{row['openalex_id']} has no argument"


def test_reliability_is_computed_on_raw_codes_not_adjudicated_ones(derived):
    """Folding adjudications into kappa would let us raise our own reliability
    by overruling the disagreements. The coefficient describes the coders."""
    vectors = [r for r in csv.DictReader((RESULTS / "v18_coder_vectors.csv").open())
               if "UNVERIFIED" not in (r["coderA"], r["coderB"])]
    raw_disagreements = sum(1 for r in vectors if r["coderA"] != r["coderB"])
    assert int(derived["disagreements"]) == raw_disagreements
