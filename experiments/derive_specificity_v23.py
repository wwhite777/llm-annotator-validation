"""Specificity over papers whose label is not self-contradictory.

Routine audit 2026-08-27, F3. The published figure was specificity = 1.0 over
seven "true negatives", reached by presenting eight papers and removing one
(TinyTL) after discovering it was really a positive.

Two more of the eight are in the same position and were not removed. The v18
reference-set run, coding from full text, returned AGREED POSITIVE for
MicroNets and for Sublinear. The negative-control rerun, coding the same two
papers from full text under the same rule, returned AGREED NEGATIVE. Both
cannot be true. Until one of them is adjudicated at source, neither paper is a
verified negative, and a specificity computed over them is a measurement of a
label we do not have.

So the denominator here is the presented set MINUS every paper that any frozen
run calls an agreed positive. That is a smaller and weaker claim than the one
it replaces, and it is the one the evidence supports.

The contradictions are also reported as what they are. Against the reference
set's labels, the rerun produced false NEGATIVES on MicroNets and Sublinear --
which bears directly on the manuscript's statement that the coders were
accurate, and is why that statement is now qualified.

Out: results/specificity_v23.csv
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auditguard.stamp import stamp  # noqa: E402

OUT = ROOT / "results"
POSITIVE = "TERM_LEVEL"


def agreed(row: dict, value: str) -> bool:
    return row["A"] == value and row["B"] == value


def main() -> int:
    ref = list(csv.DictReader((OUT / "evidence_v18_reference_set.csv").open()))
    neg = list(csv.DictReader((OUT / "evidence_f016_negatives.csv").open()))

    ref_positives = {r["paper"] for r in ref if agreed(r, POSITIVE)}

    rows, contradicted, clean = [], [], []
    for r in neg:
        paper = r["paper"]
        rerun_pos = agreed(r, POSITIVE)
        in_ref_pos = paper in ref_positives
        if in_ref_pos:
            state = "CONTRADICTED"
            # which direction the contradiction runs matters for the manuscript
            kind = ("rerun agrees it is positive; it was never a negative"
                    if rerun_pos else
                    "rerun calls it negative, the reference set calls it "
                    "positive -- a false negative against our own labels")
            contradicted.append((paper, kind))
        else:
            state = "UNCONTRADICTED_NEGATIVE"
            clean.append(paper)
            kind = ""
        rows.append({"paper": paper, "coderA": r["A"], "coderB": r["B"],
                     "agreed_positive_in_reference_set": int(in_ref_pos),
                     "agreed_positive_in_rerun": int(rerun_pos),
                     "state": state, "note": kind})

    false_pos = sum(1 for p in clean
                    for r in neg if r["paper"] == p and agreed(r, POSITIVE))
    n_clean = len(clean)
    spec = (n_clean - false_pos) / n_clean if n_clean else 0.0
    false_neg = sum(1 for _, k in contradicted if "false negative" in k)

    p = OUT / "specificity_v23_rows.csv"
    with p.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    stamp(p, config={"inputs": ["evidence_f016_negatives.csv",
                                "evidence_v18_reference_set.csv"]},
          seed=None, generator=Path(__file__).name)

    stats = [
        ("negatives_presented", len(neg)),
        ("contradicted_across_runs", len(contradicted)),
        ("uncontradicted_negatives", n_clean),
        ("false_positives_on_uncontradicted", false_pos),
        ("specificity", round(spec, 4)),
        ("false_negatives_against_reference_labels", false_neg),
        ("superseded_true_negatives_claim", 7),
        ("superseded_specificity_claim", 1.0),
    ]
    q = OUT / "specificity_v23.csv"
    with q.open("w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["quantity", "value"]); w.writerows(stats)
    stamp(q, config={"rule": "denominator excludes every paper any frozen run "
                             "calls an agreed positive"},
          seed=None, generator=Path(__file__).name)

    for k, v in stats:
        print(f"  {k:44s} {v}")
    print("\n  contradicted, and therefore excluded:")
    for paper, kind in contradicted:
        print(f"    {paper:12s} {kind}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
