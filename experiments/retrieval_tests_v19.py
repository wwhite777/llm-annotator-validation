"""Re-run BOTH retrieval tests against the v18 §6 AGREED positive set (n=7).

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

Out: results/retrieval_tests_v19.csv
"""
from __future__ import annotations

import csv
import itertools
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auditguard.stamp import stamp  # noqa: E402
from auditguard.net import RetrievalError, get_json  # noqa: E402

OUT = ROOT / "results"
UA = {"User-Agent": "T3-audited-guarantees/retrieval_v12 (mailto:hkbigdream@gmail.com)"}

# The VERIFIED set (v09, first-party read, quote recorded). MCUNet is absent by
# adjudication, not by oversight.
VERIFIED = {
    # v18 §6 AGREED set: two blind coders, full text, kappa 0.803.
    # Five of these seven I had REJECTED at v09 -- ActRecompute, Sublinear,
    # TinyTL, MicroNets and GaLore -- so every recall figure computed against
    # the old four-item denominator is superseded, not adjusted.
    # Sohoni and LoRA are CONTESTED between the coders and are excluded: a
    # denominator should not contain a paper the coders could not agree on.
    # DNNMem is excluded too -- it is not open access and was never read
    # first-party, so it cannot be part of a set derived by full-text coding.
    "ZeRO": "W3129831491",
    "ZeRO-Offload": "W3121562065",
    "ActRecompute": "W4280611847",
    "Sublinear": "W2338908902",
    "TinyTL": "W3098071563",
    "MicroNets": "W3094136258",
    "GaLore": "W4392575839",
}
TERMS_V04 = ("memory footprint", "peak memory", "activation memory", "SRAM")
TERMS_V07 = TERMS_V04 + ("GPU memory", "memory consumption", "memory usage",
                         "model states", "memory breakdown")
ML_CONCEPT = "C119857082"


def get(url: str) -> dict:
    """Fetch, or raise. audit-v02 F003.

    This returned None on failure and every caller treated None as "not found",
    so a network error and a genuine miss were indistinguishable and the
    denominator stayed at seven either way. A recall figure computed over
    unknown outcomes is not a recall figure.

    The policy itself now lives in src/auditguard/net.py. Keeping a private
    copy here is exactly why three sibling scripts still treated an API failure
    as data two weeks after this one stopped: the fix existed in one file and
    nothing carried it to the others (backlog R-12).
    """
    return get_json(url, ua=UA["User-Agent"])


def abstract(rec: dict) -> str:
    """Reconstruct the abstract from EVERY token position.

    audit-v02 F003. The previous version joined each KEY once, ordered by its
    first position, so a word occurring twice appeared once:

        {"memory": [0, 2], "x": [1], "footprint": [3]}
        truth    "memory x memory footprint"
        returned "memory x footprint"

    Any phrase spanning the second occurrence was destroyed, so phrase search
    over these reconstructions MISSED matches that exist in the real abstract.
    Every keyword-recall figure this project produced between v07 and v19 was
    computed this way, and the bias is downward: the low recall that motivates
    the central argument is partly an artefact of this function.
    """
    ab = rec.get("abstract_inverted_index")
    if not ab:
        return ""
    slots: dict[int, str] = {}
    for word, positions in ab.items():
        for pos in positions:
            slots[pos] = word
    if not slots:
        return ""
    return " ".join(slots[i] for i in sorted(slots))


def abstract_buggy(rec: dict) -> str:
    """The PRE-F003 reconstruction, kept so its damage stays measurable.

    Routine F-06: `matches_suppressed_by_f003` and `superseded_keyword_v07_buggy`
    were hand-typed into the summary. A claim about how much a defect cost is
    itself a measurement, and typing it puts the paper's central number outside
    the verification perimeter -- the exact failure this manuscript reports.
    Re-running the defective code is the only way the figure can disagree with
    us, so the defect is preserved here and executed rather than remembered.
    """
    ab = rec.get("abstract_inverted_index")
    if not ab:
        return ""
    return " ".join(sorted(ab, key=lambda w: min(ab[w])))


def citers(wid: str) -> set[str]:
    """Every citing work, or raise on incomplete pagination (F003).

    The previous version returned whatever it had collected when a page failed,
    so a first-page failure produced an empty set indistinguishable from a paper
    with no citers -- which is exactly the observation the study reports.
    """
    out, c, pages = set(), "*", 0
    expected = None
    while c:
        d = get("https://api.openalex.org/works?per-page=200&select=id"
                f"&cursor={urllib.parse.quote(c)}&filter=cites:{wid}")
        meta = d.get("meta") or {}
        if expected is None:
            expected = meta.get("count")
        if not d.get("results"):
            break
        out |= {r["id"].rsplit("/", 1)[-1] for r in d["results"]}
        c = meta.get("next_cursor")
        pages += 1
    if expected is not None and len(out) < expected:
        raise RetrievalError(
            f"incomplete pagination for {wid}: collected {len(out)} of "
            f"{expected} across {pages} page(s). Refusing to report a partial "
            "citer set as a complete one.")
    return out


