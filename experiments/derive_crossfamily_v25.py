"""Cross-family agreement: what a second model family made of the same papers.

Instrument #9 is the two-session coder this project fell back on when every
automated instrument failed, and the one it trusted most. Its reliability
evidence was kappa = 0.865 between two sessions of ONE model.

A third rater from a different family, given the byte-identical rule from the
frozen protocol and the same text files the original sessions read, agrees with
those sessions at roughly kappa = 0.4. The same-family coefficient was
therefore substantially a measurement of model identity rather than of how
determinate the task is.

This does NOT establish that either family is correct. Nothing here adjudicates
the papers; that needs a human read, which this project does not have. What it
establishes is that the reliability evidence certifying the measurement did not
survive contact with a rater that could not share the coders' priors -- and
that is a claim about our evidence, not about the literature.

Out: results/crossfamily_v25.csv
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auditguard.stamp import stamp  # noqa: E402

OUT = ROOT / "results"
P = "TERM_LEVEL"
NO_CLAIM = "NO_RESOURCE_CLAIM"
VALID = {P, "TOTAL_ONLY", "AMBIGUOUS", NO_CLAIM}


def kappa(a: list[str], b: list[str]) -> tuple[float, float]:
    n = len(a)
    cats = sorted(set(a) | set(b))
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in cats)
    return (po - pe) / (1 - pe), po


def symbolic(components: str) -> bool:
    """A component quantity given algebraically or per-parameter rather than
    as a digit next to a unit -- the shape §4.2 says instruments 1-6 could not
    match."""
    s = components.lower()
    return (bool(re.search(r"[ψ𝑏𝑠ℎ]|o\(", s))
            or "per parameter" in s or "/parameter" in s
            or bool(re.search(r"=\s*[a-z][a-z\s+*()]*(\||$)", s)))


def main() -> int:
    V = {r["openalex_id"]: r
         for r in csv.DictReader((OUT / "v18_coder_vectors.csv").open())}
    X = {r["openalex_id"]: r
         for r in csv.DictReader((OUT / "crossfamily_v25_codes.csv").open())}
    adj = {r["openalex_id"]: r["adjudicated"]
           for r in csv.DictReader((OUT / "v18_adjudications.csv").open())}

    ids = [i for i in V if i in X and X[i]["code"] in VALID]
    A = [V[i]["coderA"] for i in ids]
    B = [V[i]["coderB"] for i in ids]
    C = [X[i]["code"] for i in ids]

    k_ab, po_ab = kappa(A, B)
    k_ac, po_ac = kappa(A, C)
    k_bc, po_bc = kappa(B, C)

    pa = {i for i in ids if V[i]["coderA"] == P}
    pb = {i for i in ids if V[i]["coderB"] == P}
    pc = {i for i in ids if X[i]["code"] == P}
    agreed = pa & pb
    head = {i for i in agreed if adj.get(i, P) == P}      # post-adjudication
    only = pc - agreed

    # usable denominators, each family's own
    us_cl = [i for i in ids if V[i]["coderA"] != NO_CLAIM and V[i]["coderB"] != NO_CLAIM]
    us_xf = [i for i in ids if X[i]["code"] != NO_CLAIM]

    n_sym_only = sum(symbolic(X[i]["components"]) for i in only)
    n_sym_agr = sum(symbolic(X[i]["components"]) for i in agreed)

    stats = [
        ("papers_compared", len(ids)),
        ("kappa_same_family_A_vs_B", round(k_ab, 3)),
        ("kappa_cross_family_A_vs_third", round(k_ac, 3)),
        ("kappa_cross_family_B_vs_third", round(k_bc, 3)),
        ("agreement_same_family", round(po_ab, 3)),
        ("agreement_cross_family_A", round(po_ac, 3)),
        ("agreement_cross_family_B", round(po_bc, 3)),
        ("positives_claude_agreed", len(agreed)),
        ("positives_third_family", len(pc)),
        ("third_family_confirms_of_agreed", len(agreed & pc)),
        ("headline_positives", len(head)),
        ("third_family_confirms_of_headline", len(head & pc)),
        ("third_family_only_positives", len(only)),
        ("positive_jaccard_same_family", round(len(agreed) / len(pa | pb), 4)),
        ("positive_jaccard_cross_family",
         round(len(agreed & pc) / len(agreed | pc), 4)),
        ("k_over_n_claude", len(head)),
        ("n_usable_claude", len(us_cl)),
        ("k_over_n_third_family", len(pc)),
        ("n_usable_third_family", len(us_xf)),
        ("pct_third_family", round(100 * len(pc) / len(us_xf), 1)),
        ("pct_claude", round(100 * len(head) / len(us_cl), 1)),
        ("symbolic_among_third_family_only", n_sym_only),
        ("symbolic_among_jointly_agreed", n_sym_agr),
        ("truncated_inputs", sum(int(X[i]["truncated"]) for i in ids)),
        ("truncated_among_third_family_only",
         sum(int(X[i]["truncated"]) for i in only)),
    ]

    p = OUT / "crossfamily_v25.csv"
    with p.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["quantity", "value"]); w.writerows(stats)
    stamp(p, config={"inputs": ["v18_coder_vectors.csv",
                                "crossfamily_v25_codes.csv",
                                "v18_adjudications.csv"],
                     "note": "no adjudication of which family is correct is "
                             "attempted or implied"},
          seed=None, generator=Path(__file__).name)
    for q, v in stats:
        print(f"  {q:38s} {v}")
    print(f"\n  wrote {p.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
