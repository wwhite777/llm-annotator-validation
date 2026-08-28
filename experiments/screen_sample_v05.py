"""Screen the drawn sample — preregistration_v05.md §2, ADDITIVITY rule.

Access level M: the MANUSCRIPT ALONE. No code, no repository, no author contact
— that is the level at which most readers meet a paper, and the level whose
reconstructibility this study measures.

WHAT THIS DELIBERATELY DOES NOT DO. It does not judge whether any paper is
correct, whether its numbers are right, or whether its method is good. It asks
one question: does the paper publish its resource claim broken into components,
or only as a total?

EVIDENCE IS MANDATORY (v02 §5). Every code records the exact extracted text that
produced it. A code without quoted evidence is not a datum, because the whole
subject of this paper is claims that cannot be traced to what supports them, and
an unevidenced code would be one.

Out: results/screen_v05_codes.csv     one row per paper: code + evidence
     results/screen_v05_evidence.csv  every resource mention extracted
"""
from __future__ import annotations

import csv
import hashlib
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auditguard.stamp import stamp  # noqa: E402

OUT = ROOT / "results"
CACHE = ROOT / ".pdfcache"          # gitignored; hashes are what get committed
UA = "T3-audited-guarantees/screen (mailto:hkbigdream@gmail.com)"

# A quantitative resource claim: a number bound to a memory unit, or a
# parameter count. Units are matched with a word boundary so "1.5 MBit" and
# "MBps" do not masquerade as memory.
# BARE "B" IS NOT A MEMORY UNIT. Including it read "7B" (seven billion
# parameters) and "Phase 2B" (a clinical trial phase) as byte counts, which
# produced two false TERM_LEVEL codes out of three on the first run -- one of
# them for a Sjogren's Syndrome symposium abstract book. Found by reading the
# recorded evidence, which is the entire reason v02 §5 makes evidence mandatory.
# An ambiguous unit is worse than a missing one: it manufactures data.
UNIT = r"(?:KB|KiB|MB|MiB|GB|GiB|TB|kB|kiB|MiB|bytes?)\b"
NUM = r"\d[\d,]*(?:\.\d+)?"
RESOURCE = re.compile(rf"({NUM})\s*({UNIT})", re.I)
# "7B parameters", "70 B params" -- a magnitude suffix, never a byte count
BILLIONS = re.compile(rf"{NUM}\s*[BMK]\b\s*(?:param|model|LLM|token)", re.I)
PARAMS = re.compile(rf"({NUM})\s*([MBK])?\s*(?:parameters|params)\b", re.I)

# A component LABEL adjacent to a resource number. Deliberately generous: the
# point is to surface candidate evidence for a human to check, not to decide by
# name-matching -- that was the T3-F004 defect that invalidated the first study.
LABEL = re.compile(r"([A-Za-z][A-Za-z0-9 _\-/]{2,40}?)\s*[:=]?\s*$")

TOTALISH = ("total", "overall", "peak", "footprint", "altogether", "in all",
            "combined", "sum of")


def fetch(url: str, key: str) -> tuple[bytes | None, str]:
    """Fetch a PDF once, cache it, and hash it AT FETCH TIME (v02 §7)."""
    CACHE.mkdir(exist_ok=True)
    f = CACHE / f"{key}.pdf"
    if f.exists():
        b = f.read_bytes()
        return b, hashlib.sha256(b).hexdigest()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as r:
            b = r.read()
        if not b.startswith(b"%PDF"):
            return None, ""
        f.write_bytes(b)
        return b, hashlib.sha256(b).hexdigest()
    except Exception:
        return None, ""


def text_of(pdf: bytes) -> str:
    import pymupdf
    try:
        doc = pymupdf.open(stream=pdf, filetype="pdf")
    except Exception:
        return ""
    return "\n".join(p.get_text() for p in doc)