def main() -> None:
    rows = []
    print("=" * 78)
    print("RETRIEVAL TESTS, recomputed on the VERIFIED positive set (no MCUNet)")
    print("=" * 78)

    # --- test 1: keyword recall -------------------------------------------
    print(f"\n  {'paper':16s}{'v04 terms':>11s}{'v07 terms':>11s}{'OA':>6s}{'ML concept':>12s}")
    k04 = k07 = k07_bug = 0
    for name, wid in VERIFIED.items():
        d = get(f"https://api.openalex.org/works/{wid}"
                "?select=title,open_access,concepts,abstract_inverted_index")
        if not d:
            print(f"  {name:16s} lookup failed"); continue
        hay = ((d.get("title") or "") + " " + abstract(d)).lower()
        hay_bug = ((d.get("title") or "") + " " + abstract_buggy(d)).lower()
        t04 = any(t.lower() in hay for t in TERMS_V04)
        t07 = any(t.lower() in hay for t in TERMS_V07)
        t07_bug = any(t.lower() in hay_bug for t in TERMS_V07)
        oa = bool((d.get("open_access") or {}).get("is_oa"))
        ml = ML_CONCEPT in [c["id"].rsplit("/", 1)[-1] for c in d.get("concepts", [])]
        k04 += t04; k07 += t07; k07_bug += t07_bug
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
    # both directions need every paper's reference list, not only the held-out
    # one's -- see F-02 above
    reach = reach_bug = 0
    print(f"\n  {'held out':16s}reachable from the other three?")
    for held, hid in VERIFIED.items():
        others = [o for o in VERIFIED if o != held]
        # audit-routine F-02. Both clauses used to test the SAME direction:
        #   hid in cited_by[o]        -- cited_by[o] is the set of works citing
        #                                o, so this asks whether HELD cites O
        #   VERIFIED[o] in refs[held] -- refs[held] is what HELD references, so
        #                                this also asks whether HELD cites O
        # Nothing tested whether O cites HELD, so "bidirectional reachability"
        # measured one direction twice and the reported figure is a lower bound
        # on the wrong quantity.
        held_cites = [o for o in others if VERIFIED[o] in refs[held]]
        cites_held = [o for o in others if hid in refs[o]]
        via = sorted(set(held_cites) | set(cites_held))
        ok = bool(via); reach += ok
        reach_bug += bool(held_cites)      # the one-direction figure, recomputed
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
    p = OUT / "retrieval_tests_v19.csv"
    with p.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    stamp(p, config={"positive_set": list(VERIFIED),
                     "excluded": "MCUNet -- rejected by v09 first-party reading",
                     "terms_v04": list(TERMS_V04), "terms_v07": list(TERMS_V07)},
          seed=None, generator=Path(__file__).name)
    print(f"\n  wrote {p.relative_to(ROOT)}")

    # --- the summary the manuscript reads, GENERATED not typed (F-06) -------
    # Every quantity below is computed above in this same run. The file used to
    # be hand-authored while its stamp named this script as its generator, so
    # the eval gate checked a producer that produced nothing.
    summary = [
        ("positive_set_n", n),
        ("keyword_recall_v04", k04),
        ("keyword_recall_v07", k07),
        ("loo_reachability", reach),
        ("loo_unreachable", n - reach),
        ("loo_reachability_one_direction_bug", reach_bug),
        ("union_citers", len(allc)),
        ("citing_two_or_more", len(two)),
        ("citing_three_or_more", len(three)),
        ("superseded_keyword_v07_buggy", k07_bug),
        ("matches_suppressed_by_f003", k07 - k07_bug),
    ]
    sp_ = OUT / "v19_recall_summary.csv"
    with sp_.open("w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["quantity", "value"]); w.writerows(summary)
    stamp(sp_, config={"derived_from": "retrieval_tests_v19.csv, same run",
                       "note": "generated; see F-06"},
          seed=None, generator=Path(__file__).name)
    print(f"  wrote {sp_.relative_to(ROOT)}")
    for q, v in summary:
        print(f"      {q:36s} {v}")


if __name__ == "__main__":
    main()
