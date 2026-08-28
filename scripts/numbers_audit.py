"""§6.2 — every number in prose must trace to a logged result artifact.

THIS IS THE GATE THAT MATTERED. Six separate times this project published a
number in prose that its artifacts no longer supported (A5's 913.04, A3's
verdict, E10's undersampled table, the withdrawn 512.8, the universal 4/pi,
RESEARCH_SPEC's 0.706). Five were found by an external auditor.

--- WHAT THE FIRST VERSION OF THIS FILE GOT WRONG (v05 audit, 2026-08-06) ---
It reported PASS while establishing almost nothing:

  1. `\\d+\\.\\d{2,}` missed 512.8, 27.1, every integer, and all scientific
     notation -- i.e. it missed the very number (512.8) named in its own
     docstring as the thing it existed to catch.
  2. One withdrawal marker exempted the WHOLE LINE, so a marked-withdrawn
     number laundered every other number sharing its line.
  3. `n not in live` was a SUBSTRING test over concatenated artifact text, so
     "512.8" counted as traceable if any artifact anywhere contained 1512.85,
     or if those digits fell inside a hash. Coincidence is not provenance.

Now: significant-figure counting over a wide numeric grammar, per-number
exemption inside a narrow window, and NUMERIC comparison against parsed
artifact cell/scalar values at the precision the prose prints.

Nothing is excluded silently. Every structural exclusion and every withdrawal
exemption is counted and printed, because silent dropping is how v1 passed.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# A wide numeric grammar: integers, decimals, and scientific notation.
# Thousands separators are part of the numeral. Without this, "1,209" was
# tokenised as "1" and "209" -- so the gate audited a number the prose never
# claimed, and would have MISSED an untraceable comma'd figure entirely. Found
# 2026-08-12 when a real value failed to trace and the reported token was a
# fragment of it.
NUM = re.compile(r"(?<![\w.])[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\w])"
                 r"|(?<![\w.])[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?(?![\w])")

# --- structural exclusions: tokens that are not quantities at all ------------
# Each is NARROW and NAMED. They are counted and reported, never silent.
STRUCTURAL = [
    ("iso-date",      re.compile(r"\d{4}-\d{2}-\d{2}")),
    ("section-ref",   re.compile(r"§\s*[\d.]+")),
    ("version",       re.compile(r"\bv\d+(?:\.\d+)*\b")),
    ("file-line-ref", re.compile(r"[\w./-]+\.(?:py|md|json|csv|tex|sh):\d+")),
    ("md-heading",    re.compile(r"^\s{0,3}#{1,6}\s")),
    ("url",           re.compile(r"https?://\S+")),
    ("git-sha",       re.compile(r"\b[0-9a-f]{7,40}\b")),
    # An arXiv identifier is a LABEL, like a DOI or a year -- "arXiv:2601.22389"
    # is not a claim that some quantity equals 2601.22389. Added 2026-08-12 when
    # citing a preprint made the gate demand provenance for its accession number.
    ("arxiv-id",      re.compile(r"\barXiv:\s*\d{4}\.\d{4,5}(?:v\d+)?\b", re.I)),
    # a venue/calendar year is a label, not a measured quantity
    ("year",          re.compile(r"\b(?:19|20)\d{2}\b")),
    # SHA-256, AES256, float64 -- the digits name an algorithm or a dtype
    ("algo-or-dtype", re.compile(r"\b(?:SHA|AES|MD|BLAKE|CRC|RIPEMD)-?\d+\b"
                                 r"|\b(?:float|int|uint|fp|bf)\d+\b")),
    # A numeral inside an inline code span is part of a formula or a literal,
    # e.g. `n_bytes = Q_kiB * 1024`. It is not a REPORTED number, and §6.3
    # already covers it: tests/math/test_equation_semantics.py checks 1024 and
    # 1000 numerically against kib()/kb(). Counted and printed, never silent.
    ("code-span",     re.compile(r"`[^`]*`")),
]

# Matched case-insensitively: capitalisation does not change whether a claim
# has been withdrawn. ("+27.1 ... are all withdrawn" escaped the first version
# purely because the marker was lower case.)
WITHDRAWN = ("withdrawn", "retired", "superseded", "historical", "obsolete",
             "no longer", "unsourced", "not sourced")
# An explicit external-source citation. A number imported from another project
# or a published paper cannot trace to THIS repo's artifacts, and pretending
# otherwise is how untraceable numbers enter. It must name its source instead.
CITED = re.compile(r"\[src:\s*[^\]]+\]")
# A marker exempts a number only within this many characters OF THAT NUMBER --
# never the whole line. Measured over the PARAGRAPH-LOCAL text (previous line +
# this line + next line joined), because prose is hard-wrapped and a marker one
# line below is adjacent in the rendered text, not distant.
WINDOW = 70

EXCLUDE_FILES = {"memory.md", "handoff.md"}   # §5.1 append-only history


def sig_figs(tok: str) -> int:
    """Significant figures in a printed numeral.

    Leading zeros never count. Trailing zeros after a decimal point DO count
    (507.0 is 4 sf -- the author chose to print that zero). Trailing zeros in a
    bare integer are ambiguous by convention; counted here, which audits MORE
    numbers rather than fewer.
    """
    t = tok.lstrip("+-").replace(",", "").split("e")[0].split("E")[0]
    return len(t.replace(".", "").lstrip("0"))


def decimals(tok: str) -> int:
    body = tok.lstrip("+-").replace(",", "").split("e")[0].split("E")[0]
    return len(body.split(".")[1]) if "." in body else 0


# Columns holding prose rather than measurements (see artifact_values).
FREE_TEXT = {"tokens", "duration_ms", "agent_id", "prompt_sha256", "attempt",
             "startedat", "queuedat", "state", "model", "coder",
             "quote", "total_quote", "components", "sum", "sum_check", "note",
             "reason", "evidence", "how", "title", "notes", "text",
             "evidence_captured", "flags", "aflags", "bflags",
             "codera_flags", "coderb_flags"}


def artifact_values() -> tuple[set[float], int, set[float]]:
    """Scalars from LIVE artifacts, and separately from WITHDRAWN ones.

    Cell values and JSON scalars only -- never a substring of the file text.

    The withdrawn pool is returned rather than discarded so the gate can tell
    two different things apart: a number whose only support is a retired
    artifact (history, and this repository is full of it -- superseded screens
    are recorded on purpose) and a number with no support anywhere (the defect
    this file exists to catch). Collapsing them either fails honest history or
    passes real drift.
    """
    vals: set[float] = set()
    dead_vals: set[float] = set()
    n_files = 0

    def walk(o, target: set) -> None:
        if isinstance(o, bool):
            return
        if isinstance(o, (int, float)):
            target.add(float(o))
        elif isinstance(o, dict):
            for v in o.values():
                walk(v, target)
        elif isinstance(o, list):
            for v in o:
                walk(v, target)
        elif isinstance(o, str):
            try:
                target.add(float(o))
            except ValueError:
                pass

    man = ROOT / "MANIFEST.json"
    if not man.exists():
        return vals, 0, dead_vals
    manifest = json.loads(man.read_text())
    # WITHDRAWN ARTIFACTS MAY NOT CERTIFY LIVE PROSE. This function iterated
    # every artifact, superseded included, so 267.22 and 468.44 -- which exist
    # nowhere but the retired results/v05_summary.csv -- were accepted as
    # provenance. manuscript_audit.py got this filter on 2026-08-26 and this
    # file did not: the same omission that left the fetch policy in one script
    # for two weeks, a fix applied where the defect was demonstrated and
    # nowhere else.
    dead_files = {str(x) for x in manifest.get("superseded", [])}
    dead_files |= {str(x) for x in manifest.get("retired_instruments", [])}
    for rel in manifest["artifacts"]:
        p = ROOT / rel
        if not p.exists():
            continue
        # RESULTS ONLY. evidence/ holds the raw coder run records, which our
        # results are checked AGAINST; admitting them took the pool from 518 to
        # 1436, the extra thousand being workflow telemetry. A prose figure
        # that "traces" to an agent's token count has not been traced.
        if not rel.startswith("results/"):
            continue
        target = dead_vals if rel in dead_files else vals
        if target is vals:
            n_files += 1
        if p.suffix == ".csv":
            with p.open(newline="") as fh:
                rd = csv.reader(fh)
                try:
                    header = next(rd)
                except StopIteration:
                    continue
                # Prose columns are not provenance: a coder's arithmetic left
                # as a bare numeral is the coder's working, not a result.
                skip = {i for i, h in enumerate(header)
                        if h.strip().lower() in FREE_TEXT}
                for row in rd:
                    for i, cell in enumerate(row):
                        if i in skip:
                            continue
                        try:
                            target.add(float(cell))
                        except ValueError:
                            pass
        elif p.suffix in (".json", ".jsonl"):
            try:
                walk(json.loads(p.read_text()), target)
            except json.JSONDecodeError:
                pass
    return vals, n_files, dead_vals


def traces(x: float, d: int, vals: set[float]) -> bool:
    """Does the prose number equal an artifact value AT THE PRINTED PRECISION?

    A number printed to d decimals traces iff some artifact value rounds to it.
    This numeric test is what replaces v1's substring match.
    """
    tol = 0.5 * 10 ** (-d) if d else 0.5
    for v in vals:
        if abs(v - x) <= tol:
            return True
        if abs(v * 100.0 - x) <= tol:   # fraction stored, percentage printed
            return True
    return False


def main() -> int:
    vals, n_art, dead_vals = artifact_values()
    prose = [p for p in ROOT.glob("*.md") if p.name not in EXCLUDE_FILES]
    prose += sorted(ROOT.glob("math/**/*.md"))

    bad: list[str] = []
    excl: dict[str, int] = {}
    exempted: list[str] = []
    historical: list[str] = []
    cited: list[str] = []
    checked = 0

    for p in prose:
        lines = p.read_text(errors="ignore").splitlines()
        for i, line in enumerate(lines, 1):
            masked = line
            for name, rx in STRUCTURAL:
                def _blank(m: re.Match, _n: str = name) -> str:
                    excl[_n] = excl.get(_n, 0) + len(NUM.findall(m.group(0)))
                    return " " * len(m.group(0))
                masked = rx.sub(_blank, masked)

            # paragraph-local neighbourhood: prose wraps, so a marker on the
            # next physical line is adjacent in the text the reader sees
            prev_l = lines[i - 2] if i >= 2 else ""
            next_l = lines[i] if i < len(lines) else ""
            joined = f"{prev_l} {line} {next_l}"
            base = len(prev_l) + 1

            for m in NUM.finditer(masked):
                tok = m.group(0)
                if sig_figs(tok) < 3:
                    continue
                checked += 1
                lo = max(0, base + m.start() - WINDOW)
                near = joined[lo: base + m.end() + WINDOW]
                where = f"{p.relative_to(ROOT)}:{i}  {tok}"
                if any(w in near.lower() for w in WITHDRAWN):
                    exempted.append(where)
                    continue
                if CITED.search(near):
                    cited.append(f"{where}  ->  {CITED.search(near).group(0)}")
                    continue
                x, d = float(tok.replace(",", "")), decimals(tok)
                if traces(x, d, vals):
                    continue
                # Supported ONLY by a withdrawn artifact. That is history, not
                # drift: this repository records what each superseded screen
                # produced on purpose, and those records cite their own
                # figures. Reported by name so the distinction is visible and
                # cannot become a hiding place.
                if traces(x, d, dead_vals):
                    historical.append(where)
                    continue
                bad.append(where)

    print(f"numbers: scope {len(prose)} prose file(s) vs {len(vals)} distinct "
          f"values parsed from {n_art} live artifact(s)")
    if excl:
        print("         structural exclusions (not quantities): "
              + ", ".join(f"{k}={v}" for k, v in sorted(excl.items())))
    if exempted:
        print(f"         {len(exempted)} number(s) exempted by a withdrawal "
              f"marker within {WINDOW} chars:")
        for e in exempted:
            print("           ", e)
    if historical:
        print(f"         {len(historical)} number(s) trace ONLY to a withdrawn "
              "artifact -- recorded history, not a live claim:")
        for h in historical:
            print("           ", h)
    if cited:
        print(f"         {len(cited)} number(s) carried an explicit external "
              "source (not this repo's artifacts):")
        for c in cited:
            print("           ", c)
    if bad:
        print(f"numbers: FAIL -- {len(bad)} of {checked} audited number(s) do not "
              "equal any live artifact value at their printed precision")
        for b in bad:
            print("        ", b)
        return 1
    print(f"numbers: PASS -- all {checked} audited number(s) trace numerically")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
