"""Adjudicate what can be adjudicated by machine, and say what cannot.

§6.3 reports that two model families disagree about which papers publish a
decomposition. Deciding who is right is a judgement about papers, and this
study has no human reader. But two of the four conditions do not need
judgement:

  T1 GROUNDING   the rule requires a total that is STATED. A claimed total is
                 either present in the paper's text or it is not. A positive
                 resting on a quote that does not appear is not a borderline
                 call; it is unsupported.

  T3 ARITHMETIC  the rule requires the components to account for the total
                 within about 5%. Where both are numeric, that is arithmetic.

T2 and T4 are left alone. T4 -- are these parts of ONE thing? -- is the
condition every automated instrument failed on, and pretending to settle it
mechanically would repeat §4's mistake in a new place.

**Both families are checked by the same code.** Auditing only the rater that
disagrees with us would produce exactly the asymmetry this paper is about, and
the result would be worthless. Where our own positives fail these checks, that
is reported in the same table.

Out: results/adjudication_v26.csv, results/adjudication_v26_rows.csv
"""
from __future__ import annotations

import csv
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auditguard.stamp import stamp  # noqa: E402

OUT = ROOT / "results"
TEXTS = Path("/tmp")
P = "TERM_LEVEL"
TOL = 0.05


def norm(s: str) -> str:
    """Fold ligatures, unicode maths and whitespace so a quote can be found.

    A PDF renders "configuration" with an fi-ligature and "3bsh" with
    mathematical italics; a naive substring test then misses a quote that is
    plainly present, and would score a true positive as unsupported.
    """
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^0-9A-Za-z]+", " ", s)
    return re.sub(r"\s+", " ", s).lower().strip()


# A coder may legitimately cite a TABLE CELL or figure: the rule says the total
# must be stated "in the text or in a table/figure it describes". Such a
# citation is a description of a location, not a verbatim string, and no
# substring test can confirm it. The first version of this file scored those as
# NOT GROUNDED and reported that half of our own positives were unsupported --
# a false accusation produced by an unvalidated checker, caught by reading the
# cases instead of trusting the count.
LOCATOR = re.compile(r"\b(table|figure|fig\.?|sec\.?|section|appendix|eq\.?|"
                     r"equation|column|cell|row)\b", re.I)


def grounded(quote: str, text: str) -> str:
    """Y / N / NOT_CHECKABLE / NA."""
    q = norm(quote)
    if not q or q == "none":
        return "NA"
    t = norm(text)
    for n in (60, 40, 25):
        frag = q[:n]
        if len(frag) >= n and frag in t:
            return "Y"
    if len(q) < 25 and q in t:
        return "Y"
    # not found verbatim: is it a pointer to a table/figure rather than a quote?
    if LOCATOR.search(quote):
        return "NOT_CHECKABLE"
    return "N"


NUM = re.compile(r"-?\d[\d,]*(?:\.\d+)?")
UNIT = re.compile(r"\b(bytes?|bits?|[kmgt]i?b)\b", re.I)


def _f(tok: str) -> float:
    return float(tok.replace(",", ""))          # 8,070 is one number, not two


def arithmetic(sum_check: str) -> str:
    """Y / N / NOT_CHECKABLE / SYMBOLIC / NA.

    The first version summed every numeral it saw on the left of the first '='.
    That is wrong for multiplication (4x(19x5)=380), for thousands separators
    (8,070 + 8,070 = 16,140 parsed as 8+70+8+70), and for mixed units
    (572KB + ... + 1.6MB). It scored five of the second family's positives as
    arithmetic failures on that basis; every one was the parser's error. A
    checker built to adjudicate a dispute must not be less careful than the
    instruments it is adjudicating.
    """
    s = (sum_check or "").strip()
    if not s or s.lower() in ("none", "n/a"):
        return "NA"
    if "=" not in s:
        return "SYMBOLIC"
    lhs, rhs = s.split("=", 1)
    # only ADDITION of plain numbers is decidable here
    if re.search(r"[x*×/^]|\b10\b\s*\^|e[+-]?\d", lhs, re.I):
        return "NOT_CHECKABLE"
    units = {u.lower().rstrip("s") for u in UNIT.findall(lhs)}
    if len({u.replace("i", "") for u in units}) > 1:
        return "NOT_CHECKABLE"                  # mixed units, e.g. KB and MB
    ln = [_f(x) for x in NUM.findall(lhs)]
    rn = [_f(x) for x in NUM.findall(rhs)]
    if not ln or not rn:
        return "SYMBOLIC"
    total = rn[0]
    if total == 0:
        return "NA"
    if len(ln) < 2:
        return "SYMBOLIC"
    return "Y" if abs(sum(ln) - total) <= TOL * abs(total) else "N"


