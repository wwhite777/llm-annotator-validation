"""Gate T3-A — the kill gate, run BEFORE the reconstruction sweep.

Screens candidate papers for one property only: does a term-level ledger exist
at all, or is only a single total available? The pre-stated rule
(preregistration_v01.md §5, frozen at commit 1c6db93 before any candidate was
read) is that if fewer than half yield a term-level ledger, the corpus study
becomes "n papers, of which k" and k is the headline.

DEDUPLICATION MATTERS HERE. The inventory returned md-asb and
repos/sram-budgeting-on-device as two candidates; their artifacts are
byte-identical (sha256 480c4a5c...), because the repo is the published mirror
of that paper. They are ONE candidate. A study about miscounted accounting that
inflates its own denominator by counting one artifact twice would be making its
own subject's error.

Run:  PYTHONPATH=src python experiments/gate_t3a_screen.py
Out:  results/gate_t3a_screen_v1.csv (+ .stamp.json)
"""
from __future__ import annotations

import csv
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from auditguard.reconstruct import (  # noqa: E402
    Candidate, Reconstructibility, gate_verdict, screen)
from auditguard.external import pinned_path  # noqa: E402
from auditguard.stamp import stamp  # noqa: E402

OUT = ROOT / "results"

# Own papers first (preregistration §4). Every artifact path below was verified
# to exist, and every "no artifact" was verified to be genuinely absent rather
# than merely not found.
CANDIDATES = [
    Candidate(
        name="md-asb SRAM budget",
        claim_type="training memory M_train (KB)",
        where_claimed="Table 8, k=1",
        artifact=pinned_path("md-asb audit artifact"),
        published_value=507.0,
        note="own paper. Mirrored at repos/sram-budgeting-on-device with a "
             "byte-identical artifact; counted ONCE."),
    Candidate(
        name="p2 LLM compression",
        claim_type="model memory (GB) per compression setting",
        where_claimed="p2_corrections.md, Table 1 memory_gb",
        artifact=pinned_path("p2 results table"),
        published_value=None,
        note="own paper. One memory figure per configuration row."),
    Candidate(
        name="BrainFuse parameter budget",
        claim_type="total parameters and a 6-component split",
        where_claimed="Table 3, BrainFuse parameter summary",
        artifact=None,
        published_value=127.4,
        note="own paper. bf/metadata/number_audit.csv lists the headline "
             "numbers with source_artifact EMPTY and verified=N, i.e. the "
             "paper's own audit file records them as projected and "
             "unsupported. Listing a number is not supporting it."),
    Candidate(
        name="DeltaRoute parameter scale",
        claim_type="parameter scale (1.3B / 3B)",
        where_claimed="NeurIPS2026_Upgrade_Plan.md:72",
        artifact=None,
        published_value=None,
        note="own paper. No artifact on this machine; result/ was previously "
             "found empty with fabricated tables (2026-07-03)."),
]


def main() -> None:
    # dedup guard: identical artifact bytes => one candidate, enforced not assumed
    seen: dict[str, str] = {}
    for c in CANDIDATES:
        if c.artifact and Path(c.artifact).exists():
            h = hashlib.sha256(Path(c.artifact).read_bytes()).hexdigest()
            if h in seen:
                raise SystemExit(
                    f"DUPLICATE ARTIFACT: '{c.name}' and '{seen[h]}' share "
                    f"sha256 {h[:12]}. Counting both would inflate n and k.")
            seen[h] = c.name

    results = [screen(c) for c in CANDIDATES]

    print("=" * 78)
    print("GATE T3-A — does a term-level ledger exist at all?")
    print("=" * 78)
    print(f"  rule frozen in preregistration_v01.md §5 BEFORE any candidate "
          f"was read\n")
    print(f"  {'candidate':<32}{'outcome':<14}{'terms':>6}   detail")
    for r in results:
        print(f"  {r.candidate:<32}{r.outcome.value:<14}{r.n_terms:>6}   "
              f"{r.detail[:60]}")

    proceeds, why = gate_verdict(results)
    n, k = len(results), sum(r.is_term_level for r in results)
    print()
    print("-" * 78)
    print(f"  n = {n} screened, k = {k} term-level")
    print(f"  GATE: {'PROCEED AS DESIGNED' if proceeds else 'REFRAME'}")
    print(f"  {why}")
    print("-" * 78)
    print("\n  DEVIATION FROM PREREGISTRATION, declared: §5 says five papers "
          "are\n  screened; four independent candidates exist after "
          "deduplication.\n  n is reported as 4. The denominator was not "
          "chosen after seeing k.")

    OUT.mkdir(exist_ok=True)
    path = OUT / "gate_t3a_screen_v1.csv"
    with path.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["candidate", "claim_type", "where_claimed", "outcome",
                    "n_terms", "published_value", "artifact_present", "detail"])
        for c, r in zip(CANDIDATES, results):
            w.writerow([r.candidate, c.claim_type, c.where_claimed,
                        r.outcome.value, r.n_terms,
                        "" if r.published_value is None else r.published_value,
                        int(c.artifact is not None and Path(c.artifact).exists()),
                        r.detail])
        w.writerow(["GATE", "", "", "proceed" if proceeds else "reframe",
                    k, n, "", why])
    stamp(path, config={"rule": "k*2 >= n", "preregistration": "v01 §5",
                        "candidates": [c.name for c in CANDIDATES]},
          seed=None, generator=Path(__file__).name)
    print(f"\n  wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
