"""Build the bibliography from RETRIEVED metadata only (§6.1).

Every entry here is fetched from Crossref or OpenAlex and written from the
returned record. Nothing is typed from memory: this project has already been
burned once, when the Merton paper I "knew" turned out not to resolve and a
different, verifiable Merton paper had to take its place.

Each query is a topic the manuscript must situate itself against. The script
reports what it found and what it failed to find, so a gap is visible rather
than silently absent.

Out: results/bibliography_v20.csv  and refs_v20.bib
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
from auditguard.net import get_json  # noqa: E402

OUT = ROOT / "results"
UA = {"User-Agent": "T3-bibliography (mailto:hkbigdream@gmail.com)"}

# (theme, search title). The theme records WHY the manuscript needs it, so a
# reviewer can see the bibliography was assembled against an argument rather
# than scraped.
TARGETS = [
    ("search-validation", "An evidence-based practice guideline for the peer review of electronic search strategies"),
    ("search-validation", "PRESS Peer Review of Electronic Search Strategies 2015 Guideline Statement"),
    ("search-validation", "An evidence based checklist for the peer review of electronic search strategies"),
    ("search-validation", "Recall precision and average precision"),
    ("screening-automation", "Toward systematic review automation a practical guide to using machine learning tools"),
    ("screening-automation", "Reducing systematic review workload through certain semi-automation"),
    ("screening-automation", "Machine learning reduced workload with minimal risk of missing studies"),
    ("screening-automation", "Automating data extraction in systematic reviews a systematic review"),
    ("llm-screening", "Performance of ChatGPT in title and abstract screening for systematic reviews"),
    ("llm-screening", "Large language models for conducting systematic reviews"),
    ("llm-screening", "The role of generative artificial intelligence in evidence synthesis"),
    ("reliability", "The measurement of observer agreement for categorical data"),
    ("reliability", "A coefficient of agreement for nominal scales"),
    # WAS: "Content analysis an introduction to its methodology". That query
    # resolved to 10.2307/2288384 -- a JASA BOOK REVIEW of Krippendorff's book,
    # not the book. Crossref credits both the reviewer and the reviewed author
    # as authors of the review, so the record carries the book's exact title and
    # Krippendorff's name, and title similarity cannot tell the two apart. The
    # refs gate saw a resolving DOI and passed it; the manuscript cited a review
    # as though it were the methodology. Retargeted to Krippendorff's own
    # methodological article, which is single-author and unambiguous.
    ("reliability", "Reliability in content analysis some common misconceptions and recommendations"),
    ("reliability", "Answering the call for a standard reliability measure for coding data"),
    ("reliability", "Interrater reliability the kappa statistic"),
    ("reliability", "High agreement but low kappa the problems of two paradoxes"),
    ("meta-research", "Why most published research findings are false"),
    ("meta-research", "Meta-research evaluation and improvement of research methods and practices"),
    ("meta-research", "Avoidable waste in the production and reporting of research evidence"),
    ("meta-research", "Reducing waste from incomplete or unusable reports of biomedical research"),
    ("lbd", "Fish oil Raynaud's syndrome and undiscovered public knowledge"),
    ("lbd", "Undiscovered public knowledge a ten year update"),
    ("lbd", "Literature based discovery models methods and trends"),
    ("lbd", "Implicit text linkages between Medline records"),
    ("convergent-discovery", "Priorities in scientific discovery a chapter in the sociology of science"),
    ("reproducibility", "Improving reproducibility in machine learning research"),
    ("reproducibility", "Show your work improved reporting of experimental results"),
    ("reproducibility", "Green AI"),
    ("reporting-practice", "Towards the systematic reporting of the energy and carbon footprints of machine learning"),
    ("resource-accounting", "Estimating GPU memory consumption of deep learning models"),
    ("resource-accounting", "ZeRO memory optimizations toward training trillion parameter models"),
    ("resource-accounting", "Low-memory neural network training a technical report"),
    ("resource-accounting", "TinyTL reduce memory not parameters for efficient on-device learning"),
    ("resource-accounting", "MicroNets neural network architectures for deploying TinyML applications"),
    ("resource-accounting", "Reducing activation recomputation in large transformer models"),
    ("resource-accounting", "GaLore memory-efficient LLM training by gradient low-rank projection"),
    ("resource-accounting", "Training deep nets with sublinear memory cost"),
    ("bibliometric-coverage", "OpenAlex a fully open index of scholarly works authors venues institutions and concepts"),
    ("bibliometric-coverage", "Which academic search systems are suitable for systematic reviews or meta-analyses"),
    ("bibliometric-coverage", "Comparison of bibliographic data sources implications for the robustness of university rankings"),
]


# A 0.70 token overlap admitted four wrong papers on the first run: a TABLE
# caption for a recall query, a 2020 paper for Ioannidis 2005, a green-supply-
# chain paper for "Green AI", and Lotus for GaLore. A bibliography that resolves
# to the WRONG work passes the refs gate and is worse than a short one, because
# the gate can only see that a DOI exists.
# One-directional coverage is the wrong metric and admitted two more wrong
# papers even at 0.85: "Green AI" is two tokens, so ANY title containing both
# scores 1.0 -- it matched a paper on green education in language learning. The
# measure must be SYMMETRIC, so a long title cannot swallow a short query.
MATCH_FLOOR = 0.60          # Jaccard, not coverage
JUNK = re.compile(r"^\s*(table|figure|review for|reviewer|comment on|"
                  r"correction to|erratum|supplement)\b", re.I)


def _pick(items, title, get_title, get_year):
    want = set(re.sub(r"[^a-z0-9]+", " ", title.lower()).split())
    best, best_ov = None, 0.0
    for it in items:
        raw = get_title(it) or ""
        if JUNK.match(raw):
            continue
        if not get_year(it):          # an entry with no year is not a citable record
            continue
        got = set(re.sub(r"[^a-z0-9]+", " ", raw.lower()).split())
        if not want:
            continue
        ov = len(want & got) / len(want | got)      # Jaccard
        if ov > best_ov:
            best, best_ov = it, ov
    return best if best_ov >= MATCH_FLOOR else None


# Routine audit 2026-08-27, F5. Both of these swallowed every exception and
# returned None, and the caller reads None as "no match" -- so a 429 was
# recorded as MISS / resolved=0, i.e. as a fact about the literature rather
# than about the network. The two outcomes are now distinct: get_json RAISES
# on a transport or rate-limit failure, while _pick returning None still means
# "the results came back and contained no acceptable match", which is a real
# observation and is what this script is for.


def crossref(title: str) -> dict | None:
    q = urllib.parse.quote(title)
    url = (f"https://api.crossref.org/works?query.bibliographic={q}&rows=3"
           "&select=title,author,container-title,volume,issue,page,issued,DOI,type")
    items = get_json(url, ua=UA["User-Agent"], timeout=45)["message"]["items"]
    return _pick(items, title, lambda it: (it.get("title") or [""])[0],
                 lambda it: (it.get("issued", {}).get("date-parts") or [[None]])[0][0])


def openalex(title: str) -> dict | None:
    q = urllib.parse.quote(title)
    url = ("https://api.openalex.org/works?per-page=3&select=id,doi,title,"
           f"publication_year,authorships,primary_location,biblio"
           f"&filter=title.search:{q}")
    res = get_json(url, ua=UA["User-Agent"], timeout=45).get("results") or []
    return _pick(res, title, lambda it: it.get("title") or "",
                 lambda it: it.get("publication_year"))


def key_for(authors: list[str], year: str, title: str) -> str:
    a = re.sub(r"[^A-Za-z]", "", authors[0].split()[-1]) if authors else "anon"
    w = re.sub(r"[^A-Za-z]", "", title.split()[0]) if title else "x"
    return f"{a.lower()}{year}{w.lower()}"


def main() -> None:
    rows, entries, missing = [], [], []
    for theme, title in TARGETS:
        rec, src = crossref(title), "crossref"
        if not rec:
            rec, src = openalex(title), "openalex"
        if not rec:
            missing.append((theme, title))
            print(f"  MISS  {theme:22s} {title[:56]}")
            rows.append({"theme": theme, "query": title[:90], "source": "",
                         "doi": "", "year": "", "authors": "", "venue": "",
                         "resolved": 0})
            time.sleep(0.3)
            continue
        if src == "crossref":
            t = (rec.get("title") or [""])[0]
            auth = [f"{a.get('given','')} {a.get('family','')}".strip()
                    for a in rec.get("author", [])]
            venue = (rec.get("container-title") or [""])[0]
            yr = str((rec.get("issued", {}).get("date-parts") or [[None]])[0][0])
            doi = rec.get("DOI", "")
            vol, iss, pg = rec.get("volume", ""), rec.get("issue", ""), rec.get("page", "")
        else:
            t = rec.get("title") or ""
            auth = [a["author"]["display_name"] for a in rec.get("authorships", [])]
            venue = ((rec.get("primary_location") or {}).get("source") or {}).get("display_name", "")
            yr = str(rec.get("publication_year") or "")
            doi = (rec.get("doi") or "").replace("https://doi.org/", "")
            b = rec.get("biblio") or {}
            vol, iss = b.get("volume", "") or "", b.get("issue", "") or ""
            pg = f"{b.get('first_page','')}--{b.get('last_page','')}" if b.get("first_page") else ""
        rows.append({"theme": theme, "query": title[:90], "source": src,
                     "doi": doi, "year": yr, "authors": "; ".join(auth[:8]),
                     "venue": venue, "resolved": 1})
        entries.append({"key": key_for(auth, yr, t), "title": t, "authors": auth,
                        "venue": venue, "year": yr, "doi": doi,
                        "volume": vol, "issue": iss, "pages": pg, "theme": theme})
        print(f"  ok    {theme:22s} {t[:52]:54s} {yr}")
        time.sleep(0.3)

    OUT.mkdir(exist_ok=True)
    p = OUT / "bibliography_v20.csv"
    with p.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    stamp(p, config={"targets": len(TARGETS), "note": "retrieved metadata only (§6.1)"},
          seed=None, generator=Path(__file__).name)

    bib = ROOT / "refs_v20.bib"
    seen = set()
    with bib.open("w") as fh:
        fh.write("% Built from retrieved Crossref/OpenAlex metadata only (§6.1).\n"
                 "% Nothing in this file was typed from memory.\n\n")
        for e in entries:
            k = e["key"]
            n = 1
            while k in seen:
                n += 1; k = e["key"] + chr(96 + n)
            seen.add(k)
            fh.write(f"@article{{{k},\n")
            fh.write(f"  title      = {{{e['title']}}},\n")
            fh.write(f"  author     = {{{' and '.join(e['authors'][:10])}}},\n")
            if e["venue"]:  fh.write(f"  journal    = {{{e['venue']}}},\n")
            if e["year"]:   fh.write(f"  year       = {{{e['year']}}},\n")
            if e["volume"]: fh.write(f"  volume     = {{{e['volume']}}},\n")
            if e["issue"]:  fh.write(f"  number     = {{{e['issue']}}},\n")
            if e["pages"]:  fh.write(f"  pages      = {{{e['pages']}}},\n")
            if e["doi"]:    fh.write(f"  doi        = {{{e['doi']}}},\n")
            fh.write(f"  keywords   = {{{e['theme']}}},\n}}\n\n")

    print(f"\n  resolved {len(entries)} of {len(TARGETS)} · {len(missing)} not found")
    for theme, t in missing:
        print(f"     unresolved: {theme} :: {t[:60]}")
    print(f"  wrote {p.relative_to(ROOT)} and {bib.name}")


if __name__ == "__main__":
    main()
