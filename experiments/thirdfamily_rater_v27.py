"""A THIRD model family over the same papers: is the divergence a pattern?

§6.3 compares two sessions of one model against one rater from a second
family. A referee's first question is whether that is a property of LLM
annotation or a quirk of those two particular models -- n = 1 pair proves
nothing about families in general.

This adds a third family. Same byte-identical rule from the frozen protocol,
same text files, same inline delivery and byte budget as the second family, so
the three are compared on equal terms.

The key is read from ~/.gemini_api_key (chmod 600, outside the repository) and
is never written to a file, a log, a stamp or a commit -- the same handling
AGENTS.md §11 requires of the vault passphrase.

Out: results/thirdfamily_v27_codes.csv
"""
from __future__ import annotations

import csv
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auditguard.stamp import stamp  # noqa: E402

OUT = ROOT / "results"
PROTO = ROOT / "evidence" / "protocols" / "v18_main_study.executed.js"
TEXTS = Path("/tmp")
KEYFILE = Path.home() / ".gemini_api_key"
# gemini-2.5-pro returns 404 for keys issued recently -- "no longer available
# to new users". The service named its own replacement in the error body, and
# taking the name from the service rather than from memory is the same rule
# this project applies to citations.
MODEL = "gemini-3.1-pro-preview"
BUDGET = 120_000
CODES = {"TERM_LEVEL", "TOTAL_ONLY", "AMBIGUOUS", "NO_RESOURCE_CLAIM"}


def rule() -> str:
    body = PROTO.read_text().split("const RULE = `", 1)[1].split("`", 1)[0]
    return body.rsplit("FILE:", 1)[0].rstrip()


def ask(prompt: str, key: str) -> str:
    url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
           f"{MODEL}:generateContent?key={key}")
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                       "generationConfig": {"temperature": 0}}).encode()
    req = urllib.request.Request(url, data=body,
                                 headers={"Content-Type": "application/json"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                d = json.loads(r.read().decode())
            return d["candidates"][0]["content"]["parts"][0]["text"]
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and attempt < 3:
                time.sleep(min(2 ** attempt * 5, 40)); continue
            raise
        except Exception:
            if attempt < 3:
                time.sleep(2 ** attempt); continue
            raise
    return ""


def parse(out: str) -> dict:
    g = {}
    for k in ("CODE", "FLAGS", "TOTAL_QUOTE", "COMPONENTS", "SUM_CHECK"):
        hits = re.findall(rf"^{k}:\s*(.*)$", out, re.M)
        g[k.lower()] = hits[-1].strip() if hits else ""
    return g


def main() -> int:
    if not KEYFILE.exists():
        print(f"  no key at {KEYFILE}; skipping third family")
        return 1
    key = KEYFILE.read_text().strip()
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
            continue
        raw = f.read_bytes(); fed = raw[:BUDGET]
        try:
            out = ask(R + "\n\n--- PAPER FULL TEXT BELOW ---\n"
                      + fed.decode("utf-8", "replace"), key)
        except Exception as e:
            out = ""
            print(f"  [{i:2d}/{len(ids)}] {pid:14s} ERROR {type(e).__name__}")
        g = parse(out)
        code = g["code"] if g["code"] in CODES else f"UNPARSED({g['code'][:16]})"
        rows.append({"openalex_id": pid, "code": code, "flags": g["flags"],
                     "bytes_fed": len(fed), "bytes_total": len(raw),
                     "truncated": int(len(fed) < len(raw)),
                     "total_quote": g["total_quote"][:200],
                     "components": g["components"][:200],
                     "sum_check": g["sum_check"][:200]})
        if code in CODES:
            print(f"  [{i:2d}/{len(ids)}] {pid:14s} {code}")
    p = OUT / "thirdfamily_v27_codes.csv"
    with p.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    stamp(p, config={"model": MODEL, "temperature": 0, "byte_budget": BUDGET,
                     "rule": "byte-identical to the frozen protocol",
                     "key": "read from ~/.gemini_api_key, never recorded"},
          seed=None, generator=Path(__file__).name)
    ok = sum(1 for r in rows if r["code"] in CODES)
    print(f"\n  {ok}/{len(rows)} parsed · wrote {p.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
