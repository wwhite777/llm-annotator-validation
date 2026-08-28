"""Re-run BOTH retrieval tests against the VERIFIED positive set.

An external referee found that this project used two different sets of four
"known positives" and never reconciled them:

    v07/v08 retrieval tests   ZeRO, DNNMem, Sohoni, MCUNet
    v09 verified-by-reading   ZeRO, ZeRO-Offload, DNNMem, Sohoni

MCUNet appears in the first and was REJECTED by the second on first-party
reading (27 tables, none with three memory rows). It is also one of the two
papers the keyword query FOUND, so the published "2 of 4" recall counted a
non-positive. Every retrieval number in the manuscript is therefore computed
against a denominator containing a paper that does not have the property.

This recomputes both tests on the verified set only. MCUNet remains a community
ANCHOR for the v10/v11 strata -- a community's reference point is not a claim
that the paper has the property -- and that distinction is now explicit in one
place instead of implicit in two.

Out: results/retrieval_tests_v12.csv
"""
from __future__ import annotations

import csv
import itertools
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auditguard.stamp import stamp  # noqa: E402
from auditguard.net import get_json  # noqa: E402

OUT = ROOT / "results"
UA = {"User-Agent": "T3-audited-guarantees/retrieval_v12 (mailto:hkbigdream@gmail.com)"}

# The VERIFIED set (v09, first-party read, quote recorded). MCUNet is absent by
# adjudication, not by oversight.
VERIFIED = {
    "ZeRO": "W3129831491",
    "ZeRO-Offload": "W3121562065",
    "DNNMem": "W3035078899",
    "Sohoni": "W2941620283",
}
TERMS_V04 = ("memory footprint", "peak memory", "activation memory", "SRAM")
TERMS_V07 = TERMS_V04 + ("GPU memory", "memory consumption", "memory usage",
                         "model states", "memory breakdown")
ML_CONCEPT = "C119857082"


def get(url: str) -> dict:
    """Fetch, or raise. Routine audit 2026-08-27, F5.

    This returned None on any failure and the caller read None as an
    observation, so a rate limit was recorded as "not found". The policy lives
    in src/auditguard.net; a private copy here is how the same defect survived
    in six scripts after being fixed in one.
    """
    return get_json(url, ua=UA["User-Agent"])


def abstract(rec: dict) -> str:
    ab = rec.get("abstract_inverted_index") or {}
    return " ".join(sorted(ab, key=lambda k: ab[k][0])) if ab else ""


def citers(wid: str) -> set[str]:
    out, c = set(), "*"
    while c:
        d = get("https://api.openalex.org/works?per-page=200&select=id"
                f"&cursor={urllib.parse.quote(c)}&filter=cites:{wid}")
        if not d or not d.get("results"):
            break
        out |= {r["id"].rsplit("/", 1)[-1] for r in d["results"]}
        c = (d.get("meta") or {}).get("next_cursor")
    return out


def main() -> None:
    rows = []
    print("=" * 78)
    print("RETRIEVAL TESTS, recomputed on the VERIFIED positive set (no MCUNet)")
    print("=" * 78)

    # --- test 1: keyword recall -------------------------------------------
    print(f"\n  {'paper':16s}{'v04 terms':>11s}{'v07 terms':>11s}{'OA':>6s}{'ML concept':>12s}")
    k04 = k07 = 0
    for name, wid in VERIFIED.items():
        d = get(f"https://api.openalex.org/works/{wid}"
                "?select=title,open_access,concepts,abstract_inverted_index")
        if not d:
            print(f"  {name:16s} lookup failed"); continue
        hay = ((d.get("title") or "") + " " + abstract(d)).lower()
        t04 = any(t.lower() in hay for t in TERMS_V04)
        t07 = any(t.lower() in hay for t in TERMS_V07)
        oa = bool((d.get("open_access") or {}).get("is_oa"))
        ml = ML_CONCEPT in [c["id"].rsplit("/", 1)[-1] for c in d.get("concepts", [])]
        k04 += t04; k07 += t07
        print(f"  {name:16s}{str(t04):>11s}{str(t07):>11s}{str(oa):>6s}{str(ml):>12s}")
        rows.append({"test": "keyword", "paper": name, "v04_terms": int(t04),
                     "v07_terms": int(t07), "is_oa": int(oa), "ml_concept": int(ml),
                     "reachable_loo": "", "note": ""})
    n = len(VERIFIED)
    print(f"\n  KEYWORD RECALL  v04 terms {k04}/{n}   v07 terms {k07}/{n}")
    print(f"  (the manuscript reported 2/4 for v07 terms; that count included")
    print(f"   MCUNet, which v09 rejected on reading)")

    # --- test 2: leave-one-out citation reachability -----------------------
    cited_by = {n_: citers(w) for n_, w in VERIFIED.items()}
    refs = {}
    for n_, w in VERIFIED.items():
        d = get(f"https://api.openalex.org/works/{w}?select=referenced_works")
        refs[n_] = {x.rsplit("/", 1)[-1] for x in (d or {}).get("referenced_works", [])}
    reach = 0
    print(f"\n  {'held out':16s}reachable from the other three?")
    for held, hid in VERIFIED.items():
        others = [o for o in VERIFIED if o != held]
        via = [o for o in others if hid in cited_by[o] or VERIFIED[o] in refs[held]]
        ok = bool(via); reach += ok
        print(f"  {held:16s}{'YES via ' + ', '.join(via) if ok else 'NO'}")
        rows.append({"test": "loo", "paper": held, "v04_terms": "", "v07_terms": "",
                     "is_oa": "", "ml_concept": "", "reachable_loo": int(ok),
                     "note": ", ".join(via)})
    print(f"\n  LOO REACHABILITY  {reach}/{n}")

    # --- test 3: shared audience -------------------------------------------
    allc = set().union(*cited_by.values())
    two = [w for w in allc if sum(w in cited_by[n_] for n_ in VERIFIED) >= 2]
    three = [w for w in allc if sum(w in cited_by[n_] for n_ in VERIFIED) >= 3]
    print(f"\n  SHARED AUDIENCE  union {len(allc):,} · citing>=2 {len(two)} · "
          f"citing>=3 {len(three)}")
    for a, b in itertools.combinations(VERIFIED, 2):
        rows.append({"test": "pairwise", "paper": f"{a} & {b}", "v04_terms": "",
                     "v07_terms": "", "is_oa": "", "ml_concept": "",
                     "reachable_loo": len(cited_by[a] & cited_by[b]), "note": ""})
    rows.append({"test": "summary", "paper": "SUMMARY", "v04_terms": k04,
                 "v07_terms": k07, "is_oa": "", "ml_concept": "",
                 "reachable_loo": reach,
                 "note": f"union={len(allc)} two={len(two)} three={len(three)} n={n}"})

    OUT.mkdir(exist_ok=True)
    p = OUT / "retrieval_tests_v12.csv"
    with p.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    stamp(p, config={"positive_set": list(VERIFIED),
                     "excluded": "MCUNet -- rejected by v09 first-party reading",
                     "terms_v04": list(TERMS_V04), "terms_v07": list(TERMS_V07)},
          seed=None, generator=Path(__file__).name)
    print(f"\n  wrote {p.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
