"""Execute preregistration_v11.md: v10 strata, resized to 40 per stratum, drawn mechanically.

This script CHOOSES NOTHING. Anchors, ordering, per-stratum size and the
exclusion list are all fixed in the preregistration, committed before this file
existed. If a stratum's draw is inconvenient, it is still the draw.

Out: results/strata_v11_drawn.csv
"""
from __future__ import annotations

import csv
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auditguard.stamp import stamp  # noqa: E402
from auditguard.net import get_json, require_rows  # noqa: E402

OUT = ROOT / "results"
UA = "T3-audited-guarantees/draw_strata (mailto:hkbigdream@gmail.com)"

# v10 §2. MCUNet anchors the embedded stratum and is NOT a verified positive --
# v09 rejected it on reading. An anchor is a community's reference point.
ANCHORS = [
    ("hpc-systems", "ZeRO", "W3129831491"),
    ("software-eng", "DNNMem", "W3035078899"),
    ("ml-methods", "Sohoni", "W2941620283"),
    ("embedded", "MCUNet", "W3044604993"),
]
PER_STRATUM = 40                      # v11 §3 (was 12; v10 sized against a 40% loss, measured 58%)
EXCLUDE = {w for _, _, w in ANCHORS} | {
    "W3129831491", "W3035078899", "W2941620283", "W3044604993"}


def get(url: str) -> dict:
    """Fetch, or raise. Routine backlog R-12.

    This returned None on failure and the caller treated None as "no more
    results", so a 429 silently ended the draw. See src/auditguard/net.py for
    why that is worse than the crash it usually produced.
    """
    return get_json(url, ua=UA)


def norm_title(t: str) -> str:
    """v10 §4 — with the escaped-whitespace fix.

    v06's draw admitted two records of one paper because the OpenAlex title
    carried a literal backslash-n; stripping the backslash left the letter 'n'
    standing as a word ("efficient n convolutional"). Escapes are removed BEFORE
    normalisation, not treated as text.
    """
    t = (t or "").replace("\\n", " ").replace("\\t", " ").replace("\\r", " ")
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def surnames(rec: dict) -> set[str]:
    return {a["author"]["display_name"].split()[-1].lower()
            for a in rec.get("authorships", [])}


def main() -> None:
    print("=" * 78)
    print("DRAW — preregistration_v10.md §2-§4, four strata, executed mechanically")
    print("=" * 78)
    rows: list[dict] = []
    seen: list[tuple[str, set[str]]] = []

    for community, anchor, wid in ANCHORS:
        drawn, considered, cursor = [], 0, "*"
        while len(drawn) < PER_STRATUM and cursor:
            url = ("https://api.openalex.org/works?per-page=100&sort=display_name"
                   f"&cursor={urllib.parse.quote(cursor)}"
                   f"&filter=cites:{wid},publication_year:>2018"
                   "&select=id,doi,title,publication_year,authorships,"
                   "best_oa_location")
            page = get(url)
            if not page or not page.get("results"):
                break
            cursor = (page.get("meta") or {}).get("next_cursor")
            for rec in page["results"]:
                if len(drawn) >= PER_STRATUM:
                    break
                considered += 1
                rid = (rec.get("id") or "").rsplit("/", 1)[-1]
                if rid in EXCLUDE:
                    continue
                pdf = (rec.get("best_oa_location") or {}).get("pdf_url")
                if not pdf:
                    continue                       # §4 full text required
                nt, sn = norm_title(rec.get("title")), surnames(rec)
                if any(nt == t and (sn & s) for t, s in seen):
                    continue                       # §4 dedup
                seen.append((nt, sn))
                drawn.append({"stratum": community, "anchor": anchor,
                              "openalex_id": rid, "doi": rec.get("doi") or "",
                              "title": rec.get("title") or "",
                              "year": rec.get("publication_year") or "",
                              "pdf_url": pdf})
        rows += drawn
        print(f"  {community:14s} anchor {anchor:8s} considered {considered:4d} "
              f"-> drawn {len(drawn):2d}")
        if len(drawn) < 6:
            print(f"     UNDER-POWERED (<6): v10 §6 excludes this stratum from "
                  "cross-stratum comparison")

    require_rows(rows, "the stratified draw", "draw_strata_v11.py")
    OUT.mkdir(exist_ok=True)
    p = OUT / "strata_v11_drawn.csv"
    with p.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    stamp(p, config={"anchors": [a for _, a, _ in ANCHORS],
                     "per_stratum": PER_STRATUM, "sort": "display_name asc",
                     "preregistration": "v11 @ f835dcc (v10 §2-§4 unchanged)"},
          seed=None, generator=Path(__file__).name)
    print(f"\n  total drawn {len(rows)}   wrote {p.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
