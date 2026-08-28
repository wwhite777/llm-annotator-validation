"""preregistration_v13.md — inter-rater reliability between two coders.

Coder 1 is the study author. Coder 2 is a separate agent session that received
only the coding rule and the extracted evidence: no prior codes, no knowledge of
the hypothesis, no sight of the automated output.

Both κ and percentage agreement are reported for every comparison, per v13 §3.
With one positive in 59 items the marginals are extremely skewed, and κ is
correspondingly hostage to a single disagreement on that one item — a fact fixed
in the preregistration before any agreement was observed, precisely so that a
low κ could not later be explained away as a marginals artefact.

Usage: irr_v13.py <coder2_codes_file>
Out:   results/irr_v13.csv
"""
from __future__ import annotations

import csv
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auditguard.stamp import stamp  # noqa: E402

OUT = ROOT / "results"
CODES = ("TERM_LEVEL", "TOTAL_ONLY", "AMBIGUOUS", "NO_RESOURCE_CLAIM")
KAPPA_FLOOR = 0.60          # v13 §3, fixed before any agreement was observed


def kappa(a: list[str], b: list[str]) -> tuple[float, float]:
    """Cohen's κ and raw agreement."""
    n = len(a)
    if not n:
        return float("nan"), float("nan")
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum((ca[c] / n) * (cb[c] / n) for c in set(a) | set(b))
    k = (po - pe) / (1 - pe) if pe < 1 else float("nan")
    return k, po


def main() -> None:
    raw = Path(sys.argv[1]).read_text()
    c2 = {}
    for line in raw.splitlines():
        m = re.match(r"\s*(\d+)\s+(W\d+)\s+([A-Z_]+)\s*$", line)
        if m and m.group(3) in CODES:
            c2[m.group(2)] = m.group(3)

    auto = {r["openalex_id"]: r["code"] for r in
            csv.DictReader((OUT / "screen_v11_codes.csv").open())}
    usable = {w for w, c in auto.items()
              if c in ("TERM_LEVEL", "TOTAL_ONLY", "AMBIGUOUS")}
    hand = {}
    hp = OUT / "handcode_v06_subsample.csv"
    if hp.exists():
        hand = {r["openalex_id"]: r["hand_code"]
                for r in csv.DictReader(hp.open())}

    shared = [w for w in c2 if w in auto]
    print("=" * 78)
    print(f"INTER-RATER RELIABILITY — coder 2 returned {len(c2)} codes, "
          f"{len(shared)} match study items")
    print("=" * 78)

    rows, results = [], []
    for label, ids in (("all fetched", shared),
                       ("usable subset", [w for w in shared if w in usable])):
        a = [auto[w] for w in ids]
        b = [c2[w] for w in ids]
        k, po = kappa(a, b)
        results.append((label, len(ids), k, po))
        print(f"\n  {label:16s} n={len(ids):3d}   "
              f"kappa={k:.3f}   agreement={po:.1%}")
        dis = [(w, auto[w], c2[w]) for w in ids if auto[w] != c2[w]]
        for w, x, y in dis[:8]:
            print(f"      {w:13s} coder1/auto={x:<18s} coder2={y}")
        if len(dis) > 8:
            print(f"      ... and {len(dis)-8} more")
        rows += [{"comparison": label, "n": len(ids), "kappa": round(k, 4),
                  "agreement": round(po, 4), "n_disagreements": len(dis)}]

    # coder 2 vs coder 1's own hand codes, where those exist
    hs = [w for w in c2 if w in hand]
    if hs:
        a = [hand[w] for w in hs]; b = [c2[w] for w in hs]
        k, po = kappa(a, b)
        print(f"\n  vs coder-1 hand  n={len(hs):3d}   "
              f"kappa={k:.3f}   agreement={po:.1%}")
        rows.append({"comparison": "coder2 vs coder1 handcodes", "n": len(hs),
                     "kappa": round(k, 4), "agreement": round(po, 4),
                     "n_disagreements": sum(x != y for x, y in zip(a, b))})

    # the single positive (v13 §4)
    pos = [w for w, c in auto.items() if c == "TERM_LEVEL"]
    print("\n  " + "-" * 74)
    for w in pos:
        v = c2.get(w, "(not coded)")
        print(f"  THE SINGLE POSITIVE {w}: coder 2 says {v}")
        print(f"  -> {'CORROBORATED' if v == 'TERM_LEVEL' else 'CONTESTED between coders (v13 §4)'}")
        rows.append({"comparison": "single_positive_" + w, "n": 1,
                     "kappa": "", "agreement": "",
                     "n_disagreements": int(v != "TERM_LEVEL")})

    main_k = next(k for lbl, _, k, _ in results if lbl == "all fetched")
    print("  " + "-" * 74)
    print(f"  PRE-STATED FLOOR (v13 §3): kappa >= {KAPPA_FLOOR}")
    print(f"  RESULT: kappa={main_k:.3f} -> "
          f"{'PASSES' if main_k >= KAPPA_FLOOR else 'BELOW FLOOR: coding reported unreliable, k/n WITHDRAWN'}")

    p = OUT / "irr_v13.csv"
    with p.open("w", newline="") as fh:
        w_ = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w_.writeheader(); w_.writerows(rows)
        w_.writerow({"comparison": "KAPPA_FLOOR", "n": "", "kappa": KAPPA_FLOOR,
                     "agreement": "", "n_disagreements": ""})
    stamp(p, config={"coder2": "separate agent session, blind to codes and "
                               "hypothesis; same model family",
                     "floor": KAPPA_FLOOR, "preregistration": "v13"},
          seed=None, generator=Path(__file__).name)
    print(f"\n  wrote {p.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
