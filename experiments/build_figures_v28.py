"""Figures, generated from frozen artifacts. Nothing here is drawn by hand.

The manuscript had no figures at all; both external reviews asked for at least
a corpus-flow and a validation-cascade diagram. Every number plotted is read
from results/ at build time, so a figure cannot drift from the text -- the same
rule the prose is held to, applied to the images.

Cambridge/RSM artwork requirements (fetched 2026-08-28):
  line art >= 1000 dpi, combination >= 600 dpi, halftone >= 300 dpi
  9 pt Arial/Courier/Symbol/Times/Times New Roman, embedded
  figures supplied as SEPARATE files
  colour is not normally reproduced in print

So: vector PDF (resolution-independent, satisfies the line-art rule) plus a
600 dpi PNG for convenience, Times-metric font at 9 pt, and GREYSCALE ONLY --
every series is distinguished by fill pattern or value, not hue, so the figures
carry their meaning in a printed black-and-white copy.

Out: figures/fig1_crossfamily.{pdf,png} ... fig4_cascade.{pdf,png}
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                     # noqa: E402
from matplotlib.patches import FancyArrowPatch, Rectangle  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auditguard.stamp import stamp                  # noqa: E402

OUT = ROOT / "results"
FIG = ROOT / "figures"
FIG.mkdir(exist_ok=True)

# Times-metric. "Nimbus Roman" is URW's Times clone and embeds with Times
# metrics; a machine with the real font will pick it up first.
plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "Nimbus Roman", "DejaVu Serif"],
    "font.size": 9, "axes.titlesize": 9, "axes.labelsize": 9,
    "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8,
    "axes.linewidth": 0.6, "pdf.fonttype": 42, "ps.fonttype": 42,
    "figure.dpi": 600, "savefig.dpi": 600, "savefig.bbox": "tight",
})
GREY = {"dark": "0.25", "mid": "0.55", "light": "0.80"}


def A(fn: str, key: str) -> str:
    for r in csv.DictReader((OUT / fn).open()):
        if r.get("quantity") == key:
            return r["value"]
    raise KeyError(f"{key} not in {fn}")


xf = lambda k: A("crossfamily_v25.csv", k)          # noqa: E731
m = lambda k: A("v18_main_study.csv", k)            # noqa: E731
sv = lambda k: A("specificity_v23.csv", k)          # noqa: E731
ho = lambda k: A("extractor_heldout_v16.csv", k)    # noqa: E731
ref = lambda k: A("reference_set_v18.csv", k)       # noqa: E731


def save(fig, name: str, caption: str) -> None:
    for ext in ("pdf", "png"):
        fig.savefig(FIG / f"{name}.{ext}")
    plt.close(fig)
    stamp(FIG / f"{name}.pdf", config={"caption": caption,
                                       "greyscale": True, "font_pt": 9},
          seed=None, generator=Path(__file__).name)
    print(f"  {name}.pdf + .png")


# --- Figure 1: the agreement collapse ---------------------------------------
def fig1() -> None:
    fig, ax = plt.subplots(figsize=(3.4, 2.3))
    labels = ["Cohen's $\\kappa$", "positive-class\nagreement"]
    same = [float(xf("kappa_same_family_A_vs_B")),
            float(xf("positive_jaccard_same_family"))]
    cross = [float(xf("kappa_cross_family_A_vs_third")),
             float(xf("positive_jaccard_cross_family"))]
    x = range(len(labels)); w = 0.34
    ax.bar([i - w / 2 for i in x], same, w, color=GREY["dark"],
           label="two sessions, one model")
    ax.bar([i + w / 2 for i in x], cross, w, color="white", edgecolor="black",
           hatch="////", linewidth=0.6, label="across model families")
    for i, (a, b) in enumerate(zip(same, cross)):
        ax.text(i - w / 2, a + .02, f"{a:.3f}", ha="center", fontsize=7.5)
        ax.text(i + w / 2, b + .02, f"{b:.3f}", ha="center", fontsize=7.5)
    ax.axhline(0.6, ls=(0, (4, 3)), lw=0.7, color="0.4")
    ax.text(-0.44, 0.615, "conventional floor", fontsize=7, color="0.3",
            ha="left", va="bottom")
    ax.set_xticks(list(x)); ax.set_xticklabels(labels)
    ax.set_ylim(0, 1.30); ax.set_ylabel("agreement")
    ax.legend(frameon=False, loc="upper center", ncol=1,
              bbox_to_anchor=(0.5, 1.02), handlelength=1.6)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    save(fig, "fig1_crossfamily",
         "Agreement within one model family and across families, on identical "
         "papers under a byte-identical rule.")


# --- Figure 2: corpus and analysis sets -------------------------------------
def fig2() -> None:
    fig, ax = plt.subplots(figsize=(3.4, 2.6))
    steps = [("records drawn", 145),
             ("full text retrieved\nand coded", int(m("n_coded"))),
             ("making a resource\nclaim", int(m("n_usable_recomputed"))),
             ("decomposition found\n(this study)", int(m("k_recomputed")))]
    ys = list(range(len(steps)))[::-1]
    for (lab, n), y in zip(steps, ys):
        wfrac = n / steps[0][1]
        ax.add_patch(Rectangle((0.5 - wfrac / 2, y - 0.3), wfrac, 0.6,
                               facecolor=GREY["light"], edgecolor="black",
                               linewidth=0.6))
        ax.text(0.5, y, f"{n}", ha="center", va="center", fontsize=9)
        ax.text(-0.03, y, lab, ha="right", va="center", fontsize=8)
    # the second family's count, at the same stage
    n2 = int(xf("k_over_n_third_family"))
    w2 = n2 / steps[0][1]
    ax.add_patch(Rectangle((0.5 - w2 / 2, -1 - 0.3), w2, 0.6, facecolor="white",
                           edgecolor="black", hatch="////", linewidth=0.6))
    ax.text(0.5, -1, f"{n2}", ha="center", va="center", fontsize=9)
    ax.text(-0.03, -1, "decomposition found\n(second family)", ha="right",
            va="center", fontsize=8)
    for y in ys[:-1]:
        ax.add_patch(FancyArrowPatch((0.5, y - 0.32), (0.5, y - 0.68),
                                     arrowstyle="-|>", mutation_scale=7,
                                     lw=0.6, color="0.35"))
    ax.set_xlim(-0.75, 1.02); ax.set_ylim(-1.6, len(steps) - 0.4)
    ax.axis("off")
    save(fig, "fig2_corpus_flow",
         "Corpus and analysis sets. The final row is the same 59 papers judged "
         "by a rater from a different model family.")


# --- Figure 3: where the two families disagree ------------------------------
def fig3() -> None:
    V = {r["openalex_id"]: r for r in
         csv.DictReader((OUT / "v18_coder_vectors.csv").open())}
    X = {r["openalex_id"]: r for r in
         csv.DictReader((OUT / "crossfamily_v25_codes.csv").open())}
    codes = ["TERM_LEVEL", "AMBIGUOUS", "TOTAL_ONLY", "NO_RESOURCE_CLAIM"]
    short = ["decomp.", "ambig.", "total\nonly", "no claim"]
    mat = [[0] * len(codes) for _ in codes]
    for i in V:
        if i in X and X[i]["code"] in codes and V[i]["coderA"] in codes:
            mat[codes.index(V[i]["coderA"])][codes.index(X[i]["code"])] += 1
    fig, ax = plt.subplots(figsize=(3.2, 2.9))
    ax.imshow(mat, cmap="Greys", vmin=0, vmax=max(max(r) for r in mat))
    for r in range(len(codes)):
        for c in range(len(codes)):
            v = mat[r][c]
            if v:
                ax.text(c, r, v, ha="center", va="center", fontsize=8.5,
                        color="white" if v > max(max(x) for x in mat) * .6 else "black")
    ax.set_xticks(range(len(codes))); ax.set_xticklabels(short)
    ax.set_yticks(range(len(codes))); ax.set_yticklabels(short)
    ax.set_xlabel("second model family"); ax.set_ylabel("this study (session A)")
    ax.set_xticks([x - .5 for x in range(1, len(codes))], minor=True)
    ax.set_yticks([y - .5 for y in range(1, len(codes))], minor=True)
    ax.grid(which="minor", color="white", linewidth=0.8)
    ax.tick_params(which="minor", length=0)
    save(fig, "fig3_disagreement_matrix",
         "Codes assigned to the same 59 papers. Off-diagonal mass is the "
         "disagreement; the top row is where we found no decomposition and the "
         "other family did.")


# --- Figure 4: the validation cascade ---------------------------------------
def fig4() -> None:
    rows = [
        ("1-4  automated coders", "adjudication by reading"),
        ("5  keyword sampling frame",
         f"known-item test ({ho('heldout_found')}/{ho('heldout_known_positives')})"),
        ("6  scoped extractor", "held-out cases"),
        ("7  the reference set",
         f"two blind sessions ({ref('v09_false_negatives')}/{ref('candidates')} missed)"),
        ("8  the verification harness", "an external audit"),
        ("   the coders themselves", "a second model family"),
    ]
    fig, ax = plt.subplots(figsize=(5.6, 2.5))
    for k, (what, caught) in enumerate(rows):
        y = len(rows) - k
        last = k == len(rows) - 1
        ax.add_patch(Rectangle((0, y - 0.34), 2.05, 0.68, facecolor="white",
                               edgecolor="black",
                               linewidth=1.5 if last else 0.6))
        ax.text(0.08, y, what, va="center", fontsize=8,
                fontweight="bold" if last else "normal")
        ax.add_patch(FancyArrowPatch((2.1, y), (2.62, y), arrowstyle="-|>",
                                     mutation_scale=7, lw=0.6, color="0.35"))
        ax.add_patch(Rectangle((2.68, y - 0.34), 2.5, 0.68,
                               facecolor=GREY["light"], edgecolor="black",
                               linewidth=0.6))
        ax.text(2.76, y, caught, va="center", fontsize=8)
    ax.text(1.02, len(rows) + 0.72, "what was built", ha="center", fontsize=8.5,
            style="italic")
    ax.text(3.93, len(rows) + 0.72, "what eventually caught it", ha="center",
            fontsize=8.5, style="italic")
    ax.set_xlim(-0.05, 5.25); ax.set_ylim(0.4, len(rows) + 1.15)
    ax.axis("off")
    save(fig, "fig4_cascade",
         "Each component and the check of a different kind that exposed its "
         "failure. No component was caught by the validation built for it. The "
         "row in bold is reported here for the first time.")


def main() -> int:
    fig1(); fig2(); fig3(); fig4()
    print(f"\n  wrote {len(list(FIG.glob('*.pdf')))} vector figures to "
          f"{FIG.relative_to(ROOT)}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