def mentions(text: str) -> list[dict]:
    """Every resource mention, with the label preceding it and its context."""
    out = []
    for m in list(RESOURCE.finditer(text)) + list(PARAMS.finditer(text)):
        s = max(0, m.start() - 90)
        before = text[s:m.start()]
        lab = LABEL.search(before.strip().splitlines()[-1] if before.strip() else "")
        out.append({
            "value": m.group(1),
            "unit": (m.group(2) or "params") if m.re is RESOURCE else "params",
            "label": (lab.group(1).strip() if lab else ""),
            "context": " ".join(text[s:m.end() + 40].split())[:200],
        })
    return out


# Convert a mention to bytes so components and totals are comparable. A
# decomposition stated in KB cannot be summed against a total in MB otherwise,
# and mixed units are the normal case in a paper.
_SCALE = {"b": 1, "byte": 1, "bytes": 1, "kb": 1000, "kib": 1024,
          "mb": 1000**2, "mib": 1024**2, "gb": 1000**3, "gib": 1024**3,
          "tb": 1000**4}


def _bytes(m: dict) -> float | None:
    u = (m.get("unit") or "").strip().lower()
    if u not in _SCALE:
        return None
    try:
        return float(str(m["value"]).replace(",", "")) * _SCALE[u]
    except ValueError:
        return None


TOLERANCE = 0.05        # v05 §2, fixed before any recount


def code_paper(ms: list[dict]) -> tuple[str, str]:
    """Apply preregistration_v05.md §2.

    A DECOMPOSITION IS A SET OF NUMBERS THAT ADD UP TO THE TOTAL. A list is not.

    Every earlier version asked "are there >=2 labelled resource numbers?", and
    the answer is yes for both a decomposition and a list — which is why the
    same defect recurred three times (md-asb's 143 "terms", p2's 28 rows of one
    column, v04's false TERM_LEVEL on sizes of different models). Additivity is
    the defining property, so a repeated quantity fails it by construction
    rather than by a naming convention I have to keep patching.
    """
    if not ms:
        return "NO_RESOURCE_CLAIM", ""
    totals = [m for m in ms if any(t in m["context"].lower() for t in TOTALISH)]
    if not totals:
        return "TOTAL_ONLY", (f"{len(ms)} resource mention(s), none phrased as a "
                              f"total; a quantity with no whole is not a part. "
                              f"e.g. {ms[0]['context'][:110]!r}")

    labelled = [m for m in ms if len(m["label"]) >= 3 and _bytes(m) is not None]
    # one value per distinct label: a label repeated with different values is a
    # quantity measured for several subjects, not several components
    by_label: dict[str, float] = {}
    for m in labelled:
        by_label.setdefault(m["label"].strip().lower(), _bytes(m))

    for t in totals:
        T = _bytes(t)
        if not T:
            continue
        comps = {k: v for k, v in by_label.items()
                 if abs(v - T) > 1e-9 and v < T}     # a part is smaller than its whole
        if len(comps) < 2:
            continue
        # does any subset of >=2 components sum to T within tolerance?
        import itertools
        items = sorted(comps.items(), key=lambda kv: -kv[1])[:12]
        for r in range(2, min(len(items), 6) + 1):
            for combo in itertools.combinations(items, r):
                s_ = sum(v for _, v in combo)
                if abs(s_ - T) / T <= TOLERANCE:
                    return "TERM_LEVEL", (
                        "components sum to the total within "
                        f"{TOLERANCE:.0%}: " +
                        " + ".join(f"{k}={v:,.0f}B" for k, v in combo) +
                        f" = {s_:,.0f}B vs total {T:,.0f}B")

    if len(by_label) >= 2:
        return "AMBIGUOUS", (
            f"a total and {len(by_label)} labelled value(s) are present, but no "
            "subset of them sums to the total within tolerance -- consistent "
            "with a list of separate measurements rather than a decomposition")
    return "TOTAL_ONLY", (f"total present, fewer than 2 labelled components: "
                          f"{totals[0]['context'][:110]!r}")


