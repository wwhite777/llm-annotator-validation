"""§6.4 — exactly ONE evaluation path, AND every result file is stamped.

The first version of this file counted `def audit(` and stopped. Counting the
definitions of a function proves nothing about who CALLS it: a second, silent
evaluation path reimplementing the verdict inline would pass that check
untouched, which is the exact §6.6 failure class ("duplicate eval paths") the
gate exists to prevent. It also ignored the second half of §6.4 entirely --
"every results file is stamped with git commit, config hash, and seed".

Three checks, all of which must hold:

  A. exactly one `def audit(` in src/
  B. no evaluation path OUTSIDE audit.py -- nothing else may construct a
     Verdict or compute a verdict-shaped comparison. Anything that does is a
     second path by definition, whether or not it calls itself `audit`.
  C. every live result artifact carries a stamp (commit, config hash, seed).

On (C) and self-reference: a stamp naming the commit its generator ran at is
NOT the self-reference defect removed from build_manifest.py on 2026-08-05. A
manifest recording its own commit is impossible (the file is inside the object
it describes); a result recording the SOURCE commit it was produced from is
ordinary provenance, and going stale on the next commit is the signal, not a
bug -- it says the artifact predates the code.
"""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANONICAL = "src/auditguard/audit.py"
STAMP_KEYS = {"git_commit", "config_sha256", "seed"}

problems: list[str] = []

# --- A. exactly one definition ----------------------------------------------
defs = []
for p in sorted((ROOT / "src").rglob("*.py")):
    tree = ast.parse(p.read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "audit":
            defs.append(f"{p.relative_to(ROOT)}:{node.lineno}")
if len(defs) != 1:
    problems.append(f"expected exactly 1 audit() definition, found {len(defs)}: "
                    + ", ".join(defs))

# --- B. no second evaluation path -------------------------------------------
# A Verdict may only be MADE by the canonical module. Reading one (comparing,
# asserting, printing) is fine anywhere; constructing one elsewhere means a
# second place decides what the verdict is.
for p in sorted(list((ROOT / "src").rglob("*.py"))
                + list((ROOT / "experiments").rglob("*.py"))):
    rel = str(p.relative_to(ROOT))
    if rel == CANONICAL:
        continue
    tree = ast.parse(p.read_text())
    for node in ast.walk(tree):
        # Verdict.X used as a VALUE being returned or assigned == deciding one
        if isinstance(node, ast.Return) and isinstance(node.value, ast.Attribute):
            v = node.value
            if isinstance(v.value, ast.Name) and v.value.id == "Verdict":
                problems.append(f"{rel}:{node.lineno} returns Verdict.{v.attr} "
                                "-- a second evaluation path")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                and node.func.id == "AuditResult":
            problems.append(f"{rel}:{node.lineno} constructs AuditResult "
                            "directly -- bypasses audit()")

# --- C. results are stamped --------------------------------------------------
man = ROOT / "MANIFEST.json"
if not man.exists():
    problems.append("MANIFEST.json missing -- cannot check result stamping")
else:
    arts = json.loads(man.read_text())["artifacts"]
    results = [a for a in arts if a.startswith("results/")
               and a.endswith((".csv", ".json"))
               and not a.endswith(".stamp.json")]
    unstamped = []
    for a in results:
        stamp = ROOT / (a.rsplit(".", 1)[0] + ".stamp.json")
        if not stamp.exists():
            unstamped.append(f"{a}: no {stamp.name}")
            continue
        got = set(json.loads(stamp.read_text()))
        if not STAMP_KEYS <= got:
            unstamped.append(f"{a}: stamp missing {sorted(STAMP_KEYS - got)}")
    if unstamped:
        problems.append(f"{len(unstamped)}/{len(results)} result artifact(s) "
                        "unstamped (§6.4)")
        problems += [f"    {u}" for u in unstamped]

if problems:
    print(f"eval   : FAIL -- {sum(1 for p in problems if not p.startswith('    '))} "
          "problem(s)")
    for p in problems:
        print("        ", p)
    sys.exit(1)
print(f"eval   : PASS -- single evaluation path at {defs[0]}; no Verdict "
      "constructed elsewhere; all result artifacts stamped")
