"""A2 is a SYNTHETIC diagnostic study: every "measurement" here is a fixture
constructed to expose a property of the diagnostics, not an observation of any
system. It therefore uses the explicitly-labelled `_synthetic_provenance` path.

A2 — are COVERAGE and HONESTY measuring what the spec says they measure?

RESEARCH_SPEC.md §1 defines two diagnostics:

    COVERAGE = on_ledger / measured          "how much of reality the model sees"
    HONESTY  = (on + off_ledger) / measured   "how much it sees OR admits to missing"

Both are scalars over a scalar measurement. This experiment asks whether that is
enough to support the claims made of them. Four findings, all reproducible here:

  D1  COVERAGE IS NOT IDENTIFIABLE. A model that omits a term and overestimates
      another by the same amount is indistinguishable from a correct one. So
      coverage measures BOUND TIGHTNESS, not term coverage. Measuring the
      advertised quantity needs a term-level MEASURED breakdown, which most
      published papers do not provide. This is a feasibility constraint on the
      N>=30 sweep, and it bears directly on H3 and H4.

  D2  HONESTY IS UNBOUNDED AND GAMEABLE. Declaring one enormous vague exclusion
      [REPAIRED by R2, 2026-08-05: this case now returns OVERDECLARED.]
      ("other: 10000") drives honesty arbitrarily high and still returns
      HOLDS_ONLY_AUGMENTED. `audit(, _synthetic_provenance=Provenance.MEASURED)` applies its vacuity test to the clean bound
      only; the augmented bound is never tested for slack. A corpus study of
      "honesty across the field" would therefore score maximal vagueness as
      maximal honesty -- the opposite of the intended reading.

  D3  [REPAIRED by R4, 2026-08-05] Two denominators once shared the word "share".
      `component_shares()` is REMOVED; the API is now `shares_of_clean_bound()`
      and `shares_of_declared_total()`. The values still differ -- that is
      arithmetic. What was the defect was one name meaning two things.
      Historical statement: `breakdown()['share_of_clean']`
      divided by the clean bound; `component_shares()` divided by clean + off +
      unmodeled. The same term is 1.000 under one and 0.600 under the other. The
      project's own rule is "report the denominator with every percentage".

  D4  THE VACUITY THRESHOLD SETS THE HEADLINE. `vacuous_above=2.0` is a bare
      default. Coverage 2.10 reads VACUOUS at 2.0 and HOLDS at 2.5. Across N>=30
      papers this one constant determines the reported rate of vacuous guarantees.

None of these say the framework is wrong. They say two of its diagnostics are
weaker than their names promise, and that the corpus study must be designed around
that. Fixing the names and adding one verdict is cheap now and expensive at review.

Run:  PYTHONPATH=src python experiments/a2_diagnostic_identifiability_audit.py
Out:  results/a2_identifiability_v1.csv
      results/a2_threshold_sensitivity_v1.csv
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from auditguard.units import Provenance
from auditguard.audit import audit  # noqa: E402
from auditguard.stamp import stamp  # noqa: E402
from auditguard.ledger import Coverage, Ledger  # noqa: E402

OUT = ROOT / "results"
MEASURED = 100.0            # ground truth: weights 60 + activations 40
VACUITY_GRID = (1.5, 2.0, 2.5, 3.0)


def d1_identifiability() -> list[dict]:
    """Two different models, identical diagnostics."""
    cases = [
        ("correct", "models both real terms exactly",
         Ledger("correct", basis="b").add("weights", 60).add("activations", 40)),
        ("two_errors", "omits activations (-40), overestimates weights (+40)",
         Ledger("two_errors", basis="b").add("weights", 100)),
        ("under_only", "omits activations (-40), overestimates weights (+20)",
         Ledger("under_only", basis="b").add("weights", 80)),
    ]
    rows = []
    for nm, desc, lg in cases:
        r = audit(lg, MEASURED, _synthetic_provenance=Provenance.MEASURED)
        rows.append(dict(finding="D1", case=nm, description=desc,
                         clean_bound=lg.clean_bound, measured=MEASURED,
                         coverage=r.coverage, honesty=r.honesty,
                         verdict=r.verdict.value))
    return rows


def d2_honesty_gaming() -> list[dict]:
    """Declaring a large vague exclusion inflates honesty without penalty."""
    cases = [
        ("narrow_honest", "declares the actual 40-unit workspace",
         Ledger("narrow_honest", basis="b").add("w", 60)
         .add("workspace", 40, Coverage.OFF_LEDGER)),
        ("declare_slop", "declares a single vague 'other: 10000'",
         Ledger("declare_slop", basis="b").add("w", 60)
         .add("other", 10_000, Coverage.OFF_LEDGER, note="everything else")),
    ]
    rows = []
    for nm, desc, lg in cases:
        r = audit(lg, MEASURED, _synthetic_provenance=Provenance.MEASURED)
        rows.append(dict(finding="D2", case=nm, description=desc,
                         clean_bound=lg.clean_bound, measured=MEASURED,
                         coverage=r.coverage, honesty=r.honesty,
                         verdict=r.verdict.value))
    return rows


def d3_denominators() -> list[dict]:
    """The same term has two different 'shares' inside one object."""
    lg = Ledger("d3", basis="b").add("w", 60).add("ws", 40, Coverage.OFF_LEDGER)
    shares_clean = {t["name"]: t["share_of_clean_bound"] for t in lg.breakdown()["terms"]}
    shares_total = lg.shares_of_declared_total()
    return [
        dict(finding="D3", case=nm,
             description="share_of_clean divides by clean bound; component_shares "
                         "divides by clean+off+unmodeled",
             clean_bound=lg.clean_bound, measured=MEASURED,
             share_of_clean=shares_clean[nm], share_of_total=shares_total[nm])
        for nm in shares_clean
    ]


def d4_threshold_sensitivity() -> list[dict]:
    """The vacuity verdict is decided by an unjustified default."""
    rows = []
    for clean in (150.0, 190.0, 210.0, 260.0, 310.0):
        lg = Ledger("t", basis="b").add("w", clean)
        for th in VACUITY_GRID:
            rows.append(dict(finding="D4", clean_bound=clean, measured=MEASURED,
                             coverage=clean / MEASURED, vacuous_above=th,
                             verdict=audit(lg, MEASURED,
                                           vacuous_above=th, _synthetic_provenance=Provenance.MEASURED).verdict.value))
    return rows


def write(path: Path, rows: list[dict]) -> None:
    keys: list[str] = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {path.relative_to(ROOT)}  ({len(rows)} rows)")


def main() -> None:
    main_rows = d1_identifiability() + d2_honesty_gaming() + d3_denominators()
    main_csv = OUT / "a2_identifiability_v1.csv"
    write(main_csv, main_rows)
    stamp(main_csv, config={"cases": "D1-D4", "grid": "identifiability"},
          seed=None, generator=Path(__file__).name)

    sens = d4_threshold_sensitivity()
    sens_csv = OUT / "a2_threshold_sensitivity_v1.csv"
    write(sens_csv, sens)
    stamp(sens_csv, config={"sweep": "threshold sensitivity over theta"},
          seed=None, generator=Path(__file__).name)

    d1 = [r for r in main_rows if r["finding"] == "D1"]
    same = [r for r in d1 if abs(r["coverage"] - 1.0) < 1e-12]
    print()
    print("D1 — coverage is not identifiable")
    for r in d1:
        print(f"    {r['case']:<12} clean={r['clean_bound']:>6.1f} "
              f"coverage={r['coverage']:.4f}  {r['verdict']}")
    print(f"    {len(same)} distinct models share coverage 1.0000: "
          f"{[r['case'] for r in same]}")
    print("    => coverage reads BOUND TIGHTNESS. Term coverage needs a")
    print("       term-level measured breakdown, not a scalar total.")

    d2 = [r for r in main_rows if r["finding"] == "D2"]
    print()
    print("D2 — honesty is unbounded and gameable")
    for r in d2:
        print(f"    {r['case']:<14} honesty={r['honesty']:>8.2f}  {r['verdict']}")
    print("    => the vacuity test never touches the augmented bound, so vagueness")
    print("       scores as honesty. A field-level honesty distribution would invert.")

    d3 = [r for r in main_rows if r["finding"] == "D3"]
    print()
    print("D3 — two denominators for 'share' in one module")
    for r in d3:
        print(f"    term {r['case']:<4} share_of_clean={r['share_of_clean']:.3f}  "
              f"share_of_total={r['share_of_total']:.3f}")

    print()
    print("D4 — the vacuity threshold decides the corpus headline")
    flips = {}
    for r in sens:
        flips.setdefault(r["coverage"], {})[r["vacuous_above"]] = r["verdict"]
    for cov, by_th in sorted(flips.items()):
        verdicts = {by_th[t] for t in VACUITY_GRID}
        mark = "  <-- flips" if len(verdicts) > 1 else ""
        print(f"    coverage {cov:.2f}: " +
              " ".join(f"{t}:{by_th[t][:7]}" for t in VACUITY_GRID) + mark)


if __name__ == "__main__":
    main()
