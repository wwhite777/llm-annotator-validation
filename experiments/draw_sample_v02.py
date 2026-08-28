"""Execute the frozen sampling frame of preregistration_v02.md §2-§4.

This script CHOOSES NOTHING. Every parameter below is copied from the
preregistration, which was committed at a66e447 before this file existed and
before any candidate was known. If the drawn sample is inconvenient, it is still
the sample.

Ordering is by display_name (title) ascending — v02 specified id-ascending, which
is not a valid OpenAlex field, and preregistration_v03.md amends it. Title order
satisfies v02's own stated rationale: arbitrary with respect to quality, venue and
popularity, and exactly reproducible by anyone issuing the same query.

Out: results/sample_v02_frame.csv  — every record considered, with its
                                     inclusion decision and reason
     results/sample_v02_included.csv — the drawn candidates, in draw order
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

OUT = ROOT / "results"
UA = "T3-audited-guarantees/draw_sample (mailto:hkbigdream@gmail.com)"

# --- verbatim from preregistration_v02.md §2 --------------------------------
QUERY = ('"memory footprint" OR "peak memory" OR "SRAM" OR '
         '"activation memory" OR "model size"')
FILTERS = "publication_year:>2019,has_doi:true,is_oa:true"
TARGET_N = 40                      # v02 §2
PER_PAGE = 100


def get(url: str, tries: int = 3) -> dict | None:
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=45) as r:
                return json.loads(r.read().decode())
        except Exception:
            if i == tries - 1:
                return None
            time.sleep(2 * (i + 1))
    return None


def norm_title(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()


def surnames(rec: dict) -> set[str]:
    return {a["author"]["display_name"].split()[-1].lower()
            for a in rec.get("authorships", [])}


def main() -> None:
    print("=" * 78)
    print("DRAW — preregistration_v02.md §2-§4, executed mechanically")
    print("=" * 78)
    print(f"  query    {QUERY}")
    print(f"  filters  {FILTERS}")
    print(f"  order    display_name (title) ASCENDING  [v03 amendment]")
    print(f"  target   first {TARGET_N} records satisfying §3\n")

    considered: list[dict] = []
    included: list[dict] = []
    seen: list[tuple[str, set[str]]] = []
    cursor = "*"

    while len(included) < TARGET_N and cursor:
        url = ("https://api.openalex.org/works?"
               f"per-page={PER_PAGE}&cursor={urllib.parse.quote(cursor)}"
               f"&sort=display_name&filter={urllib.parse.quote(FILTERS)},"
               f"title_and_abstract.search:{urllib.parse.quote(QUERY)}"
               "&select=id,doi,title,publication_year,authorships,"
               "best_oa_location,open_access")
        page = get(url)
        if not page or not page.get("results"):
            break
        cursor = (page.get("meta") or {}).get("next_cursor")

        for rec in page["results"]:
            if len(included) >= TARGET_N:
                break
            wid = (rec.get("id") or "").rsplit("/", 1)[-1]
            title = rec.get("title") or ""
            pdf = ((rec.get("best_oa_location") or {}).get("pdf_url"))
            row = {"openalex_id": wid, "doi": rec.get("doi") or "",
                   "title": title, "year": rec.get("publication_year") or "",
                   "pdf_url": pdf or "", "decision": "", "reason": ""}

            # §3: full text must be retrievable without contacting anyone
            if not pdf:
                row["decision"], row["reason"] = "EXCLUDE", "NO_FULLTEXT"
            else:
                # §4: dedup by bibliographic identity, not by path
                nt, sn = norm_title(title), surnames(rec)
                dup = any(nt == t and (sn & s) for t, s in seen)
                if dup:
                    row["decision"], row["reason"] = "EXCLUDE", "DUPLICATE"
                else:
                    seen.append((nt, sn))
                    row["decision"], row["reason"] = "INCLUDE", "pending fulltext check"
                    included.append(row)
            considered.append(row)
        print(f"  scanned {len(considered):4d} · included {len(included):3d}")

    OUT.mkdir(exist_ok=True)
    frame = OUT / "sample_v02_frame.csv"
    with frame.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(considered[0]))
        w.writeheader(); w.writerows(considered)
    inc = OUT / "sample_v02_included.csv"
    with inc.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(included[0]))
        w.writeheader(); w.writerows(included)

    n_excl = sum(1 for r in considered if r["decision"] == "EXCLUDE")
    print(f"\n  considered {len(considered)} · included {len(included)} · "
          f"excluded {n_excl}")
    for reason in ("NO_FULLTEXT", "DUPLICATE"):
        c = sum(1 for r in considered if r["reason"] == reason)
        print(f"     {reason:<16} {c}")
    print("\n  NOTE: inclusion here is provisional. §3 also requires a "
          "quantitative\n  resource claim IN THE FULL TEXT, which is checked at "
          "screening time.\n  Records failing that are excluded as "
          "NO_RESOURCE_CLAIM and counted.")

    cfg = {"query": QUERY, "filters": FILTERS, "sort": "display_name asc (preregistration v03)",
           "target_n": TARGET_N, "preregistration": "v02 §2-§4 @ a66e447"}
    for p in (frame, inc):
        stamp(p, config=cfg, seed=None, generator=Path(__file__).name)
        print(f"  wrote {p.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
