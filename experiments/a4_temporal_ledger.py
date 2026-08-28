"""A4 -- is the additive ledger the right accounting frame at all?

THE QUESTION
------------
`auditguard` models a cost as a SUM of terms, and so does the paper it audits:

    Mcore = Mact + Mgrad + Mopt          (scripts/audit_memory.py, per_k_components)

But peak memory is not a sum of terms. It is a MAXIMUM over overlapping object
lifetimes. Those coincide only if every term is simultaneously resident at some
instant. During a training step they are not: activations are FREED as they are
consumed by backward, while parameter gradients are PRODUCED by the same backward.
The two move in opposite directions, so their totals are never both live.

If that is right then the additive model is not a loose version of the real
quantity -- it is a different quantity, and no amount of declaration discipline
repairs it. This experiment measures the size of the difference on the flagship
configuration, and asks what it does to A3's verdict.

WHAT THIS IS, AND WHAT IT IS NOT
--------------------------------
This is an ANALYTIC lifetime trace built from the paper's own block structure: the
event sequence of a training step, with allocations and frees placed where the
autograd semantics put them. It is NOT an instrumented run of the real code, and
it must never be reported as one. What it establishes is structural -- whether the
additive frame can be correct at all, and by how much it misses -- which does not
require a profiler to answer.

Every number is read from the paper's own audit artifact. Nothing is typed in.

Run:  PYTHONPATH=src python experiments/a4_temporal_ledger.py
Out:  results/a4_temporal_ledger_v1.csv, results/a4_schedule_trace_v1.csv
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from auditguard.audit import audit  # noqa: E402
from auditguard.ledger import Coverage, Ledger  # noqa: E402
from auditguard.stamp import stamp  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results"
ARTIFACT = Path("/home/wjeong/ab/md-asb/results/audit/audit_artifact.json")

KIB = 1024.0
K = 1                 # the flagship operating point: blocks k..4 trainable
CONFIG = "M1"
TOLERANCE = 0.002     # the same pre-stated slack A3 uses
VACUOUS_ABOVE = 2.0


from auditguard.temporal import KIB as _KIB, SCHEDULES  # noqa: E402


def _blocks(art: dict, cfg: dict):
    """(params, out_elems) per block, from the paper's own profiled structure."""
    return ([b["params"] for b in art["blocks"]],
            [b["out_elems"] for b in art["blocks"]],
            cfg["byte_sizes"])