def main() -> int:
    V = {r["openalex_id"]: r
         for r in csv.DictReader((OUT / "v18_coder_vectors.csv").open())}
    ours = {r["openalex_id"]: r
            for r in csv.DictReader((OUT / "evidence_v18_main_study.csv").open())}
    theirs = {r["openalex_id"]: r
              for r in csv.DictReader((OUT / "crossfamily_v25_codes.csv").open())}

    ours_pos = {i for i in V if V[i]["coderA"] == P and V[i]["coderB"] == P}
    their_pos = {i for i in theirs if theirs[i]["code"] == P}

    rows = []
    for pid in sorted(ours_pos | their_pos):
        f = TEXTS / f"study_{pid}.txt"
        text = f.read_text(encoding="utf-8", errors="replace") if f.exists() else ""
        for fam, rec in (("this study", ours.get(pid)),
                         ("second family", theirs.get(pid))):
            claims = (pid in ours_pos) if fam == "this study" else (pid in their_pos)
            if not claims or rec is None:
                continue
            q = rec.get("total_quote", "")
            sc = rec.get("sum_check") or rec.get("sum", "")
            rows.append({
                "openalex_id": pid, "family": fam,
                "disputed": int(pid in (ours_pos ^ their_pos)),
                "t1_quote_grounded": grounded(q, text) if text else "NO_TEXT",
                "t3_arithmetic": arithmetic(sc),
                "total_quote": q[:120], "sum_check": sc[:120],
            })

    def tally(fam: str, key: str, val: str) -> int:
        return sum(1 for r in rows if r["family"] == fam and r[key] == val)

    stats = []
    for fam, label in (("this study", "ours"), ("second family", "theirs")):
        n = sum(1 for r in rows if r["family"] == fam)
        stats += [
            (f"{label}_positives_checked", n),
            (f"{label}_t1_quote_grounded", tally(fam, "t1_quote_grounded", "Y")),
            (f"{label}_t1_quote_NOT_grounded", tally(fam, "t1_quote_grounded", "N")),
            (f"{label}_t1_table_ref_not_checkable", tally(fam, "t1_quote_grounded", "NOT_CHECKABLE")),
            (f"{label}_t1_no_quote_given", tally(fam, "t1_quote_grounded", "NA")),
            (f"{label}_t3_arithmetic_closes", tally(fam, "t3_arithmetic", "Y")),
            (f"{label}_t3_arithmetic_FAILS", tally(fam, "t3_arithmetic", "N")),
            (f"{label}_t3_symbolic", tally(fam, "t3_arithmetic", "SYMBOLIC")),
            (f"{label}_t3_not_checkable", tally(fam, "t3_arithmetic", "NOT_CHECKABLE")),
        ]
    stats.append(("conditions_left_to_judgement", "T2 and T4"))

    p = OUT / "adjudication_v26_rows.csv"
    with p.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    stamp(p, config={"tolerance": TOL, "checked": "T1 grounding, T3 arithmetic",
                     "both_families": True}, seed=None,
          generator=Path(__file__).name)

    q = OUT / "adjudication_v26.csv"
    with q.open("w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["quantity", "value"]); w.writerows(stats)
    stamp(q, config={"note": "T2/T4 are judgement and are not adjudicated here"},
          seed=None, generator=Path(__file__).name)

    for k, v in stats:
        print(f"  {k:38s} {v}")
    print(f"\n  wrote {q.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
