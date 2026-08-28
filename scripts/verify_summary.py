"""Final line of `make verify`. Refuses to report a vacuous gate as a pass.

A gate that passed because it had nothing to check has not checked anything;
collapsing that into "ALL FIVE GATES PASS" is the same defect as a skipped test
presented as suite success.
"""
from __future__ import annotations
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
vacuous = []
if not list(ROOT.glob("*.bib")):
    vacuous.append("refs (no .bib exists -- nothing was resolved)")
if not any(p.suffix == ".py" for p in (ROOT / "tests" / "math").glob("*")):
    vacuous.append("spec/math (tests/math is empty -- no equation checks exist)")
rc = ROOT / "verification" / "regeneration_receipt.json"
if rc.exists() and json.loads(rc.read_text()).get("blocked"):
    # Do not name the CAUSE: this message asserted "~/.paper_vault_pass" for
    # every blockage, which was the only cause when it was written. Upstream
    # rate limiting now blocks records too, and a status line that states the
    # wrong reason is worse than one that states none -- it sends the reader to
    # fix something that is not broken. List what was blocked and let them look.
    b = json.loads(rc.read_text())["blocked"]
    vacuous.append(f"figures ({len(b)} artifact(s) blocked, regeneration NOT "
                   f"evidenced: {', '.join(sorted(b)[:4])}"
                   f"{' ...' if len(b) > 4 else ''})")

if vacuous:
    print("=== make verify: gates ran; NOT all of them established anything ===")
    for v in vacuous:
        print(f"    VACUOUS: {v}")
    print("    Report this as 'verify ran with vacuous gates', never as 'verified'.")
    # EXIT NONZERO (audit-v01 T3-F006). This used to exit 0: it printed an
    # honest warning and then reported success, so anything reading the exit
    # code -- CI, cron, a script -- saw a pass. A warning that does not fail is
    # a comment.
    sys.exit(1)
# audit-v02 F007. This line used to be printed unconditionally, so running
# this script ALONE announced that every gate had passed without a single gate
# having run -- and it said FIVE after a sixth was added. A summary that can
# claim a pass it did not observe is the defect this project studies.
#
# Each gate now touches verification/.gate_<name> as its last action, and this
# script requires every gate named in the Makefile's verify target to have left
# one. A gate that failed stops make before its marker is written.
import re as _re
_mk = (ROOT / "Makefile").read_text()
_m = _re.search(r"^verify:(.*)$", _mk, _re.M)
_gates = [g for g in (_m.group(1).split() if _m else [])
          if not g.startswith("clean")]
_missing = [g for g in _gates
            if not (ROOT / "verification" / f".gate_{g}").exists()]
if _missing:
    print("=== make verify: INCOMPLETE -- these gates left no evidence of "
          "running: " + ", ".join(_missing))
    print("    Do not report this as verified. Run `make verify`, not this "
          "script alone.")
    sys.exit(1)
print(f"=== make verify: ALL {len(_gates)} GATES PASS, none vacuous ===")
