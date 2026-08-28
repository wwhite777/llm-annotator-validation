"""A third rater from a DIFFERENT model family, over the whole corpus.

Two external reviews named independent verification of the decisive labels as
the highest-value remaining work. The ideal verifier is a human; none is
available, and saying so is part of the result.

The next best thing addresses the specific defect the paper documents. §5.2
shows two sessions of ONE model agreeing on a wrong answer: correlated error
that no agreement statistic between them can detect. A third rater from a
different family cannot be correlated with them in that way. It is a weaker
check than a human read -- it is still a language model, it shares training
data with them at some remove, and it cannot be asked why it decided -- and
the manuscript says all of that.

Design choices, and what each costs:

  SAME RULE, byte-identical, taken from the frozen protocol. Nothing is
  reworded for the new model, so a disagreement is about the paper and not
  about the instruction.

  SAME TEXT. The 59 files the original sessions read survived in /tmp. This
  reads those exact bytes rather than re-extracting from PDF, so a
  disagreement cannot be an artifact of a different extraction.

  ONE DIFFERENCE, recorded: the original prompt told an agent to open a path
  with a Read tool; this inlines the text. The model therefore receives the
  same content by a different route, and very long papers are truncated to a
  fixed budget. Bytes fed and bytes total are recorded per paper so any
  truncation is visible rather than assumed away.

Out: results/crossfamily_v25_codes.csv
"""
from __future__ import annotations

import csv
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auditguard.stamp import stamp  # noqa: E402

OUT = ROOT / "results"
PROTO = ROOT / "evidence" / "protocols" / "v18_main_study.executed.js"
TEXTS = Path("/tmp")
BUDGET = 120_000          # bytes of paper text per prompt
TIMEOUT = 420
CODES = {"TERM_LEVEL", "TOTAL_ONLY", "AMBIGUOUS", "NO_RESOURCE_CLAIM"}


def rule() -> str:
    body = PROTO.read_text().split("const RULE = `", 1)[1].split("`", 1)[0]
    # the original ends "FILE: " expecting a path; we inline the text instead
    return body.rsplit("FILE:", 1)[0].rstrip()


def ask(prompt: str) -> tuple[str, str]:
    r = subprocess.run(["codex", "exec", "-C", "/tmp", "-s", "read-only"],
                       input=prompt, capture_output=True, text=True,
                       timeout=TIMEOUT)
    return r.stdout, r.stderr


def parse(out: str) -> dict:
    """Take the LAST complete block: codex echoes its answer twice."""
    got = {}
    for key in ("CODE", "FLAGS", "TOTAL_QUOTE", "COMPONENTS", "SUM_CHECK"):
        hits = re.findall(rf"^{key}:\s*(.*)$", out, re.M)
        got[key.lower()] = hits[-1].strip() if hits else ""
    return got


def main() -> int:
    ids = [r["openalex_id"] for r in
           csv.DictReader((OUT / "v18_coder_vectors.csv").open())]
    R = rule()
    rows = []
    for i, pid in enumerate(ids, 1):
        f = TEXTS / f"study_{pid}.txt"
        if not f.exists():
            rows.append({"openalex_id": pid, "code": "NO_TEXT", "flags": "",
                         "bytes_fed": 0, "bytes_total": 0, "truncated": "",
                         "total_quote": "", "components": "", "sum_check": ""})
            print(f"  [{i:2d}/{len(ids)}] {pid:14s} NO TEXT")
            continue
        raw = f.read_bytes()
        fed = raw[:BUDGET]
        prompt = (R + "\n\n--- PAPER FULL TEXT BELOW ---\n"
                  + fed.decode("utf-8", "replace"))
        try:
            out, err = ask(prompt)
        except subprocess.TimeoutExpired:
            out, err = "", "timeout"
        g = parse(out)
        code = g["code"] if g["code"] in CODES else f"UNPARSED({g['code'][:20]})"
        rows.append({"openalex_id": pid, "code": code, "flags": g["flags"],
                     "bytes_fed": len(fed), "bytes_total": len(raw),
                     "truncated": int(len(fed) < len(raw)),
                     "total_quote": g["total_quote"][:200],
                     "components": g["components"][:200],
                     "sum_check": g["sum_check"][:200]})
        print(f"  [{i:2d}/{len(ids)}] {pid:14s} {code:18s}"
              f"{' TRUNC' if len(fed) < len(raw) else ''}")

    p = OUT / "crossfamily_v25_codes.csv"
    with p.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    ver = subprocess.run(["codex", "--version"], capture_output=True,
                         text=True).stdout.strip()
    stamp(p, config={"rater": ver or "codex", "family": "different from the "
                     "main study's coders", "rule": "byte-identical to the "
                     "frozen protocol", "byte_budget": BUDGET,
                     "text_source": "the same /tmp/study_*.txt the original "
                                    "sessions read"},
          seed=None, generator=Path(__file__).name)
    n_ok = sum(1 for r in rows if r["code"] in CODES)
    print(f"\n  {n_ok}/{len(rows)} parsed · "
          f"{sum(r['truncated'] == 1 for r in rows)} truncated")
    print(f"  wrote {p.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
