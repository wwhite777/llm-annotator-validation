"""Reliability statistics use raw codes; prevalence uses adjudicated ones.

Routine audit 2026-08-27, F2 and F3. Both findings are the same mistake in two
places: a number computed one way and reported beside numbers computed another,
where the mixture always flattered us.

F2. `positive_jaccard` was computed AFTER the §5.2 adjudication was applied to
both coders, then printed next to a raw kappa as inter-rater reliability. The
adjudication removed a paper both coders had called positive, so the published
0.8333 was 5/6 where the coders' own agreement was 6/7 = 0.8571. A correction
neither coder made is not evidence about how well the two coders agreed.

F3. Specificity was reported as 1.0 over seven "true negatives". Three of the
eight presented negatives are agreed positives in our own reference-set run;
only the one with an easy explanation had been removed. The figure survives at
1.0, but over five papers, not seven.
"""
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
POSITIVE = "TERM_LEVEL"


def q(fn: str, key: str) -> str:
    for r in csv.DictReader((RESULTS / fn).open()):
        if r["quantity"] == key:
            return r["value"]
    raise KeyError(f"{key} not in {fn}")


def _vectors() -> list[dict]:
    return [r for r in csv.DictReader((RESULTS / "v18_coder_vectors.csv").open())
            if "UNVERIFIED" not in (r["coderA"], r["coderB"])]


# --- F2 ---------------------------------------------------------------------

def test_positive_class_agreement_is_computed_on_raw_codes():
    v = _vectors()
    a = {r["openalex_id"] for r in v if r["coderA"] == POSITIVE}
    b = {r["openalex_id"] for r in v if r["coderB"] == POSITIVE}
    expected = round(len(a & b) / len(a | b), 4)
    assert float(q("v18_derived_stats.csv", "positive_jaccard")) == expected
    assert float(q("v18_main_study.csv", "positive_jaccard")) == expected


def test_the_adjudicated_figure_is_kept_but_named_differently():
    """It is still useful for prevalence. It may not wear the other name."""
    adj = float(q("v18_derived_stats.csv", "positive_jaccard_post_adjudication"))
    raw = float(q("v18_derived_stats.csv", "positive_jaccard"))
    assert adj != raw, "the two figures collapsed; one of them is mislabelled"
    assert adj < raw, "the adjudicated figure was the lower one when this was found"


def test_reliability_and_prevalence_do_not_share_a_denominator():
    """kappa and agreement are raw, so the positive-class figure beside them
    must be too; k is adjudicated, so its companions must be."""
    raw_pos_a = int(q("v18_derived_stats.csv", "positives_A_raw"))
    adj_pos_a = int(q("v18_derived_stats.csv", "positives_A"))
    assert raw_pos_a >= adj_pos_a
    v = _vectors()
    assert raw_pos_a == sum(1 for r in v if r["coderA"] == POSITIVE)


# --- F3 ---------------------------------------------------------------------

def _agreed(row: dict, value: str) -> bool:
    return row["A"] == value and row["B"] == value


def test_no_agreed_positive_sits_in_the_specificity_denominator():
    ref = list(csv.DictReader((RESULTS / "evidence_v18_reference_set.csv").open()))
    rows = list(csv.DictReader((RESULTS / "specificity_v23_rows.csv").open()))
    ref_pos = {r["paper"] for r in ref if _agreed(r, POSITIVE)}
    counted = {r["paper"] for r in rows if r["state"] == "UNCONTRADICTED_NEGATIVE"}
    assert not (counted & ref_pos), (
        "papers our own reference set calls agreed positives are being counted "
        f"as verified negatives: {sorted(counted & ref_pos)}")


def test_the_denominator_shrank_and_says_so():
    n = int(q("specificity_v23.csv", "uncontradicted_negatives"))
    old = int(q("specificity_v23.csv", "superseded_true_negatives_claim"))
    contradicted = int(q("specificity_v23.csv", "contradicted_across_runs"))
    assert n < old, "the corrected denominator is not smaller than the claim it replaces"
    assert n + contradicted == int(q("specificity_v23.csv", "negatives_presented"))


def test_cross_run_false_negatives_are_reported_not_buried():
    """Two papers the coders called negative are positives in the reference
    run. That bears on the accuracy claim in §8 and must stay visible."""
    assert int(q("specificity_v23.csv",
                 "false_negatives_against_reference_labels")) >= 2


def test_the_manuscript_no_longer_reads_the_superseded_specificity():
    src = (ROOT / "experiments" / "build_manuscript_v7.py").read_text()
    assert "f016_specificity.csv" not in src, \
        "the manuscript still reads the specificity computed over a denominator " \
        "containing agreed positives"
