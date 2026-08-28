"""§6.2 applied to the DELIVERABLE. audit-v02 F006.

The five gates scanned Markdown and refs.bib. None of them opened the .docx.
That is why the manuscript could carry four mutually incompatible kappa values
while every gate reported green: the document I actually submit was outside the
verification perimeter entirely.

This gate builds the manuscript, extracts every number from its paragraphs AND
its tables, and requires each to equal a value in a live artifact at the printed
precision -- the same rule numbers_audit.py applies to prose, applied to the
thing a reviewer reads.

Exemptions are the same narrow, named, COUNTED set the prose gate uses. Nothing
is dropped silently, because silent dropping is how the prose gate passed while
being vacuous in its first version.
"""
from __future__ import annotations

import csv
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "experiments" / "build_manuscript_v7.py"
DOC = ROOT / "T3_eight-instruments_manuscript_v7.docx"

NUM = re.compile(r"(?<![\w.])[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\w])"
                 r"|(?<![\w.])[+-]?\d+(?:\.\d+)?(?![\w])")

# ORDER MATTERS, and getting it wrong was the gate's own first defect: "year"
# ran first and stripped 2026 out of IITP-2026-RS-2023-00254129, fragmenting the
# grant identifier so its tail orphaned into a numeral the gate then demanded
# provenance for. The most SPECIFIC patterns must consume their text before the
# general ones see it.
STRUCTURAL = [
    ("doi", re.compile(r"10\.\d{4,9}/\S+")),
    ("arxiv-id", re.compile(r"\barXiv:\s*\d{4}\.\d{4,5}(?:v\d+)?\b", re.I)),
    ("grant-number", re.compile(
        r"\b(?:IITP|RS|KOITA|MSIT|No)\b[\s.:-]*[\dA-Za-z][\w-]*"
        r"|\b\d{4}-RISE-[\w-]+|\bS-\d{4}-\d+-\d+")),
    ("reference-locator", re.compile(
        r"\b\d{1,3}\s*\(\d{1,3}\)\s*,\s*\d+\s*[–-]\s*\d+"
        r"|\b\d{1,3}\s*\(\d{1,3}\)\s*,\s*\d+"
        r"|\b\d+\s*[–-]\s*\d+\b")),
    ("confidence-level", re.compile(r"\b(?:9[05]|99)\s*%\s*(?:CI|confidence)", re.I)),
    ("section-ref", re.compile(r"§\s*[\d.]+")),
    # a heading's own number is a label: "4.1 The reference set was never
    # audited". Matched only at the START of a text unit and only when followed
    # by prose, so a figure that happens to begin a paragraph is still audited.
    ("heading-number", re.compile(r"^\s*\d+(?:\.\d+)*\s+(?=[A-Z])")),
    ("ordinal", re.compile(r"\b(?:T[1-4]|\d+(?:st|nd|rd|th))\b")),
    ("year", re.compile(r"\b(?:19|20)\d{2}\b")),
]
WITHDRAWN = ("withdrawn", "superseded", "retired", "historical", "earlier",
             "previous", "prior version", "we had", "we reported")

# Columns holding prose rather than measurements. Numbers inside them belong to
# the quoted source, not to this project.
FREE_TEXT = {"tokens", "duration_ms", "agent_id", "prompt_sha256", "attempt",
             "startedat", "queuedat", "state", "model", "coder",
             "quote", "total_quote", "components", "sum", "sum_check", "note",
             "reason", "evidence", "how", "title", "notes", "text",
             "evidence_captured", "flags", "aflags", "bflags",
             "coderA_flags", "coderb_flags", "codera_flags"}
WINDOW = 90


def artifact_values() -> tuple[set[float], int, int]:
    """Scalars from LIVE artifacts only.

    Routine F-04: this pool previously included every manifested CSV, so a
    number was "traced" if it collided with any scalar in a RETIRED file. The
    audit demonstrated it: 73, 267.22 and 468.44 exist only in superseded
    artifacts and were accepted. A withdrawn instrument's output is exactly
    what a current manuscript must not silently quote, so the superseded set
    is the first thing to remove, not the last.
    """
    man = json.loads((ROOT / "MANIFEST.json").read_text())
    dead = {str(x) for x in man.get("superseded", [])}
    dead |= {str(x) for x in man.get("retired_instruments", [])}

    vals: set[float] = set()
    live = 0
    for rel in man["artifacts"]:
        if rel in dead:
            continue
        # results/ only -- evidence/ holds the raw run records our results are
        # checked against, and a source of truth must not also be a source of
        # certification. See the same guard in numbers_audit.py.
        if not rel.startswith("results/"):
            continue
        p = ROOT / rel
        if not p.exists() or p.suffix != ".csv":
            continue
        live += 1
        with p.open(newline="") as fh:
            rd = csv.reader(fh)
            try:
                header = next(rd)
            except StopIteration:
                continue
            # PROSE COLUMNS ARE NOT PROVENANCE. A whole quotation never parses
            # as a float; what this catches is the narrower case that does --
            # a coder's arithmetic left as a bare numeral in a sum_check or
            # flags column. That is the coder's working, not a result of ours.
            skip = {i for i, h in enumerate(header)
                    if h.strip().lower() in FREE_TEXT}
            for row in rd:
                for i, cell in enumerate(row):
                    if i in skip:
                        continue
                    try:
                        vals.add(float(cell))
                    except ValueError:
                        pass
    return vals, live, len(dead)