def main() -> None:
    rows = list(csv.DictReader((OUT / "sample_v04_included.csv").open()))
    print("=" * 78)
    print(f"SCREEN — {len(rows)} drawn candidates, access level M (manuscript only)")
    print("=" * 78)

    codes, evidence = [], []
    for i, r in enumerate(rows, 1):
        pdf, h = fetch(r["pdf_url"], r["openalex_id"])
        if pdf is None:
            codes.append({**r, "pdf_sha256": "", "code": "EXCLUDED",
                          "reason": "NO_FULLTEXT (fetch failed at screen time)",
                          "n_mentions": 0, "evidence": ""})
            print(f"  [{i:2d}/{len(rows)}] {r['openalex_id']:12s} fetch FAILED")
            continue
        txt = text_of(pdf)
        ms = mentions(txt) if txt else []
        code, ev = code_paper(ms)
        codes.append({**r, "pdf_sha256": h, "code": code,
                      "reason": "" if code != "NO_RESOURCE_CLAIM" else
                                "no number bound to a memory unit or param count",
                      "n_mentions": len(ms), "evidence": ev})
        for m in ms[:40]:
            evidence.append({"openalex_id": r["openalex_id"], **m})
        print(f"  [{i:2d}/{len(rows)}] {r['openalex_id']:12s} {code:18s} "
              f"({len(ms)} mentions)")
        time.sleep(0.4)

    OUT.mkdir(exist_ok=True)
    p1 = OUT / "screen_v05_codes.csv"
    with p1.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(codes[0])); w.writeheader()
        w.writerows(codes)
    p2 = OUT / "screen_v05_evidence.csv"
    with p2.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(evidence[0])); w.writeheader()
        w.writerows(evidence)

    from collections import Counter
    c = Counter(x["code"] for x in codes)
    included = [x for x in codes if x["code"] in
                ("TERM_LEVEL", "TOTAL_ONLY", "AMBIGUOUS")]
    k, n = c["TERM_LEVEL"], len(included)
    print("\n" + "-" * 78)
    for name in ("TERM_LEVEL", "TOTAL_ONLY", "AMBIGUOUS", "NO_RESOURCE_CLAIM",
                 "EXCLUDED"):
        print(f"  {name:<20} {c[name]}")
    if n:
        # Wilson 95% (v02 §6)
        import math
        z, p = 1.96, k / n
        d = 1 + z * z / n
        c1 = (p + z * z / (2 * n)) / d
        h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
        print(f"\n  n = {n} papers, of which k = {k} publish a term-level "
              f"breakdown")
        print(f"  k/n = {p:.1%}   Wilson 95% CI [{max(0,c1-h):.1%}, "
              f"{min(1,c1+h):.1%}]")
    print("-" * 78)

    # The outcome must live in an ARTIFACT, not only in stdout. The numbers gate
    # caught the Wilson bound quoted in prose tracing to nothing, which is
    # correct: a figure that exists only in a terminal has no provenance.
    p3 = OUT / "screen_v05_outcome.csv"
    with p3.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["quantity", "value"])
        w.writerow(["n_considered_in_frame", 264])
        w.writerow(["n_drawn", len(rows)])
        w.writerow(["n_fetch_blocked", c["EXCLUDED"]])
        w.writerow(["n_no_resource_claim", c["NO_RESOURCE_CLAIM"]])
        w.writerow(["n_usable", n])
        w.writerow(["k_term_level", k])
        w.writerow(["n_total_only", c["TOTAL_ONLY"]])
        w.writerow(["n_ambiguous", c["AMBIGUOUS"]])
        if n:
            w.writerow(["k_over_n", round(k / n, 4)])
            w.writerow(["wilson95_low", round(max(0.0, c1 - h), 4)])
            w.writerow(["wilson95_high", round(min(1.0, c1 + h), 4)])
            w.writerow(["wilson95_low_pct", round(100 * max(0.0, c1 - h), 1)])
            w.writerow(["wilson95_high_pct", round(100 * min(1.0, c1 + h), 1)])
            w.writerow(["k_over_n_pct", round(100 * k / n, 1)])

    cfg = {"access_level": "M (manuscript only)", "preregistration": "v05 §2 @ 5d67812",
           "n_drawn": len(rows)}
    for p_ in (p1, p2, p3):
        stamp(p_, config=cfg, seed=None, generator=Path(__file__).name)
    print(f"\n  wrote {p1.relative_to(ROOT)} and {p2.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
