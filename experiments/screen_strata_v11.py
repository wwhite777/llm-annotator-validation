"""Screen the v10 strata — preregistration_v10.md §4 (v06 §2 coding rule).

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

Out: results/screen_v11_codes.csv     one row per paper: code + evidence
     results/screen_v11_evidence.csv  every resource mention extracted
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


def tables_of(pdf: bytes) -> list[list[list]]:
    """Every extracted table. v06 §2: the PAPER supplies the component set.

    v05 let the coder pick which numbers formed a decomposition, and searching
    subsets for one that summed found a coincidence on unrelated model sizes.
    A table is a grouping the AUTHOR made, so using it removes the choice --
    and with the choice goes the multiple-comparisons problem.
    """
    import pymupdf
    out = []
    try:
        doc = pymupdf.open(stream=pdf, filetype="pdf")
    except Exception:
        return out
    for page in doc:
        try:
            for tb in page.find_tables().tables:
                rows = tb.extract()
                if rows and len(rows) >= 3:
                    out.append(rows)
        except Exception:
            continue
    return out


def _cell_bytes(cell) -> float | None:
    """A unit-bound resource number in a table cell, in bytes."""
    if not cell:
        return None
    m = RESOURCE.search(str(cell))
    if not m:
        return None
    return _bytes({"value": m.group(1), "unit": m.group(2)})


TOTAL_ROW = ("total", "overall", "sum", "peak", "all", "combined")


def code_from_tables(tabs: list[list[list]]) -> tuple[str, str] | None:
    """v06 §2. One test per table, ALL rows, no subset selection."""
    best_ambiguous = None
    for rows in tabs:
        # a row contributes if any cell holds a unit-bound resource number
        vals, labels = [], []
        for r in rows:
            got = next((v for v in (_cell_bytes(c) for c in r) if v), None)
            if got:
                vals.append(got)
                labels.append(str(r[0])[:28] if r else "")
        if len(vals) < 3:                      # need a total plus >=2 parts
            continue
        # identify the total: a labelled row, else the largest
        idx = next((i for i, l in enumerate(labels)
                    if any(t in l.lower() for t in TOTAL_ROW)), None)
        if idx is None:
            idx = max(range(len(vals)), key=lambda i: vals[i])
        T = vals[idx]
        comps = [v for i, v in enumerate(vals) if i != idx]
        if not T or len(comps) < 2:
            continue
        s_ = sum(comps)                        # EVERY component. No selection.
        if abs(s_ - T) / T <= TOLERANCE:
            return "TERM_LEVEL", (
                f"table of {len(vals)} rows: ALL {len(comps)} components sum to "
                f"the total within {TOLERANCE:.0%} ({s_:,.0f}B vs {T:,.0f}B); "
                f"components chosen by the table, not by the coder")
        best_ambiguous = (
            f"table of {len(vals)} rows: all components sum to {s_:,.0f}B "
            f"against a total of {T:,.0f}B ({abs(s_-T)/T:.0%} off) -- not a "
            "decomposition of that total")
    return ("AMBIGUOUS", best_ambiguous) if best_ambiguous else None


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


def code_paper(ms: list[dict], tabs: list | None = None) -> tuple[str, str]:
    """preregistration_v06.md §2 — structural additivity.

    The component set comes from a TABLE the author built, and every numeric row
    in it is a component. There is exactly one test per table and no subset
    search, because v05 proved that a rule allowed to choose its own components
    will always find some that add up.
    """
    if not ms:
        return "NO_RESOURCE_CLAIM", ""
    structural = code_from_tables(tabs or [])
    if structural and structural[0] == "TERM_LEVEL":
        return structural

    totals = [m for m in ms if any(t in m["context"].lower() for t in TOTALISH)]
    if not totals:
        return "TOTAL_ONLY", (f"{len(ms)} resource mention(s), none phrased as a "
                              f"total; e.g. {ms[0]['context'][:110]!r}")
    if structural:
        return structural
    return "TOTAL_ONLY", (f"a total is stated but no table presents a component "
                          f"breakdown of it: {totals[0]['context'][:110]!r}")


def main() -> None:
    # R-12: this script is downstream of draw_strata_v11.py. A rate limit that
    # stops the producer surfaces HERE, two steps from its cause -- first as an
    # IndexError at write time, and then, once removal-first deleted the file
    # the producer did not recreate, as a bare FileNotFoundError. Both read as
    # "this screen failed to reproduce", which is not what happened: the screen
    # never ran. "We could not look" and "we looked and it was wrong" are
    # different claims and a receipt has to keep them apart.
    src = OUT / "strata_v11_drawn.csv"
    if not src.exists():
        raise SystemExit(
            "BLOCKED_UPSTREAM: results/strata_v11_drawn.csv does not exist, so "
            "this screen has no input and never ran. Its producer is "
            "experiments/draw_strata_v11.py; if that was blocked by a rate "
            "limit then this record is blocked too, not failed.")
    rows = list(csv.DictReader(src.open()))
    if not rows:
        raise SystemExit(
            "BLOCKED_UPSTREAM: results/strata_v11_drawn.csv is empty, so this "
            "screen has nothing to read. Re-run experiments/draw_strata_v11.py "
            "first; if that failed on a rate limit, wait rather than recording "
            "a partial screen.")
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
        tabs = tables_of(pdf) if txt else []
        code, ev = code_paper(ms, tabs)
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
    p1 = OUT / "screen_v11_codes.csv"
    with p1.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(codes[0])); w.writeheader()
        w.writerows(codes)
    p2 = OUT / "screen_v11_evidence.csv"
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
    p3 = OUT / "screen_v11_outcome.csv"
    with p3.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["quantity", "value"])
        w.writerow(["n_considered_in_frame", 326])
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

    cfg = {"access_level": "M (manuscript only)", "preregistration": "v11 @ f835dcc",
           "n_drawn": len(rows)}
    for p_ in (p1, p2, p3):
        stamp(p_, config=cfg, seed=None, generator=Path(__file__).name)
    print(f"\n  wrote {p1.relative_to(ROOT)} and {p2.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
