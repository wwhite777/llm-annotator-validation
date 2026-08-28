"""A1 — reconstruct a real violated guarantee from its declared terms.

The motivating case is in the author's own drawer: an SRAM budgeting paper whose
validation table contradicts its own memory guarantee -- predicted 507.0, measured
512.8. That is a 1.1% overrun, small enough to look like rounding and large enough
to be a violated bound.

This experiment asks whether the overrun is EXPLICABLE. Given a plausible term
breakdown, does a known-but-excluded term account for it, or is there cost the
model never named? The harness does not need the real breakdown to be useful: it
shows which candidate omission would produce exactly this signature, which turns
"our number was a bit off" into a specific, checkable hypothesis for the server
run to confirm against the actual code.

Second case: a component-level overhead reported as a 7-42% range that a measured
value of 44.8% falls outside. That is a denominator problem -- a share reported
without stating what it is a share OF.

CPU only, instant. Replace PLACEHOLDER terms with the real ones on the server.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from auditguard.audit import Verdict, audit, compare_ledgers
from auditguard.ledger import Coverage, Ledger

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(exist_ok=True)

# PRE-STATED before running. A bound is violated if measured exceeds it by more
# than this relative slack. Chosen to be generous to the guarantee.
TOLERANCE = 0.002   # 0.2%

MEASURED_SRAM = 512.8
PREDICTED_SRAM = 507.0


def sram_as_published() -> Ledger:
    """The cost model as the guarantee implies it -- everything on-ledger, nothing
    declared as excluded. PLACEHOLDER shares; swap for the real breakdown."""
    lg = Ledger("sram_as_published", unit="KB", basis=None)   # basis undeclared: a defect
    lg.add("weights", 300.0, Coverage.ON_LEDGER)
    lg.add("activations_suffix_hull", 150.0, Coverage.ON_LEDGER)
    lg.add("gradients", 42.0, Coverage.ON_LEDGER)
    lg.add("misc_buffers", 15.0, Coverage.ON_LEDGER)
    return lg


def sram_with_declared_exclusions() -> Ledger:
    """The same model with the workspace and alignment padding DECLARED as
    off-ledger rather than silently dropped. Same clean bound; honest scope."""
    lg = Ledger("sram_audited", unit="KB", basis="mixed_fp16_master_fp32")
    lg.add("weights", 300.0, Coverage.ON_LEDGER)
    lg.add("activations_suffix_hull", 150.0, Coverage.ON_LEDGER)
    lg.add("gradients", 42.0, Coverage.ON_LEDGER)
    lg.add("misc_buffers", 15.0, Coverage.ON_LEDGER)
    lg.add("persistent_workspace", 4.2, Coverage.OFF_LEDGER,
           "kernel scratch; excluded from the published bound")
    lg.add("alignment_padding", 1.6, Coverage.OFF_LEDGER,
           "per-tensor alignment; excluded from the published bound")
    return lg


def main() -> None:
    rows = []

    print("=" * 76)
    print("CASE 1 — a guarantee violated by its own validation table")
    print("=" * 76)
    print(f"  published bound {PREDICTED_SRAM} KB   measured {MEASURED_SRAM} KB   "
          f"overrun {MEASURED_SRAM - PREDICTED_SRAM:+.1f} KB "
          f"({(MEASURED_SRAM/PREDICTED_SRAM - 1):+.2%})\n")

    for lg in (sram_as_published(), sram_with_declared_exclusions()):
        r = audit(lg, MEASURED_SRAM, tolerance=TOLERANCE)
        rows.append(r.as_row())
        print(f"  [{lg.name}]")
        print(f"      clean {r.clean_bound:>7.1f}   augmented {r.augmented_bound:>7.1f}   "
              f"measured {r.measured:>7.1f}")
        print(f"      coverage {r.coverage:>6.1%}   honesty {r.honesty:>6.1%}   "
              f"undeclared gap {r.undeclared_gap:>+7.2f}")
        print(f"      VERDICT: {r.verdict.value}")
        for n in r.notes:
            print(f"        - {n}")
        print()

    print("  Reading: the two ledgers have the SAME clean bound and therefore the")
    print("  same published guarantee. They differ only in whether the excluded")
    print("  terms were named. Naming them converts an unexplained violation into")
    print("  a narrow scope that holds. That is the whole contribution, and it")
    print("  costs one table column.\n")

    print("=" * 76)
    print("CASE 2 — a component share reported without its denominator")
    print("=" * 76)
    lg = sram_with_declared_exclusions()
    shares = lg.component_shares()
    print("  Printed range for a component overhead: 7-42%.  Measured: 44.8%.")
    print("  Shares depend entirely on the denominator chosen:\n")
    total_all = lg.clean_bound + lg.declared_off_ledger + lg.unmodeled
    for name, share_all in sorted(shares.items(), key=lambda kv: -kv[1])[:4]:
        val = next(t.value for t in lg.terms if t.name == name)
        print(f"      {name:<28} {share_all:>7.1%} of total   "
              f"{val/lg.clean_bound:>7.1%} of clean bound")
    print(f"\n      total (all terms) = {total_all:.1f} KB, "
          f"clean bound = {lg.clean_bound:.1f} KB")
    print("  A share of the clean bound and a share of the true total differ by")
    print("  exactly the residual. Report the denominator with every percentage or")
    print("  the range is unfalsifiable -- which is how 44.8% lands outside 7-42%.\n")

    print("=" * 76)
    print("CASE 3 — is a cross-paper comparison even defined?")
    print("=" * 76)
    a = Ledger("paper_A", unit="KB", basis="mixed_fp16_master_fp32")
    a.add("weights", 300.0).add("activations", 150.0)
    b = Ledger("paper_B", unit="KB", basis="fp32_adam")
    b.add("weights", 300.0).add("activations", 150.0).add("optimizer_moments", 600.0)

    cmp = compare_ledgers(a, b)
    print(f"  comparable: {cmp['comparable']}")
    for p in cmp["problems"]:
        print(f"      - {p}")
    print(f"  naive ratio A/B = {cmp['naive_ratio']:.3f}")
    if cmp["warning"]:
        print(f"      {cmp['warning']}")
    print("\n  Three papers in one cluster using 6, ~8 and a five-component basis")
    print("  are not measuring the same quantity. One declared basis fixes all three.\n")

    (OUT / "a1_audit.json").write_text(json.dumps(rows, indent=2))

    print("=" * 76)
    print("PHASE-1 GATE")
    print("=" * 76)
    naive = audit(sram_as_published(), MEASURED_SRAM, tolerance=TOLERANCE)
    honest = audit(sram_with_declared_exclusions(), MEASURED_SRAM, tolerance=TOLERANCE)
    g1 = naive.verdict is Verdict.UNDECLARED_OVERRUN
    g2 = honest.verdict is Verdict.HOLDS_ONLY_AUGMENTED
    g3 = not naive.basis_declared and honest.basis_declared
    print(f"  [{'PASS' if g1 else 'FAIL'}] undeclared model reads as a broken guarantee")
    print(f"  [{'PASS' if g2 else 'FAIL'}] declaring the same exclusions rescues it")
    print(f"  [{'PASS' if g3 else 'FAIL'}] basis-declaration defect is detected")
    print(f"\n  GATE: {'PASS' if (g1 and g2 and g3) else 'FAIL'}")
    print(f"\n  Wrote {OUT / 'a1_audit.json'}")
    print("\n  NEXT (server): replace the PLACEHOLDER terms with the real breakdown")
    print("  from the SRAM paper's own formulas, and re-run. If the real residual")
    print("  is NOT explained by workspace + padding, the omission is something else")
    print("  and finding it is the paper's first result.")


if __name__ == "__main__":
    main()