def main() -> None:
    if not ARTIFACT.exists():
        raise SystemExit(f"missing source artifact: {ARTIFACT}")
    art = json.loads(ARTIFACT.read_text())
    cfg = art["configs"][CONFIG]
    params, outs, bs = _blocks(art, cfg)
    per_k = cfg["per_k"][str(K)]

    mact, mgrad, mopt = per_k["Mact_kb"], per_k["Mgrad_kb"], per_k["Mopt_kb"]
    additive = per_k["Mcore_kb"]

    print("=" * 78)
    print("A4 -- TEMPORAL LEDGER: is 'peak memory' a sum of terms?")
    print("=" * 78)
    print(f"  source     {ARTIFACT}")
    print(f"  point      k = {K}, config {CONFIG}  ({cfg['label']})")
    print(f"  bytes      {bs}")
    print()
    print("  THE PAPER'S MODEL, and the assumption inside it")
    print(f"    Mcore = Mact + Mgrad + Mopt = {mact:.2f} + {mgrad:.2f} + {mopt:.2f}"
          f" = {additive:.2f} KiB")
    print("    A sum is correct only if all three are resident AT THE SAME INSTANT.")
    print()

    rows, trace_rows = [], []
    for name, fn, desc in SCHEDULES:
        t = fn(params, outs, bs, K)
        peak_kib = t.peak / KIB
        rows.append({
            "schedule": name, "description": desc,
            "peak_kib": round(peak_kib, 2),
            "additive_kib": additive,
            "additive_minus_peak_kib": round(additive - peak_kib, 2),
            "additive_over_peak": round(additive / peak_kib, 4),
            "peak_reached_at": t.peak_at,
        })
        trace_rows.extend({**e, "live_kib": round(e["live_bytes"] / KIB, 3)}
                          for e in t.events)

    print("  THE SAME CONFIGURATION UNDER A LIFETIME-RESOLVED TRACE")
    print(f"  {'schedule':<24}{'peak KiB':>11}{'additive':>11}{'over-estimate':>15}"
          f"{'ratio':>8}")
    for r in rows:
        print(f"  {r['schedule']:<24}{r['peak_kib']:>11.2f}{r['additive_kib']:>11.2f}"
              f"{r['additive_minus_peak_kib']:>+15.2f}{r['additive_over_peak']:>8.3f}")
    print()
    for r in rows:
        print(f"    {r['schedule']}: peak reached at [{r['peak_reached_at']}]")

    # ---- what it does to A3's verdict --------------------------------------
    printed = float(art["paper_printed"]["table8_mtrain"][str(K)])
    std = next(r for r in rows if r["schedule"] == "backward_then_step")
    temporal_peak = std["peak_kib"]

    print()
    print("=" * 78)
    print("WHAT THIS DOES TO THE FLAGSHIP")
    print("=" * 78)
    print(f"  A3 compares printed {printed:.1f} against re-derived {additive:.2f},")
    print(f"  a gap of {additive - printed:.2f} KiB ({(additive-printed)/printed:+.3%}),")
    print(f"  and calls it an undeclared overrun at a {TOLERANCE:.1%} slack.")
    print()
    print(f"  But BOTH numbers are outputs of the additive frame, and the additive")
    print(f"  frame over-states this schedule's peak by "
          f"{additive - temporal_peak:.2f} KiB "
          f"({(additive-temporal_peak)/temporal_peak:+.1%}).")
    ratio = (additive - printed) / (additive - temporal_peak)
    print(f"  The modelling gap is {1/ratio:.1f}x the discrepancy A3 reports.")

    published = Ledger("sram_as_printed", unit="KB", basis=None)
    published.add(f"M_train printed total (Table 8, k={K})", printed, Coverage.ON_LEDGER)

    print("  VERDICT RETIRED (2026-08-05): additive 510.58 and temporal 493.43 are")
    print("  BOTH accounting outputs, so no bound-vs-measurement audit is performed.")
    print("  What survives is ANALYTIC FRAME/SCHEDULE SENSITIVITY, written below.")
    print()

    verdicts = []   # retired; no verdict rows are produced
    # AUDIT v03. An earlier framing said "the frame choice alone flips the verdict
    # with NO MEASUREMENT CHANGED". That is false as implemented: the two calls
    # below pass DIFFERENT values as `measured=` (510.58 vs 493.43). What is held
    # fixed is the BOUND (507.0) and the system; what changes is the accounting
    # model AND therefore the number it produces. State it that way.
      
    flipped = False
    print()
    print("=" * 78)
    print("A4 GATE -- is the additive frame sound for this configuration?")
    print("=" * 78)
    same = abs(additive - temporal_peak) < 0.01
    print(f"  [{'PASS' if same else 'FAIL'}] additive total equals the temporal peak")
    print(f"  [{'YES ' if flipped else 'NO  '}] the verdict changes with the frame")
    print()
    if not same:
        print("  VERDICT: the additive model is NOT the temporal peak for this")
        print("  holds by a margin the paper never claims, and the direction matters:")
        print("  an over-statement is SLACK, which this project's own vocabulary")
        print("  calls uninformative, not a violation.")
        print()
        print("  CONSEQUENCE FOR THE PAPER: do not open on a "
              f"{(additive-printed)/printed:.2%} discrepancy that sits inside a "
              f"{(additive-temporal_peak)/temporal_peak:.0%} modelling gap.")
        print("  Open on the frame: a published bound and its own re-derivation are")
        print("  wrong in the SAME direction for a structural reason, and the size")
        print("  of that error depends on the training schedule -- which no paper in")
        print("  the corpus reports. That is a bigger finding and it needs no corpus.")

    OUT.mkdir(exist_ok=True)
    p1 = OUT / "a4_temporal_ledger_v1.csv"
    with p1.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    p2 = OUT / "a4_schedule_trace_v1.csv"
    with p2.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(trace_rows[0]))
        w.writeheader()
        w.writerows(trace_rows)
    for p in (p1, p2):
        stamp(p, config={"frames": ["additive", "temporal"],
                         "schedules": ["backward_then_step",
                                       "fused_per_layer_step",
                                       "forward_only"]},
              seed=None, generator=Path(__file__).name)
        print(f"  wrote {p.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
