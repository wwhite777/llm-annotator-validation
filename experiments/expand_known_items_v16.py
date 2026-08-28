"""preregistration_v16.md — the extractor proposes, reading disposes.

The candidate list is fixed in v16 §3 and is not extended here. Each candidate is
fetched, run through the v15 scoped extractor, and its proposal recorded with the
quote and the arithmetic so that acceptance can be decided by reading rather than
by trusting the tool that was calibrated on two of the existing known items.

Out: results/known_items_v16.csv  — every candidate, its proposal, its evidence
"""
from __future__ import annotations

import csv
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments"))
from auditguard.stamp import stamp                     # noqa: E402
from extract_scoped_v15 import scoped_candidates, TOL  # noqa: E402

OUT = ROOT / "results"
CACHE = ROOT / ".pdfcache"
UA = {"User-Agent": "T3/known-items (mailto:hkbigdream@gmail.com)"}

# v16 §3, fixed before any fetch
CANDIDATES = [
    ("hpc", "Megatron-LM", "https://arxiv.org/pdf/1909.08053"),
    ("hpc", "GPipe", "https://arxiv.org/pdf/1811.06965"),
    ("hpc", "PipeDream", "https://arxiv.org/pdf/1806.03377"),
    ("hpc", "Alpa", "https://arxiv.org/pdf/2201.12023"),
    ("hpc", "ZeRO-Infinity", "https://arxiv.org/pdf/2104.07857"),
    ("hpc", "MixedPrecision", "https://arxiv.org/pdf/1710.03740"),
    ("ml", "LoRA", "https://arxiv.org/pdf/2106.09685"),
    ("ml", "QLoRA", "https://arxiv.org/pdf/2305.14314"),
    ("ml", "GaLore", "https://arxiv.org/pdf/2403.03507"),
    ("ml", "AdaLoRA", "https://arxiv.org/pdf/2303.10512"),
    ("ml", "FlashAttention", "https://arxiv.org/pdf/2205.14135"),
    ("ml", "FlashAttention2", "https://arxiv.org/pdf/2307.08691"),
    ("ml", "8bitOptimizers", "https://arxiv.org/pdf/2110.02861"),
    ("ml", "Capuchin-like-SwapAdvisor", "https://arxiv.org/pdf/1908.05019"),
    ("ml", "SuperNeurons", "https://arxiv.org/pdf/1801.04380"),
    ("ml", "Checkmate", "https://arxiv.org/pdf/1910.02653"),
    ("ml", "MONeT", "https://arxiv.org/pdf/2010.14501"),
    ("ml", "vDNN", "https://arxiv.org/pdf/1602.08124"),
    ("emb", "MCUNetV2", "https://arxiv.org/pdf/2110.15352"),
    ("emb", "POET", "https://arxiv.org/pdf/2207.07697"),
    ("emb", "Melon-like-Sage", "https://arxiv.org/pdf/2212.01386"),
    ("emb", "TinyTL", "https://arxiv.org/pdf/2007.11622"),
    ("emb", "MicroNets", "https://arxiv.org/pdf/2010.11267"),
    ("se", "DNNPerf-GPU-memory", "https://arxiv.org/pdf/2308.05264"),
]


def fetch(name: str, url: str) -> bytes | None:
    CACHE.mkdir(exist_ok=True)
    f = CACHE / f"ki_{name}.pdf"
    if f.exists():
        return f.read_bytes()
    try:
        b = urllib.request.urlopen(
            urllib.request.Request(url, headers=UA), timeout=90).read()
    except Exception:
        return None
    if not b.startswith(b"%PDF"):
        return None
    f.write_bytes(b)
    return b


def main() -> None:
    import pymupdf
    rows = []
    print("=" * 78)
    print(f"KNOWN-ITEM EXPANSION — {len(CANDIDATES)} candidates fixed in v16 §3")
    print("=" * 78)
    for community, name, url in CANDIDATES:
        b = fetch(name, url)
        if b is None:
            rows.append({"community": community, "paper": name,
                         "status": "FETCH_FAILED", "total": "", "n_components": 0,
                         "sum_mb": "", "deviation_pct": "", "quote": "",
                         "components": ""})
            print(f"  {name:26s} {community:4s} FETCH FAILED")
            continue
        try:
            t = "\n".join(p.get_text() for p in pymupdf.open(stream=b, filetype="pdf"))
        except Exception:
            t = ""
        cands = scoped_candidates(t) if t else []
        best = cands[0] if cands else None
        if best and best["deviation"] <= TOL:
            comp = " · ".join(f"{c['name']}={c['printed']}"
                              for c in best["components"][:6])
            rows.append({"community": community, "paper": name,
                         "status": "PROPOSED", "total": best["total_printed"],
                         "n_components": len(best["components"]),
                         "sum_mb": round(best["sum"] / 1e6, 4),
                         "deviation_pct": round(100 * best["deviation"], 1),
                         "quote": best["quote"][:140], "components": comp[:200]})
            print(f"  {name:26s} {community:4s} PROPOSED  total={best['total_printed']:>9s} "
                  f"comps={len(best['components']):>3d} dev={100*best['deviation']:.1f}%")
            print(f"      quote: {best['quote'][:96]}")
        else:
            d = f"{100*best['deviation']:.0f}%" if best else "-"
            rows.append({"community": community, "paper": name, "status": "no proposal",
                         "total": best["total_printed"] if best else "",
                         "n_components": len(best["components"]) if best else 0,
                         "sum_mb": "", "deviation_pct": d if best else "",
                         "quote": "", "components": ""})
            print(f"  {name:26s} {community:4s} no proposal (best deviation {d})")

    p = OUT / "known_items_v16.csv"
    with p.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    stamp(p, config={"n_candidates": len(CANDIDATES), "tolerance": TOL,
                     "preregistration": "v16 §2-§3",
                     "note": "PROPOSED is not ACCEPTED; acceptance requires reading"},
          seed=None, generator=Path(__file__).name)
    n_prop = sum(1 for r in rows if r["status"] == "PROPOSED")
    n_fail = sum(1 for r in rows if r["status"] == "FETCH_FAILED")
    print(f"\n  fetched {len(rows)-n_fail}/{len(rows)} · proposals {n_prop}")
    print(f"  every proposal must now be VERIFIED BY READING (v16 §2)")
    print(f"  wrote {p.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