# The lookahead must tolerate leading markup and quotes ("**That figure ..."),
# or the boundary is missed and two sentences merge -- which is how a LIVE
# figure inherited the withdrawal marker of the sentence AFTER it and went
# unaudited. Allow any run of non-alphanumerics before the capital.
SENT = re.compile(r"(?<=[.;:!?])\s+(?=[^\w\s]{0,3}[A-Z(])|\s+\|\s+")


def sentence_spans(text: str) -> list[tuple[int, int, str]]:
    """(start, end, lowered) for each sentence, plus table cells split on '|'."""
    out, pos = [], 0
    for piece in SENT.split(text):
        j = text.find(piece, pos)
        if j < 0:
            j = pos
        out.append((j, j + len(piece), piece.lower()))
        pos = j + len(piece)
    return out


def withdrawn_here(idx: int, text: str, spans: list[tuple[int, int, str]]) -> bool:
    """A number is exempt only if ITS OWN sentence withdraws it.

    Routine F-04: the exemption used to fire when a withdrawal word appeared
    anywhere in the previous, current or next PARAGRAPH. The audit showed the
    consequence -- an invented 999999 went unaudited because a neighbouring
    paragraph happened to contain the word "withdrawn". A live number sitting
    beside a historical one was therefore never checked, which is precisely the
    adjacency this manuscript's own argument is about.
    """
    for lo, hi, low in spans:
        if lo <= idx < hi:
            return any(w in low for w in WITHDRAWN)
    return False


def traces(x: float, decimals: int, vals: set[float]) -> bool:
    tol = 0.5 * 10 ** (-decimals) if decimals else 0.5
    for v in vals:
        if abs(v - x) <= tol or abs(v * 100.0 - x) <= tol:
            return True
    return False


def main() -> int:
    r = subprocess.run([sys.executable, str(BUILDER)], cwd=ROOT,
                       capture_output=True, text=True,
                       env={**__import__("os").environ, "PYTHONPATH": "src"})
    if r.returncode != 0:
        print("manuscript: FAIL -- the builder does not run")
        print(r.stderr[-400:])
        return 1

    import docx
    d = docx.Document(DOC)

    # AMA CITATION NUMERALS ARE NOT QUANTITIES. A superscript run in this
    # document is always a citation, and a reference-list entry is
    # bibliographic metadata -- volumes, issues, pages, years -- already
    # checked against the .bib by the refs gate. Auditing them here demanded
    # that "27" in "Green AI^27" trace to a measurement.
    #
    # Both exclusions are structural and both are counted below, because a
    # whole-section skip is exactly the shape a number could hide behind.
    n_citation_runs = 0
    units = []
    for par in d.paragraphs:
        if par.text.strip() == "References":
            break
        keep, dropped = [], 0
        for r in par.runs:
            if r.font.superscript and r.text.strip().replace(",", "").isdigit():
                dropped += 1
                continue
            keep.append(r.text)
        n_citation_runs += dropped
        units.append("".join(keep) if par.runs else par.text)
    n_refs = sum(1 for par in d.paragraphs) - len(units)
    for tb in d.tables:
        for row in tb.rows:
            units.append(" | ".join(c.text for c in row.cells))

    vals, n_live, n_dead = artifact_values()
    bad, exempt, excl = [], [], {}
    checked = 0
    for i, text in enumerate(units):
        masked = text
        for name, rx in STRUCTURAL:
            hits = rx.findall(masked)
            if hits:
                excl[name] = excl.get(name, 0) + len(hits)
                masked = rx.sub(" ", masked)
        spans = sentence_spans(masked)
        for m in NUM.finditer(masked):
            tok = m.group(0)
            if withdrawn_here(m.start(), masked, spans):
                exempt.append(f"{tok}  ::  {' '.join(text.split())[:80]}")
                continue
            checked += 1
            body = tok.replace(",", "")
            dec = len(body.split(".")[1]) if "." in body else 0
            if not traces(float(body), dec, vals):
                bad.append(f"{tok}  ::  {' '.join(text.split())[:95]}")

    print(f"            excluded ama-citation-superscript: {n_citation_runs}")
    print(f"            excluded reference-list paragraphs: {n_refs} "
          "(bibliographic; checked by the refs gate)")
    print(f"manuscript: scope {len(units)} text unit(s), {checked} number(s) "
          f"audited against {n_live} live artifact(s); {n_dead} superseded "
          f"artifact(s) excluded from the pool")
    for name, n in sorted(excl.items()):
        print(f"            excluded {name}: {n}")
    # Named and counted, never silent: a withdrawn number that is really a live
    # one hiding behind the word "earlier" must be visible in this list.
    print(f"            exempt (own sentence withdraws it): {len(exempt)}")
    for e in exempt:
        print(f"              - {e}")
    if bad:
        print(f"manuscript: FAIL -- {len(bad)} number(s) do not trace to a live "
              "artifact")
        for b in bad[:12]:
            print(f"            {b}")
        return 1
    print("manuscript: PASS -- every audited number traces to a live artifact")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
