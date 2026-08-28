"""Render the A2 figure from the FROZEN CSVs. No numbers are computed here.

Reads results/a2_identifiability_v1.csv and results/a2_threshold_sensitivity_v1.csv.

Run:  PYTHONPATH=src python experiments/a2_diagnostic_identifiability_figure.py
Out:  results/figure/a2/a2_diagnostic_limits_v1.png (and .pdf)
"""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / "results" / "a2_identifiability_v1.csv"
SENS = ROOT / "results" / "a2_threshold_sensitivity_v1.csv"
OUT = ROOT / "results" / "figure" / "a2"

INK = "#1f252e"
GOOD = "#2f855a"
WARN = "#9b2c2c"
MUTE = "#8a94a3"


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
    main_rows, sens = load(MAIN), load(SENS)
    OUT.mkdir(parents=True, exist_ok=True)

    fig, axes = plt.subplots(1, 3, figsize=(15.2, 4.7))
    fig.subplots_adjust(left=0.06, right=0.985, top=0.84, bottom=0.20, wspace=0.34)

    # ---- D1: coverage cannot separate omission from overestimation
    ax = axes[0]
    d1 = [r for r in main_rows if r["finding"] == "D1"]
    names = [r["case"] for r in d1]
    covs = [r["coverage"] for r in d1]
    cols = [GOOD if abs(c - 1.0) < 1e-9 else WARN for c in covs]
    bars = ax.bar(range(len(d1)), covs, color=cols, width=0.55)
    for i, (b, r) in enumerate(zip(bars, d1)):
        ax.text(i, r["coverage"] + 0.03, f"{r['coverage']:.4f}",
                ha="center", fontsize=10, fontweight="bold")
    ax.axhline(1.0, color=MUTE, ls=":", lw=1.3)
    ax.set_xticks(range(len(d1)))
    ax.set_xticklabels(["correct\n(60+40)", "two errors\n(100, acts omitted)",
                        "under only\n(80)"], fontsize=9)
    ax.set_ylim(0, 1.35)
    ax.set_ylabel("coverage")
    ax.set_title("D1 — coverage is not identifiable\ntwo different models, one number",
                 fontsize=11)
    ax.annotate("", xy=(0, 1.16), xytext=(1, 1.16),
                arrowprops=dict(arrowstyle="<->", color=WARN, lw=1.6))
    ax.text(0.5, 1.20, "indistinguishable", ha="center", fontsize=9.5,
            color=WARN, fontweight="bold")

    # ---- D2: honesty is unbounded
    ax = axes[1]
    d2 = [r for r in main_rows if r["finding"] == "D2"]
    hs = [r["honesty"] for r in d2]
    ax.bar(range(len(d2)), hs, color=[GOOD, WARN], width=0.5)
    for i, r in enumerate(d2):
        ax.text(i, r["honesty"] * 1.25, f"{r['honesty']:.2f}",
                ha="center", fontsize=10, fontweight="bold")
    ax.axhline(1.0, color=MUTE, ls=":", lw=1.3)
    ax.set_yscale("log")
    ax.set_ylim(0.5, 600)
    ax.set_xticks(range(len(d2)))
    ax.set_xticklabels(["declares the real\n40-unit workspace",
                        "declares one vague\n'other: 10000'"], fontsize=9)
    ax.set_ylabel("honesty  (log scale)")
    # DERIVED FROM THE DATA, never hard-coded (audit-v01 T3-F011). This title
    # asserted "both verdicts: holds_only_augmented" while the frozen CSV said
    # the vague `other: 10000` case is OVERDECLARED. The R2 repair of 2026-08-05
    # changed that verdict; the string did not follow, because a literal cannot.
    # A figure that states a verdict its own data contradicts is the §6.6
    # failure class, and hard-coding is how it happens every time.
    _verdicts = [r["verdict"] for r in d2]
    _subtitle = ("both verdicts: " + _verdicts[0]
                 if len(set(_verdicts)) == 1
                 else " vs ".join(_verdicts))
    ax.set_title(f"D2 — honesty rewards vagueness\n{_subtitle}", fontsize=11)

    # ---- D3/D4: the vacuity threshold decides the headline
    ax = axes[2]
    covs_u = sorted({r["coverage"] for r in sens})
    ths = sorted({r["vacuous_above"] for r in sens})
    grid = {(r["coverage"], r["vacuous_above"]): r["verdict"] for r in sens}
    for i, cov in enumerate(covs_u):
        for j, th in enumerate(ths):
            vac = grid[(cov, th)] == "vacuous"
            ax.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1,
                                       facecolor=WARN if vac else GOOD,
                                       alpha=0.75, edgecolor="white", lw=1.5))
    ax.set_xlim(-0.5, len(ths) - 0.5)
    ax.set_ylim(-0.5, len(covs_u) - 0.5)
    ax.set_xticks(range(len(ths)))
    ax.set_xticklabels([f"{t}" for t in ths])
    ax.set_yticks(range(len(covs_u)))
    ax.set_yticklabels([f"{c:.2f}" for c in covs_u])
    ax.set_xlabel("vacuous_above threshold  (default 2.0)")
    ax.set_ylabel("coverage of the bound")
    ax.set_title("D4 — an unjustified default sets the rate\n"
                 "red = VACUOUS, green = HOLDS", fontsize=11)
    ax.axvline(ths.index(2.0) + 0.5, color=INK, lw=2.0)
    ax.text(ths.index(2.0) + 0.58, len(covs_u) - 0.75, "default",
            fontsize=9, color=INK, rotation=90, va="top")

    for ext in ("png", "pdf"):
        p = OUT / f"a2_diagnostic_limits_v1.{ext}"
        fig.savefig(p, dpi=200, bbox_inches="tight")
        print(f"wrote {p.relative_to(ROOT)}")
    plt.close(fig)


if __name__ == "__main__":
    main()
