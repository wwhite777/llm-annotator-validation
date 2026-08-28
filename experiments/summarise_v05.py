"""Derive every v05 figure quoted in prose from the frozen artifacts.

The numbers gate caught the Wilson bound and the two coincidental subset sums
quoted in claims_v01.md while existing only in a terminal. They are derived here
so they trace -- a figure that lives in a terminal has no provenance, and this
paper is about exactly that.
"""
from __future__ import annotations
import csv, itertools, math, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auditguard.stamp import stamp  # noqa: E402
OUT = ROOT / "results"

codes = list(csv.DictReader((OUT / "screen_v05_codes.csv").open()))
c = Counter(r["code"] for r in codes)
n = c["TERM_LEVEL"] + c["TOTAL_ONLY"] + c["AMBIGUOUS"]
k = c["TERM_LEVEL"]
z = 1.96
p = k / n
d = 1 + z * z / n
c1 = (p + z * z / (2 * n)) / d
h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d

# the coincidence that fired v05 §5, recomputed from the reported values
vals = {"200MB": 200.0, "500MB": 500.0, "268.44MB": 268.44,
        "67.22MB": 67.22, "485.12MB": 485.12, "122.48MB": 122.48}
coincidences = []
for T, tv in vals.items():
    for r_ in (2, 3):
        for combo in itertools.combinations(
                [(a, b) for a, b in vals.items() if a != T and b < tv], r_):
            s = sum(v for _, v in combo)
            if abs(s - tv) / tv <= 0.05:
                coincidences.append((" + ".join(a for a, _ in combo),
                                     round(s, 2), T, round(100 * abs(s - tv) / tv, 1)))

rows = [("n_usable", n), ("k_term_level", k),
        ("k_over_n_pct", round(100 * p, 1)),
        ("wilson95_low_pct", round(100 * max(0.0, c1 - h), 1)),
        ("wilson95_high_pct", round(100 * min(1.0, c1 + h), 1)),
        ("n_total_only", c["TOTAL_ONLY"]), ("n_ambiguous", c["AMBIGUOUS"]),
        ("n_no_resource_claim", c["NO_RESOURCE_CLAIM"]),
        ("n_coincidental_subset_sums", len(coincidences))]
for i, (expr, s, T, off) in enumerate(coincidences):
    rows += [(f"coincidence{i}_sum", s), (f"coincidence{i}_pct_off", off)]

p_ = OUT / "v05_summary.csv"
with p_.open("w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["quantity", "value"]); w.writerows(rows)
stamp(p_, config={"derived_from": "screen_v05_codes.csv", "tolerance": 0.05},
      seed=None, generator=Path(__file__).name)
for a, b in rows:
    print(f"  {a:<32} {b}")
