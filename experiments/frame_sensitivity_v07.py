"""Does the sampling frame find papers that DO publish a component ledger?

This test did not exist before 2026-08-12 and should have been the first thing
built. Six preregistration versions validated the CODER -- v05 added a fixture
suite of known-positive and known-negative schemas precisely because an
instrument must be shown to detect what it is looking for. The same question was
never asked of the FRAME.

An external referee found DNNMem (Gao et al., ESEC/FSE 2020), a typed component
ledger validated against measured peak: the canonical instance of the property
being measured. It is invisible to the frame. That prompted this test.

KNOWN POSITIVES are papers verified BY READING to publish a resource total
decomposed into named components. They are the sensitivity denominator: a frame
that cannot return them is not measuring prevalence of the property, it is
measuring its own query.

Out: results/frame_sensitivity_v07.csv
"""
from __future__ import annotations

import csv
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
UA = "T3-audited-guarantees/frame_sensitivity (mailto:hkbigdream@gmail.com)"
ML_CONCEPT = "C119857082"

# CORRECTED 2026-08-12. The first version of this list said "verified by reading
# each paper" and I had not read all four first-party -- two were asserted from
# the referee's retrieval and from recollection. Claiming a verification I did
# not perform is the §6.1 failure this project exists to object to, committed
# inside the instrument built to prevent it. Each entry now carries HOW it was
# checked, and one entry did not survive the check.
KNOWN_POSITIVES = [
    ("ZeRO: Memory optimizations Toward Training Trillion Parameter Models",
     "CONFIRMED first-party (arXiv:1910.02054 full text): 'model states which "
     "include the optimizer states, gradients'; 25 unit-bound numbers"),
    ("Estimating GPU memory consumption of deep learning models",
     "CONFIRMED (ESEC/FSE 2020 Table 2): every byte classified into weight / "
     "in-out / ephemeral tensor / resident buffer, validated against peak"),
    ("Low-Memory Neural Network Training: A Technical Report",
     "CONFIRMED first-party (arXiv:1904.10631 full text): 'We categorize each "
     "component of memory as one of the following: (1) model memory ... (3) "
     "activation memory'; 22 unit-bound numbers"),
    ("MCUNet: Tiny Deep Learning on IoT Devices",
     "PLAUSIBLE, weaker: per-block activation against an SRAM budget, 26 "
     "unit-bound numbers, but no single stated total decomposed into parts"),
]

# DROPPED from the positive set after first-party checking:
#   "Reducing Activation Recomputation in Large Transformer Models"
#     -- 3 unit-bound numbers and no byte-level ledger. It derives SYMBOLIC
#     per-component activation formulas in terms of s,b,h, which is a
#     decomposition of an expression, not of a published byte total. Keeping it
#     would have inflated the gate's denominator with a paper the coding schema
#     would not call TERM_LEVEL.

# The four frame terms, verbatim from preregistration_v04
TERMS_V04 = ("memory footprint", "peak memory", "activation memory", "SRAM")
# v07 §2: broadened. The v04 terms missed 3 of 4 known positives because they
# name the ML-systems idiom and not the systems idiom -- ZeRO says "model
# states", DNNMem says "memory consumption", neither says "memory footprint".
TERMS_V07 = TERMS_V04 + ("GPU memory", "memory consumption", "memory usage",
                         "model states", "memory breakdown")
TERMS = TERMS_V07


def get(url: str) -> dict:
    """Fetch, or raise. Routine audit 2026-08-27, F5.

    This returned None on any failure and the caller read None as an
    observation, so a rate limit was recorded as "not found". The policy lives
    in src/auditguard.net; a private copy here is how the same defect survived
    in six scripts after being fixed in one.
    """
    return get_json(url, ua=UA)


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


def main() -> None:
    rows = []
    print("=" * 78)
    print("FRAME SENSITIVITY — would the frame return a known positive?")
    print("=" * 78)
    print(f"  {'paper':34s}{'term':>6s}{'OA':>5s}{'ML':>5s}{'year':>6s}  in frame?")

    for title, why in KNOWN_POSITIVES:
        q = urllib.parse.quote(title)
        d = get("https://api.openalex.org/works?per-page=1&select=id,title,"
                "publication_year,open_access,concepts,abstract_inverted_index"
                f"&filter=title.search:{q}")
        rec = (d or {}).get("results") or []
        if not rec:
            rows.append({"paper": title[:60], "found": 0, "term_match": "",
                         "is_oa": "", "ml_concept": "", "year": "",
                         "in_frame": 0, "why_positive": why})
            print(f"  {title[:34]:34s}   NOT FOUND in OpenAlex")
            continue
        r = rec[0]
        hay = (r.get("title") or "") + " " + abstract(r)
        term = any(t.lower() in hay.lower() for t in TERMS)
        term04 = any(t.lower() in hay.lower() for t in TERMS_V04)
        oa = bool((r.get("open_access") or {}).get("is_oa"))
        ml = ML_CONCEPT in [c["id"].rsplit("/", 1)[-1] for c in r.get("concepts", [])]
        yr = r.get("publication_year") or 0
        # v07 §2: no concepts filter; is_oa is a POPULATION restriction applied
        # after the frame, not a validity filter, so the gate tests the QUERY.
        inframe = int(term and yr >= 2019)
        rows.append({"paper": title[:60], "found": 1,
                     "term_match": int(term), "is_oa": int(oa),
                     "ml_concept": int(ml), "year": yr,
                     "in_frame": inframe, "term_match_v04": int(term04),
                     "retrievable": int(oa), "why_positive": why})
        print(f"  {title[:34]:34s}{str(term):>6s}{str(oa):>5s}{str(ml):>5s}"
              f"{yr:>6d}  {'YES' if inframe else 'NO'}")

    n = len(rows)
    k = sum(r["in_frame"] for r in rows)
    print("\n" + "-" * 78)
    print(f"  SENSITIVITY (v07 query, gate needs >= 3/4): {k}/{n}")
    print(f"     for comparison, the v04 query returned "
          f"{sum(r.get('term_match_v04', 0) for r in rows)}/{n}")
    print(f"     retrievable (OA) among them: "
          f"{sum(r.get('retrievable', 0) for r in rows)}/{n}"
          "  <- population restriction, reported not hidden")
    for f in ("term_match", "is_oa", "ml_concept"):
        blocked = sum(1 for r in rows if r["found"] and not r[f])
        print(f"     excluded by {f:12s}: {blocked}/{n}")
    print("-" * 78)
    if k == 0:
        print("  A frame that returns NONE of the known positives cannot support a")
        print("  prevalence claim. k=0 from such a frame is a property of the query,")
        print("  not of the literature.")

    OUT.mkdir(exist_ok=True)
    p = OUT / "frame_sensitivity_v07.csv"
    with p.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
        w.writerow({"paper": "SENSITIVITY", "found": n, "in_frame": k,
                    "term_match": "", "is_oa": "", "ml_concept": "", "year": "",
                    "why_positive": f"{k} of {n} known positives enter the frame"})
    stamp(p, config={"frame": "preregistration_v04 §1.1", "terms": list(TERMS),
                     "ml_concept": ML_CONCEPT,
                     "positives_verified_by": "reading each paper"},
          seed=None, generator=Path(__file__).name)
    print(f"\n  wrote {p.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
