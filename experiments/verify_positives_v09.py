"""Build a first-party VERIFIED positive set across four communities.

Every earlier failure in this project traces to one absence: no set of papers
known to have the property, against which any instrument could be tested. Four
positives were assembled reactively (two supplied by a referee) and one of those
did not survive checking. This builds the set deliberately.

A paper is a POSITIVE only if its own full text decomposes a resource total into
>= 2 named components. The evidence quote is recorded with every entry. A
candidate that cannot produce such a quote is recorded as REJECTED with its
counts, not silently dropped -- the rejections are as much data as the
acceptances, because they show what the detector does on near-misses.

Candidates are drawn from four communities on purpose. If the disconnection
claim is right, verified positives should cluster by community and barely cite
one another; if it is wrong, this set will show it.

Out: results/verified_positives_v09.csv
"""
from __future__ import annotations

import csv
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auditguard.stamp import stamp  # noqa: E402

OUT = ROOT / "results"
CACHE = ROOT / ".pdfcache"
UA = {"User-Agent": "T3-audited-guarantees/verify_positives (mailto:hkbigdream@gmail.com)"}

# (community, short name, arXiv/OA pdf url)
CANDIDATES = [
    ("hpc-systems", "ZeRO", "https://arxiv.org/pdf/1910.02054"),
    ("hpc-systems", "ZeRO-Offload", "https://arxiv.org/pdf/2101.06840"),
    ("hpc-systems", "Megatron-LM", "https://arxiv.org/pdf/1909.08053"),
    ("hpc-systems", "GPipe", "https://arxiv.org/pdf/1811.06965"),
    ("hpc-systems", "ActRecompute", "https://arxiv.org/pdf/2205.05198"),
    ("ml-methods", "Sohoni-LowMemory", "https://arxiv.org/pdf/1904.10631"),
    ("ml-methods", "Checkmate", "https://arxiv.org/pdf/1910.02653"),
    ("ml-methods", "vDNN", "https://arxiv.org/pdf/1602.08124"),
    ("ml-methods", "MONeT", "https://arxiv.org/pdf/2010.14501"),
    ("ml-methods", "Sublinear", "https://arxiv.org/pdf/1604.06174"),
    ("embedded", "MCUNet", "https://arxiv.org/pdf/2007.10319"),
    ("embedded", "MCUNetV3-256KB", "https://arxiv.org/pdf/2206.15472"),
    ("embedded", "TinyTL", "https://arxiv.org/pdf/2007.11622"),
    ("embedded", "MicroNets", "https://arxiv.org/pdf/2010.11267"),
    ("ml-methods", "LoRA", "https://arxiv.org/pdf/2106.09685"),
    ("ml-methods", "GaLore", "https://arxiv.org/pdf/2403.03507"),
]

# Language in which a paper decomposes a total into named parts. Deliberately
# several distinct idioms, because the whole finding of v07/v08 is that these
# communities do not share one.
DECOMP = re.compile(
    r"[^.]{0,90}(?:"
    r"categorize each component|components? of memory|memory (?:is )?(?:broken|"
    r"decompos|categor|classif|divided|partition)|consists? of (?:the )?"
    r"(?:model|optimizer|gradient|activation|weight)|"
    r"model states?[^.]{0,30}(?:includ|consist|compris)|"
    r"memory (?:footprint|usage|consumption)[^.]{0,40}(?:breakdown|"
    r"broken down|composed|comprises)|"
    r"(?:weight|parameter)s?,\s*(?:gradient|activation)s?,?\s*(?:and\s*)?"
    r"(?:optimizer|activation)"
    r")[^.]{0,110}", re.I)
UNITS = re.compile(r"\d[\d.,]*\s*(?:KB|MB|GB|TB|KiB|MiB|GiB|bytes?)\b", re.I)


def fetch(name: str, url: str) -> bytes | None:
    CACHE.mkdir(exist_ok=True)
    f = CACHE / f"pos_{name}.pdf"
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
    print("VERIFIED POSITIVE SET — first-party, evidence quote required")
    print("=" * 78)
    for community, name, url in CANDIDATES:
        b = fetch(name, url)
        if b is None:
            rows.append({"community": community, "paper": name, "status": "FETCH_FAILED",
                         "n_units": 0, "n_phrases": 0, "evidence": ""})
            print(f"  {name:16s} {community:12s} FETCH FAILED")
            continue
        try:
            t = "\n".join(p.get_text() for p in pymupdf.open(stream=b, filetype="pdf"))
        except Exception:
            t = ""
        hits = DECOMP.findall(t)
        units = len(UNITS.findall(t))
        # A positive needs BOTH: decomposition language AND real byte figures.
        # Language alone is a symbolic decomposition (ActRecompute's s,b,h);
        # figures alone is a paper that reports numbers without parts.
        ok = bool(hits) and units >= 5
        ev = " ".join(hits[0].split())[:150] if hits else ""
        rows.append({"community": community, "paper": name,
                     "status": "POSITIVE" if ok else "REJECTED",
                     "n_units": units, "n_phrases": len(hits), "evidence": ev})
        print(f"  {name:16s} {community:12s} {'POSITIVE' if ok else 'rejected':9s} "
              f"units={units:4d} phrases={len(hits):3d}")
        if ok:
            print(f"        {ev[:96]}")

    pos = [r for r in rows if r["status"] == "POSITIVE"]
    print("\n" + "-" * 78)
    print(f"  VERIFIED POSITIVES: {len(pos)} of {len(CANDIDATES)} candidates")
    from collections import Counter
    for c, n in sorted(Counter(r["community"] for r in pos).items()):
        print(f"     {c:14s} {n}")
    print("-" * 78)

    OUT.mkdir(exist_ok=True)
    p = OUT / "verified_positives_v09.csv"
    with p.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    stamp(p, config={"rule": "decomposition language AND >=5 unit-bound numbers",
                     "n_candidates": len(CANDIDATES)},
          seed=None, generator=Path(__file__).name)
    print(f"\n  wrote {p.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
