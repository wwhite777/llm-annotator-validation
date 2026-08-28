"""Render the A3 figure from the FROZEN CSVs. No numbers are computed here.

Reads results/a3_flagship_ledger_v1.csv, a3_flagship_audit_v1.csv and
a3_block_split_v1.csv.

Three panels, one message each, nothing overlapping:
  A  what the paper's own code accounts for, beside what the paper prints
  B  the same comparison zoomed to the disagreement, against the pre-stated slack
  C  the second defect: same model, two different partitions of it

Run:  PYTHONPATH=src python experiments/a3_flagship_provenance_figure.py
Out:  results/figure/a3/a3_flagship_provenance_v1.png (and .pdf)
"""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "results" / "a3_flagship_ledger_v1.csv"
AUDIT = ROOT / "results" / "a3_flagship_audit_v1.csv"
BLOCKS = ROOT / "results" / "a3_block_split_v1.csv"
OUT = ROOT / "results" / "figure" / "a3"

INK = "#1f252e"
WARN = "#9b2c2c"
CODE = "#2f855a"
TERM = ["#274c77", "#4f83b3", "#9dbfdb"]
PAPER_GREY = "#d8dee8"


def load(p: Path) -> list[dict]:
    with p.open() as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        for k, v in r.items():
            try:
                r[k] = float(v)
            except (TypeError, ValueError):
                pass
    return rows


