"""Derive the v18 headline statistics from the frozen coder vectors.

Routine audit F-06. `results/v18_main_study.csv` was hand-authored while its
manifest entry claimed it was deterministic, so the paper's headline -- k of n,
the proportion, its interval, and the inter-rater coefficient -- was typed. That
is the defect this manuscript is about, sitting in the manuscript's own evidence
file: a number you can only read cannot disagree with you.

Two inputs, both immutable:

  results/v18_coder_vectors.csv   what the two blind coders returned. Human
                                  judgement; re-running coders would produce NEW
                                  data, not recover this data, so these rows are
                                  an INPUT and never regenerated.
  results/v18_adjudications.csv   decisions taken ON those codes after the fact,
                                  each naming the rule it applies. Previously
                                  these existed only as the difference between a
                                  typed 5 and a recomputable 6.

Everything else is computed here.

A note on which statistics the adjudication touches. Inter-rater agreement and
kappa are properties OF THE CODERS and are computed on the raw vectors: an
adjudication made after the fact cannot improve how well two people agreed, and
folding it in would let us raise our own reliability figure by overruling the
disagreements. The prevalence figures (k, the proportion, its interval) ARE
computed post-adjudication, because they are claims about the papers.

Out: results/v18_derived_stats.csv
"""
from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auditguard.stamp import stamp  # noqa: E402

OUT = ROOT / "results"
POSITIVE = "TERM_LEVEL"
NO_CLAIM = "NO_RESOURCE_CLAIM"
UNVERIFIED = "UNVERIFIED"
Z = 1.959963985  # two-sided 95%


def wilson(k: int, n: int) -> tuple[float, float]:
    """Wilson score interval, in per cent.

    Not the normal approximation: at k=5, n=46 the Wald interval reaches below
    zero, and the whole point of quoting an interval on a small sample is that
    it stays inside the parameter space.
    """
    p = k / n
    d = 1 + Z * Z / n
    centre = (p + Z * Z / (2 * n)) / d
    half = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return round(100 * (centre - half), 1), round(100 * (centre + half), 1)


def cohen_kappa(a: list[str], b: list[str]) -> float:
    n = len(a)
    cats = sorted(set(a) | set(b))
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in cats)
    return (po - pe) / (1 - pe)


def main() -> int:
    vectors = list(csv.DictReader((OUT / "v18_coder_vectors.csv").open()))
    adj = {r["openalex_id"]: r
           for r in csv.DictReader((OUT / "v18_adjudications.csv").open())}

    # 1. UNVERIFIED rows are a HOLE, not a datum. Three coder pairs were never
    #    in our possession; they are excluded from every statistic and counted
    #    in the open, because deleting them would hide the gap and re-running
    #    the coders would fill it with new data pretending to be old data.
    verified = [r for r in vectors
                if UNVERIFIED not in (r["coderA"], r["coderB"])]
    n_unverified = len(vectors) - len(verified)

    A = [r["coderA"] for r in verified]
    B = [r["coderB"] for r in verified]

    # 2. Reliability: raw codes only (see the module docstring).
    agree = sum(x == y for x, y in zip(A, B))
    kappa = cohen_kappa(A, B)

    # 3. Prevalence: post-adjudication.
    def label(row: str, coder: str) -> str:
        a = adj.get(row)
        return a["adjudicated"] if a else None

    posA = {r["openalex_id"] for r in verified
            if (label(r["openalex_id"], "A") or r["coderA"]) == POSITIVE}
    posB = {r["openalex_id"] for r in verified
            if (label(r["openalex_id"], "B") or r["coderB"]) == POSITIVE}
    both = posA & posB

    def eff(r: dict, col: str) -> str:
        return adj[r["openalex_id"]]["adjudicated"] if r["openalex_id"] in adj \
            else r[col]

    usable = [r for r in verified
              if not (eff(r, "coderA") == NO_CLAIM or eff(r, "coderB") == NO_CLAIM)]

    k, n = len(both), len(usable)
    lo, hi = wilson(k, n)

    # RAW positive sets. The module docstring says reliability is computed on
    # raw codes and prevalence post-adjudication; kappa and agreement obeyed
    # that and the positive-class figure did not. It was computed from the
    # ADJUDICATED sets and then printed beside raw kappa as inter-rater
    # reliability, which is a claim about how well two coders agreed decorated
    # with a correction neither of them made. Raw 6/7 = 0.8571 was reported as
    # 5/6 = 0.8333. Found by the 2026-08-27 routine audit, F2.
    rawA = {r["openalex_id"] for r in verified if r["coderA"] == POSITIVE}
    rawB = {r["openalex_id"] for r in verified if r["coderB"] == POSITIVE}
    k_raw = len(rawA & rawB)
    jac_raw = len(rawA & rawB) / len(rawA | rawB) if (rawA | rawB) else 0.0
    # kept, but named for what it is and used only where prevalence is at issue
    jac_adj = len(both) / len(posA | posB) if (posA | posB) else 0.0

    stats = [
        ("verified_coder_pairs", len(verified)),
        ("unverified_coder_pairs", n_unverified),
        ("kappa_recomputed_from_vectors", round(kappa, 3)),
        ("agreement", round(agree / len(verified), 3)),
        ("disagreements", len(verified) - agree),
        ("k_recomputed", k),
        ("n_usable_recomputed", n),
        ("pct_recomputed", round(100 * k / n, 1)),
        ("wilson_lo_recomputed", lo),
        ("wilson_hi_recomputed", hi),
        # RELIABILITY (raw codes only) -- comparable with kappa above
        ("positive_jaccard", round(jac_raw, 4)),
        ("positives_A_raw", len(rawA)),
        ("positives_B_raw", len(rawB)),
        # PREVALENCE (post-adjudication) -- comparable with k below
        ("positive_jaccard_post_adjudication", round(jac_adj, 4)),
        ("positives_A", len(posA)),
        ("positives_B", len(posB)),
        ("k_before_f013", k_raw),
        ("adjudications_applied", len(adj)),
    ]

    p = OUT / "v18_derived_stats.csv"
    with p.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["quantity", "value"])
        w.writerows(stats)
    stamp(p, config={"inputs": ["v18_coder_vectors.csv", "v18_adjudications.csv"],
                     "z": Z,
                     "rule": "reliability on raw codes; prevalence post-adjudication"},
          seed=None, generator=Path(__file__).name)

    for q, v in stats:
        print(f"  {q:34s} {v}")
    print(f"\n  wrote {p.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
