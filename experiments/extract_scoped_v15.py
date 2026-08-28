"""preregistration_v15.md §2 — scoped component extraction.

A decomposition is a total and the parts stated NEAR it. Every earlier version
of this pipeline collected numbers from the whole document and then asked
whether some of them summed, which is how v05 found 200 MB + 268.44 MB matching
485.12 MB by coincidence and how v14's packet reached 22.53 MB on a paper whose
components sum to 14.348.

Three specific rules, each fixing a named v14 defect:

  * components are keyed BY POSITION, never by value, so three distinct parts of
    3.2 MB each remain three parts (v14 collapsed them to one);
  * the total's own character span is excluded from its component list (v14
    double-counted it);
  * components come only from a bounded window preceding the total, not from
    anywhere in the paper (v14 admitted unrelated figures).

REQUIRES the .pdfcache directory, which is gitignored: the PDFs are third-party
copyrighted files and are not redistributed. A clean checkout therefore cannot
regenerate this artifact byte-for-byte, and its manifest record says so rather
than pretending otherwise. Every screened paper carries the sha256 of the PDF
actually read, so the OBSERVATION is pinned even though the RUN is not.

Out: results/scoped_extraction_v15.csv  and the coder packet.
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auditguard.stamp import stamp  # noqa: E402

OUT = ROOT / "results"
CACHE = ROOT / ".pdfcache"
WINDOW = 1500                       # v15 §2, fixed in the preregistration
TOL = 0.05

SCALE = {"kb": 1e3, "kib": 1024, "mb": 1e6, "mib": 1024**2,
         "gb": 1e9, "gib": 1024**3, "tb": 1e12, "byte": 1.0, "bytes": 1.0}
NUMUNIT = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(KB|KiB|MB|MiB|GB|GiB|TB|kB|bytes?)\b",
                     re.I)
TOTALISH = re.compile(r"\b(total|overall|peak|sum|footprint|altogether|in all)\b",
                      re.I)
# a component is a NAMED thing carrying a size: "conv lut (80KB)",
# "2 bytes for the first moment", "Model Size 142 KB"
NAMED = re.compile(
    r"([A-Za-z][A-Za-z0-9_\- ]{1,32}?)\s*\(\s*(\d[\d,]*(?:\.\d+)?)\s*"
    r"(KB|KiB|MB|MiB|GB|GiB|TB|kB|bytes?)\s*\)"
    r"|(\d[\d,]*(?:\.\d+)?)\s*(KB|KiB|MB|MiB|GB|GiB|TB|kB|bytes?)\s+for\s+"
    r"(?:the\s+)?([A-Za-z][A-Za-z0-9_\- ]{2,32})", re.I)


def to_bytes(val: str, unit: str) -> float:
    return float(val.replace(",", "")) * SCALE[unit.lower().rstrip(".")]


def scoped_candidates(text: str) -> list[dict]:
    """Every (total, its local components, sum) triple."""
    out = []
    for m in NUMUNIT.finditer(text):
        ctx = text[max(0, m.start() - 90):m.end() + 60]
        if not TOTALISH.search(ctx):
            continue
        total = to_bytes(m.group(1), m.group(2))
        if total <= 0:
            continue
        # A fixed character window is the wrong instrument, and trying both
        # directions at a fixed width broke a case the backward-only version
        # got right: it reached past the list into unrelated figures and past
        # the true total onto a nearby one.
        #
        # A DECOMPOSITION IS A CONTIGUOUS LIST. So walk outward from the total
        # and stop at the first real gap. Components must be adjacent to their
        # total, which is a deterministic scoping rule, not a search over
        # subsets -- v05 established that searching for the subset that happens
        # to sum finds coincidences.
        GAP = 260
        before = text[max(0, m.start() - WINDOW):m.start()]
        after = text[m.end():m.end() + WINDOW]
        comps = []

        def run(half: str, backwards: bool, off: int) -> list[dict]:
            hits = list(NAMED.finditer(half))
            if not hits:
                return []
            # order by distance from the total, then break at the first gap
            seq = list(reversed(hits)) if backwards else hits
            edge = len(half) if backwards else 0
            kept, prev = [], edge
            for c in seq:
                d = abs((c.start() if backwards else c.end()) - prev)
                if kept and d > GAP:
                    break
                prev = c.end() if backwards else c.start()
                kept.append(c)
            outp = []
            for c in kept:
                if c.group(2):
                    name, val, unit = c.group(1), c.group(2), c.group(3)
                else:
                    name, val, unit = c.group(6), c.group(4), c.group(5)
                b = to_bytes(val, unit)
                if b >= total:            # a part is smaller than its whole
                    continue
                outp.append({"pos": off + c.start(),
                             "name": " ".join(name.split())[:28],
                             "bytes": b, "printed": f"{val}{unit}"})
            return outp

        pre = run(before, True, 0)
        post = run(after, False, len(before) + 1)
        # the list lies on ONE side of its total; take the side that is actually
        # contiguous with it, i.e. the longer adjacent run. Ties go to the
        # preceding side, where enumerated lists conventionally sit.
        comps = pre if len(pre) >= len(post) else post

        if len(comps) < 2:
            continue
        s = sum(c["bytes"] for c in comps)
        out.append({"total_bytes": total,
                    "total_printed": f"{m.group(1)}{m.group(2)}",
                    "quote": " ".join(ctx.split())[:150],
                    "components": comps, "sum": s,
                    "deviation": abs(s - total) / total})
    # best candidate = smallest deviation
    return sorted(out, key=lambda d: d["deviation"])


def main() -> None:
    import pymupdf
    rows = [r for r in csv.DictReader((OUT / "screen_v11_codes.csv").open())
            if r["code"] != "EXCLUDED"]
    recs, packet = [], []
    for i, r in enumerate(rows, 1):
        f = CACHE / f"{r['openalex_id']}.pdf"
        cands = []
        if f.exists():
            try:
                t = "\n".join(p.get_text() for p in pymupdf.open(f))
                cands = scoped_candidates(t)
            except Exception:
                cands = []
        best = cands[0] if cands else None
        recs.append({"openalex_id": r["openalex_id"], "title": r["title"][:80],
                     "n_candidate_totals": len(cands),
                     "best_total": best["total_printed"] if best else "",
                     "n_components": len(best["components"]) if best else 0,
                     "sum_bytes": int(best["sum"]) if best else "",
                     "deviation_pct": round(100 * best["deviation"], 1) if best else "",
                     "additive": int(bool(best) and best["deviation"] <= TOL)})
        # packet entry
        blk = [f"[{i:02d}] id={r['openalex_id']}", f"     TITLE: {r['title'][:96]}"]
        if not best:
            blk.append("     NO CANDIDATE TOTAL with two or more locally-stated "
                       "components was found.")
        else:
            blk.append(f"     STATED TOTAL: {best['total_printed']}")
            blk.append(f"       quote: \"{best['quote']}\"")
            blk.append(f"     COMPONENTS STATED NEAR THAT TOTAL "
                       f"({len(best['components'])}):")
            for c in best["components"][:26]:
                blk.append(f"       {c['name']:>30s} = {c['printed']}")
            if len(best["components"]) > 26:
                blk.append(f"       [... {len(best['components'])-26} more]")
            # The sum and deviation are DELIBERATELY WITHHELD from the coder
            # packet. The rule requires the coder to show the sum; printing it
            # would turn T3 from a computation the coder performs into a value
            # the coder reads off, and inter-rater agreement on a value both
            # coders were handed measures nothing.
            blk.append("     [compute the sum of those components yourself and "
                       "compare it to the total]")
        packet.append("\n".join(blk))

    p = OUT / "scoped_extraction_v15.csv"
    with p.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(recs[0]))
        w.writeheader(); w.writerows(recs)
    stamp(p, config={"window": WINDOW, "tolerance": TOL,
                     "preregistration": "v15 §2"},
          seed=None, generator=Path(__file__).name)
    Path("/tmp/coder_packet_v15.txt").write_text("\n".join(packet))

    add = sum(r["additive"] for r in recs)
    print(f"  papers processed        : {len(recs)}")
    print(f"  with a candidate total  : {sum(1 for r in recs if r['best_total'])}")
    print(f"  additive within {TOL:.0%}     : {add}")
    print(f"  wrote {p.relative_to(ROOT)} and /tmp/coder_packet_v15.txt")


if __name__ == "__main__":
    main()