def main() -> None:
    led, aud, blk = load(LEDGER), load(AUDIT), load(BLOCKS)
    OUT.mkdir(parents=True, exist_ok=True)

    printed = next(r["value_kb"] for r in led if r["coverage_class"] == "printed")
    measured = next(r["value_kb"] for r in led if r["coverage_class"] == "measured")
    terms = [r for r in led if r["ledger"] == "sram_code_rederived"
             and r["coverage_class"] == "on_ledger"]
    a_printed = next(r for r in aud if r["ledger"] == "sram_as_printed")
    a_code = next(r for r in aud if r["ledger"] == "sram_code_rederived")
    tol = a_printed["tolerance"]
    slack_top = printed * (1.0 + tol)

    fig, axes = plt.subplots(1, 3, figsize=(16.4, 5.4),
                             gridspec_kw={"width_ratios": [1.0, 1.05, 1.55]})
    fig.subplots_adjust(left=0.055, right=0.99, top=0.80, bottom=0.17, wspace=0.30)

    # ---- A: the two accounts, at full scale ----------------------------------
    ax = axes[0]
    bottom = 0.0
    for i, t in enumerate(terms):
        ax.bar(0.0, t["value_kb"], bottom=bottom, width=0.46,
               color=TERM[i % len(TERM)], edgecolor="white", lw=1.2,
               label=str(t["term"]))
        ax.text(0.0, bottom + t["value_kb"] / 2, f"{t['value_kb']:.2f}",
                ha="center", va="center", fontsize=10.5, color="white",
                fontweight="bold")
        bottom += t["value_kb"]
    ax.bar(1.0, printed, width=0.46, color=PAPER_GREY, edgecolor=INK, lw=1.2)
    ax.text(1.0, printed / 2, f"{printed:.1f}\n\none printed\ntotal;\nno terms",
            ha="center", va="center", fontsize=9.5, color=INK)
    ax.set_xlim(-0.55, 1.55)
    ax.set_ylim(0, 760)
    ax.set_xticks([0.0, 1.0])
    ax.set_xticklabels(["the paper's OWN code\n(k = 1, config M1)",
                        "the paper's PRINTED\nguarantee (Table 8)"], fontsize=9.5)
    ax.set_ylabel("training memory  (KB)")
    ax.set_title("A · Two accounts of one number", fontsize=11.5)
    ax.legend(loc="upper center", fontsize=8.5, frameon=True, framealpha=0.97,
              ncol=1)

    # ---- B: the same thing, zoomed to the disagreement ------------------------
    ax = axes[1]
    ax.axhspan(printed, slack_top, color=WARN, alpha=0.16, zorder=1)
    ax.axhline(printed, color=INK, lw=1.8, zorder=3)
    ax.axhline(measured, color=CODE, lw=1.8, ls="--", zorder=3)
    ax.annotate("", xy=(0.30, printed), xytext=(0.30, measured),
                arrowprops=dict(arrowstyle="<->", color=WARN, lw=2.0), zorder=4)
    ax.text(0.38, (printed + measured) / 2,
            f"{measured - printed:.2f} KB undeclared\n"
            f"{(measured - printed) / printed:+.3%} of the bound",
            fontsize=10, color=WARN, va="center", fontweight="bold")
    ax.text(0.04, measured + 0.35, f"the paper's own code:  {measured:.2f}",
            fontsize=9.5, color=CODE, va="bottom")
    ax.text(0.04, printed - 0.45, f"the printed guarantee:  {printed:.1f}",
            fontsize=9.5, color=INK, va="top")
    ax.text(0.42, 507.06, f"{tol:.1%} slack ends {slack_top:.2f}",
            fontsize=9, color=WARN, va="bottom", style="italic")
    ax.set_xlim(0, 1)
    ax.set_ylim(504.0, 513.0)
    ax.set_xticks([])
    ax.set_ylabel("training memory  (KB)")
    ax.set_title("B · The gap the full scale hides", fontsize=11.5)
    ax.text(0.04, 505.55,
            f"as printed:   {str(a_printed['verdict']).upper()}\n"
            f"coverage {a_printed['coverage']:.4f} · basis undeclared",
            fontsize=9, color=WARN, fontweight="bold", va="top")
    ax.text(0.04, 504.75,
            f"terms named: {str(a_code['verdict']).upper()}\n"
            f"coverage {a_code['coverage']:.4f} · basis declared",
            fontsize=9, color=CODE, fontweight="bold", va="top")

    # ---- C: the phantom split ------------------------------------------------
    ax = axes[2]
    rows = [r for r in blk if r["block"] != "TOTAL"]
    total = next(r for r in blk if r["block"] == "TOTAL")
    idx = list(range(len(rows)))
    w = 0.36
    ax.bar([i - w / 2 for i in idx], [r["paper_params"] for r in rows], width=w,
           color=WARN, alpha=0.85, label="printed in the paper")
    ax.bar([i + w / 2 for i in idx], [r["code_params"] for r in rows], width=w,
           color=CODE, alpha=0.85, label="counted in the code")
    top = max(max(r["paper_params"], r["code_params"]) for r in rows)
    for i, r in enumerate(rows):
        if abs(r["delta"]) < 1:
            continue
        y = max(r["paper_params"], r["code_params"])
        ax.text(i, y + top * 0.03, f"{r['delta']:+,.0f}", ha="center",
                fontsize=9.5, color=WARN, fontweight="bold")
    ax.set_xticks(idx)
    ax.set_xticklabels([str(r["block"]) for r in rows], fontsize=9.5)
    ax.set_ylim(0, top * 1.42)
    ax.set_ylabel("parameters in the block")
    ax.set_title("C · Same model, two partitions of it", fontsize=11.5)
    ax.legend(loc="upper left", fontsize=9, frameon=True, framealpha=0.97)
    ax.text(len(rows) - 0.55, top * 1.33,
            f"totals differ by {abs(total['delta']):,.0f}\n"
            f"one block differs by "
            f"{max(abs(r['delta']) for r in rows):,.0f}\n"
            "the verdict reads the total only,\nso it cannot see this",
            fontsize=9.5, color=INK, style="italic", ha="right", va="top")

    for ext in ("png", "pdf"):
        p = OUT / f"a3_flagship_provenance_v1.{ext}"
        fig.savefig(p, dpi=200, bbox_inches="tight")
        print(f"wrote {p.relative_to(ROOT)}")
    plt.close(fig)


if __name__ == "__main__":
    main()
