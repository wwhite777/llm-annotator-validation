"""Derive every v04 figure quoted in prose from the frozen artifacts.

The numbers gate caught 33.6 (the NO_RESOURCE_CLAIM rate) quoted in
math/claims_v01.md while existing only in a terminal. It is derived here from
screen_v04_codes.csv and validate_v04_handcodes.csv so it traces, rather than
the sentence being deleted to make the gate pass.
"""
from __future__ import annotations
import csv, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auditguard.stamp import stamp  # noqa: E402
OUT = ROOT / "results"

codes = list(csv.DictReader((OUT / "screen_v04_codes.csv").open()))
hand = list(csv.DictReader((OUT / "validate_v04_handcodes.csv").open()))
conf = list(csv.DictReader((OUT / "validate_v04_confusion.csv").open()))

c = Counter(r["code"] for r in codes)
fetched = [r for r in codes if r["code"] != "EXCLUDED"]
hc = Counter(r["hand_code"] for r in hand)
dis = sum(1 for r in conf if r.get("verdict") == "DISAGREE")
agr = sum(1 for r in conf if r.get("verdict") == "agree")

rows = [
    ("n_drawn", len(codes)),
    ("n_fetch_blocked", c["EXCLUDED"]),
    ("n_fetched", len(fetched)),
    ("n_no_resource_claim", c["NO_RESOURCE_CLAIM"]),
    ("no_resource_claim_pct_of_fetched",
     round(100 * c["NO_RESOURCE_CLAIM"] / len(fetched), 1)),
    ("automated_n_usable", c["TERM_LEVEL"] + c["TOTAL_ONLY"] + c["AMBIGUOUS"]),
    ("automated_k", c["TERM_LEVEL"]),
    ("validation_agree", agr),
    ("validation_disagree", dis),
    ("validation_threshold", 3),
    ("automated_k_withheld", int(dis >= 3)),
    ("hand_n_usable", sum(v for k, v in hc.items() if k != "NO_RESOURCE_CLAIM")),
    ("hand_k", hc["TERM_LEVEL"]),
]
p = OUT / "v04_summary.csv"
with p.open("w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["quantity", "value"]); w.writerows(rows)
stamp(p, config={"derived_from": ["screen_v04_codes.csv",
                                  "validate_v04_handcodes.csv",
                                  "validate_v04_confusion.csv"]},
      seed=None, generator=Path(__file__).name)
for k, v in rows:
    print(f"  {k:<36} {v}")
print(f"\n  wrote {p.relative_to(ROOT)}")
