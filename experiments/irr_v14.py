"""preregistration_v14.md §4 — dual-threshold reliability between two blind coders.

v13 pre-stated a single κ floor. κ reached 0.777 and passed while the two coders
agreed on ZERO positives, because 55 of 59 papers sit in two easy classes and
carry the aggregate. Guarding κ was guarding the wrong quantity.

v14 therefore requires BOTH:
    (a) κ >= 0.60 over the four categories, AND
    (b) positive-class Jaccard >= 0.50 on TERM_LEVEL.

Both are compiled in here, before either coder's output exists, so neither can
be chosen after the fact. The zero-positives branch is also handled as specified
in v14 §4 rather than being decided when it arises.

Because v14 asks each coder to report the four condition flags T1-T4, this also
localises any disagreement: two coders can reach different codes while agreeing
on three of the four conditions, and knowing WHICH condition splits them says
what to fix.

Usage: irr_v14.py <coderA_file> <coderB_file> <output.csv>

The output path is an ARGUMENT, not a constant. It was a constant, and this
script is registered twice -- once for the v14 evidence layer and once for v15
-- so both records wrote the same file and whichever ran last won. Removal-first
caught it as a sha256 mismatch. A script that can be run for two purposes must
be told which one it is doing.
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
KAPPA_FLOOR = 0.60          # v14 §4(a)
JACCARD_FLOOR = 0.50        # v14 §4(b)
LINE = re.compile(r"\s*(\d+)\s+(W\d+)\s+([A-Z_]+)(?:\s+([YNyn]{4}))?\s*$")


def parse(p: Path) -> dict[str, tuple[str, str]]:
    out = {}
    for line in p.read_text().splitlines():
        m = LINE.match(line)
        if m and m.group(3) in CODES:
            out[m.group(2)] = (m.group(3), (m.group(4) or "").upper())
    return out


def kappa(a: list[str], b: list[str]) -> tuple[float, float]:
    n = len(a)
    if not n:
        return float("nan"), float("nan")
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum((ca[c] / n) * (cb[c] / n) for c in set(a) | set(b))
    return ((po - pe) / (1 - pe) if pe < 1 else float("nan")), po


def main() -> None:
    def _in(a: str) -> Path:
        q = Path(a)
        return q if q.is_absolute() else ROOT / q

    A, B = parse(_in(sys.argv[1])), parse(_in(sys.argv[2]))
    ids = [w for w in A if w in B]
    ca = [A[w][0] for w in ids]
    cb = [B[w][0] for w in ids]
    k, po = kappa(ca, cb)

    pa = {w for w in ids if A[w][0] == "TERM_LEVEL"}
    pb = {w for w in ids if B[w][0] == "TERM_LEVEL"}
    inter, union = len(pa & pb), len(pa | pb)
    jac = (inter / union) if union else None

    print("=" * 78)
    print(f"INTER-RATER RELIABILITY v14 — two blind coders, n={len(ids)}")
    print("=" * 78)
    print(f"\n  (a) kappa (4 categories) = {k:.3f}   agreement = {po:.1%}"
          f"   floor {KAPPA_FLOOR}  -> {'PASS' if k >= KAPPA_FLOOR else 'FAIL'}")
    if jac is None:
        print(f"  (b) positive-class Jaccard UNDEFINED — both coders returned "
              f"zero positives.\n      v14 §4 waives (b) and reports unanimous "
              "absence.")
        b_ok = True
    else:
        print(f"  (b) positive-class Jaccard = {jac:.2f}  ({inter} shared of "
              f"{union} union)   floor {JACCARD_FLOOR}"
              f"  -> {'PASS' if jac >= JACCARD_FLOOR else 'FAIL'}")
        b_ok = jac >= JACCARD_FLOOR
    print(f"\n  coder A positives: {sorted(pa) or 'none'}")
    print(f"  coder B positives: {sorted(pb) or 'none'}")
    print(f"  agreed positives : {sorted(pa & pb) or 'NONE'}")

    # which CONDITION splits them, where flags were reported
    print("\n  disagreements, with the condition flags that produced them:")
    dis = [w for w in ids if A[w][0] != B[w][0]]
    for w in dis[:12]:
        print(f"    {w:13s} A={A[w][0]:<18s}{A[w][1]:<6s} "
              f"B={B[w][0]:<18s}{B[w][1]}")
    if not dis:
        print("    (none)")
    if len(dis) > 12:
        print(f"    ... and {len(dis)-12} more")

    # per-condition agreement, which localises the fix
    cond_rows = []
    if all(A[w][1] and B[w][1] for w in ids):
        print("\n  per-condition agreement:")
        for i, name in enumerate(("T1 stated total", "T2 two components",
                                  "T3 additivity", "T4 one artifact")):
            agree = sum(A[w][1][i] == B[w][1][i] for w in ids) / len(ids)
            print(f"    {name:20s} {agree:.1%}")
            cond_rows.append({"comparison": f"condition_{name[:2]}",
                              "n": len(ids), "kappa": "",
                              "agreement": round(agree, 4), "verdict": ""})

    passed = (k >= KAPPA_FLOOR) and b_ok
    print("\n  " + "-" * 74)
    print(f"  v14 §4 requires BOTH. RESULT: "
          f"{'BOTH PASS -- k may be reported' if passed else 'FAILED -- k is NOT reported'}")

    rows = [{"comparison": "kappa_4cat", "n": len(ids), "kappa": round(k, 4),
             "agreement": round(po, 4),
             "verdict": "pass" if k >= KAPPA_FLOOR else "fail"},
            {"comparison": "positive_jaccard", "n": union,
             "kappa": "", "agreement": (round(jac, 4) if jac is not None else ""),
             "verdict": ("waived-zero-positives" if jac is None
                         else ("pass" if b_ok else "fail"))},
            {"comparison": "OVERALL", "n": len(ids), "kappa": "", "agreement": "",
             "verdict": "reportable" if passed else "not reportable"}] + cond_rows
    # resolve a relative output path against the repo root, so the script works
    # whether invoked from the repo or from a verification worktree
    p = Path(sys.argv[3]) if len(sys.argv) > 3 else OUT / "irr_v14.csv"
    if not p.is_absolute():
        p = ROOT / p
    with p.open("w", newline="") as fh:
        w_ = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w_.writeheader(); w_.writerows(rows)
    stamp(p, config={"coders": "two fresh blind agent sessions; author codes "
                               "nothing", "kappa_floor": KAPPA_FLOOR,
                     "jaccard_floor": JACCARD_FLOOR,
                     "preregistration": "v14 §4"},
          seed=None, generator=Path(__file__).name)
    print(f"  wrote {p.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
