"""§6.5 — figures come from a script reading frozen data, and regenerate.

The first version claimed both properties and checked neither: it only asked
whether a manifest record MENTIONED each figure. A record is a claim, and this
gate existed to test claims. Its docstring even said "checks that each figure
generator reads only from results/" -- code that was never written.

Three checks:

  A. every figure artifact is claimed by exactly one regeneration record
  B. the generator named by that record reads ONLY frozen data -- paths under
     results/, and each one a live manifest artifact. A figure built from a
     path outside results/ is built from data nobody froze.
  C. regeneration is EVIDENCED, not assumed. This gate runs in the primary
     worktree, so it must not delete artifacts to test them -- that is
     verify_regeneration.py's removal-first job (§1.5). What it can do is
     demand a receipt from that tool, and check the receipt is not stale:
     it must name the current source digest. No receipt => NOT VERIFIED, and
     NOT VERIFIED is not a pass.
"""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "verification" / "regeneration_receipt.json"

man = ROOT / "MANIFEST.json"
if not man.exists():
    print("figures: FAIL -- MANIFEST.json missing")
    sys.exit(1)
m = json.loads(man.read_text())
arts = m["artifacts"]
records = m.get("regeneration_records", [])
problems: list[str] = []

figs = [a for a in arts if "/figure/" in a or a.startswith("figure/")]

# --- A. claimed exactly once -------------------------------------------------
owner: dict[str, list[str]] = {}
for r in records:
    outs = list(r["outputs"]) + list(r.get("encryption_stage", {}).get("outputs", []))
    for o in outs:
        owner.setdefault(o, []).append(r["script"])
for f in figs:
    n = len(owner.get(f, []))
    if n == 0:
        problems.append(f"{f}: no regeneration record")
    elif n > 1:
        problems.append(f"{f}: claimed by {n} records ({', '.join(owner[f])})")

# --- B. generator reads frozen data only -------------------------------------
live = set(arts)
for script in sorted({owner[f][0] for f in figs if owner.get(f)}):
    src = ROOT / script
    if not src.exists():
        problems.append(f"{script}: named by a record but does not exist")
        continue
    # Paths are BUILT, not written whole: `ROOT / "results" / "a2_x.csv"` puts
    # only the basename in the source. Prefix-matching the literal on
    # "results/" therefore flagged correct code -- resolve by basename against
    # the live artifact set instead.
    frozen = {Path(a).name for a in live if a.startswith("results/")}
    for node in ast.walk(ast.parse(src.read_text())):
        if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
            continue
        s = node.value
        if not s.endswith((".csv", ".json", ".jsonl")):
            continue
        if s.startswith("/") or ".." in s:
            problems.append(f"{script}:{node.lineno} reads outside the repo: {s}"
                            " -- not frozen data")
        elif Path(s).name not in frozen:
            problems.append(f"{script}:{node.lineno} reads {s}, which is not a "
                            "live artifact under results/")

# --- C. regeneration receipt -------------------------------------------------
digest = m.get("source_digest_sha256")
if not RECEIPT.exists():
    problems.append("no reports/regeneration_receipt.json -- removal-first "
                    "regeneration has not been evidenced for this tree "
                    "(run verify_regeneration.py in a disposable worktree)")
else:
    rc = json.loads(RECEIPT.read_text())
    if rc.get("source_digest") != digest:
        problems.append(f"receipt is STALE: taken at source_digest "
                        f"{str(rc.get('source_digest'))[:12]}, tree is now "
                        f"{str(digest)[:12]}")
    blocked = set(rc.get("blocked", []))
    missing = [f for f in figs
               if f not in rc.get("verified", []) and f not in blocked]
    if missing:
        problems.append(f"{len(missing)} figure(s) absent from the receipt: "
                        + ", ".join(missing))

if problems:
    print(f"figures: FAIL -- {len(problems)} problem(s) across {len(figs)} figure(s)")
    for p in problems:
        print("        ", p)
    sys.exit(1)
rc = json.loads(RECEIPT.read_text())
blocked = [f for f in figs if f in set(rc.get("blocked", []))]
if blocked:
    # Not a defect and NOT a pass. The frozen form of every figure here is an
    # encrypted derivative, and the encryption stage has no regeneration path
    # until ~/.paper_vault_pass exists -- which only the owner may create
    # (§13.3). A skipped oracle is not a passed one.
    print(f"figures: BLOCKED -- {len(blocked)}/{len(figs)} figure artifact(s) "
          "are encrypted derivatives whose regeneration is blocked on "
          "~/.paper_vault_pass (owner-only, §13.3).")
    print("         Their plaintext intermediates DID regenerate; the "
          "encryption stage did not run. Not counted as verified.")
else:
    print(f"figures: PASS -- {len(figs)} figure(s): singly claimed, frozen "
          "inputs, regeneration evidenced by a current receipt")
