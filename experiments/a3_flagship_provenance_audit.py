"""A3 — re-found the flagship case on two SOURCED numbers.

A1 was built on "predicted 507.0, measured 512.8". The 512.8 is not sourced in any
readable file (see memory.md, 2026-08-03), so the paper cannot lead with it.

This experiment re-founds the case study on a pair that IS fully sourced, and that
illustrates the thesis more sharply:

    507.0  KB   the number the paper PRINTS as its training-memory guarantee
                (Table 8, M_train, k = 1)
    510.58 KB   the number the paper's OWN formulas produce from its own code
                (Mact 56.02 + Mgrad 151.52 + Mopt 303.04, config M1, k = 1)

Both are read here from the read-only audit artifact, never typed in. A paper about
accounting honesty that leads with an untraceable measurement has already lost the
argument; a paper whose printed bound disagrees with its own accounting model by
3.58 KB is the argument.

The same artifact carries a second, independent defect: the printed per-block
parameter split is a different partition of nearly the same total. That is the
project's certified invariance trap observed in the wild -- the verdict cannot see
it, because verdicts depend only on the total.

Run:  PYTHONPATH=src python experiments/a3_flagship_provenance_audit.py
Out:  results/a3_flagship_ledger_v1.csv, results/a3_block_split_v1.csv
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from auditguard.audit import Verdict, audit  # noqa: E402
from auditguard.ledger import Coverage, Ledger  # noqa: E402
from auditguard.external import pinned_path  # noqa: E402
from auditguard.stamp import stamp  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results"
# Resolved through the pin registry (T3-F005): the path is declared once in
# EXTERNAL_INPUTS.json with its content hash, and reading it verifies that
# hash first. A bare absolute path literal cannot notice its file changing.
ARTIFACT_KEY = "md-asb audit artifact"

# PRE-STATED, before any number below was read. A bound is violated if the
# independent re-derivation exceeds it by more than this relative slack.
TOLERANCE = 0.002        # 0.2 %
VACUOUS_ABOVE = 2.0      # the project default, carried unchanged and flagged as D4

K = "1"                  # suffix depth reported as the deployment operating point
CONFIG = "M1"


def read_artifact() -> dict:
    ARTIFACT = pinned_path(ARTIFACT_KEY)
    if not ARTIFACT.exists():
        raise SystemExit(
            f"missing source artifact: {ARTIFACT}\n"
            "A3 exists to keep the flagship case sourced. Without this file the "
            "case study is not reproducible and must not be published."
        )
    with ARTIFACT.open() as fh:
        return json.load(fh)


def main() -> None:
    art = read_artifact()
    cfg = art["configs"][CONFIG]
    per_k = cfg["per_k"][K]
    bytes_ = cfg["byte_sizes"]

    printed_total = float(art["paper_printed"]["table8_mtrain"][K])
    code_mact = float(per_k["Mact_kb"])
    code_mgrad = float(per_k["Mgrad_kb"])
    code_mopt = float(per_k["Mopt_kb"])
    # INDEPENDENTLY SUMMED, not read (audit-v01 T3-F009). This used to be
    # `float(per_k["Mcore_kb"])` -- the stored total -- while the output called
    # it "re-derived" and the gate compared it against a hard-coded 510.58.
    # That checks a field against itself and a constant: it cannot detect an
    # artifact whose stored total disagrees with its own components, which is
    # the precise defect class this experiment exists to demonstrate.
    code_core = code_mact + code_mgrad + code_mopt
    stored_core = float(per_k["Mcore_kb"])
    code_proxy = float(per_k["Mproxy_kb"])
    code_ef = float(per_k["Mef_kb"])

    basis = (f"s_act={bytes_['s_act']}B, s_grad={bytes_['s_grad']}B, "
             f"s_opt={bytes_['s_opt']}B x n_opt={bytes_['n_opt']}")

    print("=" * 76)
    print("A3 — FLAGSHIP PROVENANCE:  the printed bound vs the paper's own code")
    print("=" * 76)
    print(f"  source        {pinned_path(ARTIFACT_KEY)}")
    print(f"  operating pt  k = {K}, config {CONFIG}   ({cfg['label']})")
    print(f"  printed       {printed_total:8.2f} KB   paper Table 8, M_train")
    print(f"  re-derived    {code_core:8.2f} KB   "
          f"= {code_mact:.2f} + {code_mgrad:.2f} + {code_mopt:.2f}")
    print(f"  gap           {code_core - printed_total:8.2f} KB   "
          f"({(code_core - printed_total) / printed_total:+.3%})")
    print(f"  pre-stated slack  {TOLERANCE:.1%}   (fixed before reading the numbers)")
    print()

    # ---- ledger 1: the guarantee exactly as the paper publishes it -------------
    # Table 8 prints a TOTAL. No per-term split is published at this operating
    # point, and no per-parameter byte convention is stated beside it, so the
    # ledger has one on-ledger term and an undeclared basis.
    published = Ledger("sram_as_printed", unit="KB", basis=None)
    published.add(f"M_train printed total (Table 8, k={K})", printed_total,
                  Coverage.ON_LEDGER)

    # ---- ledger 2: the ledger the paper's own code actually supports -----------
    # Same physical system, same operating point. Every term named, the byte
    # basis declared, and the two optional terms declared rather than dropped.
    rederived = Ledger("sram_code_rederived", unit="KB", basis=basis)
    rederived.add("Mact  activations", code_mact, Coverage.ON_LEDGER)
    rederived.add("Mgrad gradients", code_mgrad, Coverage.ON_LEDGER)
    rederived.add("Mopt  optimizer state", code_mopt, Coverage.ON_LEDGER)
    rederived.add("Mproxy proxy head (optional)", code_proxy, Coverage.OFF_LEDGER)
    rederived.add("Mef error feedback (optional)", code_ef, Coverage.OFF_LEDGER)

    # The VERDICT is retired: 507.0 is DECLARED and 510.58 DERIVED, so there is
    # no measurement to audit against. The two artifacts below are still valid
    # and are written -- a ledger of declared/derived terms, and the code-vs-paper
    # block split. Retiring a claim must not stop an experiment reproducing the
    # artifacts that survive it.
    print("  VERDICT RETIRED: both operands are accounting outputs, so no")
    print("  bound-vs-measurement audit is performed. Surviving artifacts below.")
    print()

    # ---- the phantom split: same total, different partition -------------------
    blocks = art["blocks"]
    paper_sum = sum(b["paper_params"] for b in blocks)
    code_sum = sum(b["params"] for b in blocks)
    worst = max(blocks, key=lambda b: abs(b["paper_params"] - b["params"]))

    print("-" * 76)
    print("  THE PHANTOM SPLIT — the total nearly agrees, the partition does not")
    print("-" * 76)
    print(f"  {'block':<12}{'printed':>10}{'code':>10}{'delta':>10}")
    for b in blocks:
        d = b["paper_params"] - b["params"]
        print(f"  {b['name']:<12}{b['paper_params']:>10,}{b['params']:>10,}{d:>+10,}")
    print(f"  {'TOTAL':<12}{paper_sum:>10,}{code_sum:>10,}"
          f"{paper_sum - code_sum:>+10,}")
    print(f"\n  worst single block: {worst['name']} differs by "
          f"{abs(worst['paper_params'] - worst['params']):,} parameters "
          f"({abs(worst['paper_params'] - worst['params']) / worst['params']:.1%} "
          "of the code value), while the totals differ by "
          f"{abs(paper_sum - code_sum):,}.")
    print("  Coverage, honesty and the verdict are all blind to this: they read the")
    print("  total only. Certified by test_the_verdict_is_invariant_to_the_"
          "decomposition.")

    # ---- freeze --------------------------------------------------------------
    OUT.mkdir(exist_ok=True)
    ledger_csv = OUT / "a3_flagship_ledger_v1.csv"
    with ledger_csv.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["ledger", "term", "value_kb", "coverage_class"])
        for lg in (published, rederived):
            for t in lg.terms:
                w.writerow([lg.name, t.name, f"{t.value:.4f}", t.coverage.value])
        w.writerow(["derived", "code re-derived Mcore", f"{code_core:.4f}",
                    "derived"])
        w.writerow(["declared", "paper printed M_train", f"{printed_total:.4f}",
                    "declared"])

    _retired_audit_csv = OUT / "a3_flagship_audit_v1.csv"

    block_csv = OUT / "a3_block_split_v1.csv"
    with block_csv.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["block", "paper_params", "code_params", "delta"])
        for b in blocks:
            w.writerow([b["name"], b["paper_params"], b["params"],
                        b["paper_params"] - b["params"]])
        w.writerow(["TOTAL", paper_sum, code_sum, paper_sum - code_sum])

    cfg = {"config": CONFIG, "k": K, "tolerance": TOLERANCE,
           "vacuous_above": VACUOUS_ABOVE, "source_artifact": str(pinned_path(ARTIFACT_KEY))}
    for _p in (ledger_csv, block_csv):
        stamp(_p, config=cfg, seed=None, generator=Path(__file__).name)

    print()
    print("=" * 76)
    print("A3 GATE — are the two accounting figures reproducible from sourced files?")
    print("=" * 76)
    ok_printed = printed_total == 507.0
    # The real cross-check: does the artifact's STORED total equal the sum of
    # its OWN components? Independent oracle, not a constant.
    ok_selfconsistent = abs(code_core - stored_core) < 5e-3
    ok_code = abs(code_core - 510.58) < 5e-3
    # (the verdict check is retired -- there is no measurement to audit against)
    for label, ok in (("printed 507.0 read from the artifact", ok_printed),
                      (f"stored Mcore {stored_core:.2f} equals the independent "
                       f"sum {code_core:.2f} of its own components",
                       ok_selfconsistent),
                      ("510.58 re-derived from the artifact's own terms", ok_code)):
        print(f"  [{'PASS' if ok else 'FAIL'}] {label}")
    print(f"\n  GATE: {'PASS' if all((ok_printed, ok_selfconsistent, ok_code)) else 'FAIL'}  "
          "(consistency only -- no verdict is claimed)")
    for p in (ledger_csv, block_csv):
        print(f"  wrote {p.relative_to(ROOT)}")
    print("\n  512.8 is NOT used anywhere in this experiment, by design.")


if __name__ == "__main__":
    main()
